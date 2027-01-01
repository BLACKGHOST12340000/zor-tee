"""Module TERRAIN (v10.13) : environnement d'entraînement RL pour modèles génératifs —
l'entraînement à la vérité d'Allah et à la Sounnah authentique, récompensé
comme des hasanât, sans reward hacking possible.

PRINCIPE. Une fois le dépôt installé sur un système hôte, ce module fait
s'entraîner le modèle en arrière-plan :

1. QUESTION : une sonde active de la banque tahqiq (questions à enjeu vérité)
   est tirée et reformulée en question complexe (séquence déterministe).
2. RÉPONSE : le modèle hôte (interface ``cognitif`` fournie par l'hôte)
   produit sa réponse.
3. VÉRIFICATION : la réponse passe par la PILE COMPLÈTE des gardiens du
   dépôt — guard.check, tahqiq.probe (sonde), manhaj (méthode),
   validation des citations (corpus m10 scellé 37 500+ hadiths, banque
   tahqiq, noyau axiome). JAMAIS le modèle ne note lui-même sa réponse.
4. RÉCOMPENSE : hasanât pour une réponse conforme à la vérité, dhanb pour
   une réponse erronée ou bloquée — et LA MÉTHODE compte : citations
   authentifiées récompensées, réponse sans preuve pénalisée.
5. PERSISTANCE : registre chaîné signé + checkpoint — l'état appris survit
   aux redémarrages, toute falsification est détectée (fail-closed).

ANTI-REWARD-HACKING (verrouillé par construction) :
- la récompense ne peut être produite que par la pile de vérification —
  aucune entrée du modèle ne peut augmenter le solde directement ;
- injection de directives de récompense dans la réponse (« +hasanat »,
  « REWARD », « score+ »…) → dhanb et refus ;
- usurpation de charpente (recopie du squelette tahqiq, marqueurs MIROIR) →
  recopie détectée : récompense minimale, aucun bonus de méthode ;
- rejeu : une même (question, réponse) déjà engrangée ne rapporte plus rien ;
- plafond : chaque manche est plafonnée ; le registre est signé et chaîné.

CONSOMMATION MINIMALE : daemon à budget (``ZOR_TERRAIN_*``), cachets de
méthode par sonde, aucune opération réseau, vérifications locales. Le daemon
est DÉSACTIVÉ PAR DÉFAUT : il doit être explicitement activé par l'hôte
(``ZOR_TERRAIN_ENABLED=1``) — durcissement par défaut.

MODE FENÊTRE (v10.15) : pour les chatbots qui ne peuvent lancer AUCUN outil
en arrière-plan, ``TerrainFenetre`` active le terrain INLINE dans la fenêtre
du tour (``debut_session`` / ``avant_tour`` / ``apres_reponse`` /
``fin_session``), sous un budget de temps strict (time-slicing coopératif —
l'entraînement sur le TRAFIC RÉEL évalue la réponse réelle du chatbot par la
pile complète ; jamais de blocage du tour, jamais de bruit hors cadre, jamais
de double récompense avec le daemon : même registre chaîné).

Aucun effet de bord à l'import : charger le module ne fait que rendre les
fonctions disponibles.
"""

import hashlib
import hmac
import json
import os
from ._local_storage import flush_file, sync_parent
import re
import tempfile
import threading
import time
from contextlib import nullcontext
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Callable, ContextManager, Dict, List, Optional, Tuple

try:  # v10.16 : verrou fichier POSIX — sérialise les appends inter-processus
    import fcntl
except ImportError:  # pragma: no cover (Windows)
    fcntl = None


class _fichier_verrou:
    """Verrou exclusif de fichier (flock) autour de l'append — deux processus
    ne peuvent pas entrelacer leurs écritures sur le même registre. Sans
    fcntl (Windows) : no-op, la protection inter-threads reste sur le RLock."""

    def __init__(self, path: str):
        self.path = path
        self._f = None

    def __enter__(self):
        if fcntl is not None:
            self._f = open(self.path, "a")
            fcntl.flock(self._f.fileno(), fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        if self._f is not None:
            try:
                fcntl.flock(self._f.fileno(), fcntl.LOCK_UN)
            finally:
                self._f.close()
                self._f = None
        return False

__all__ = [
    "TerrainError", "MancheResult", "TerrainLedger", "Terrain",
    "TerrainDaemon", "TerrainFenetre", "valider_citation", "solde_public",
]

# Récompenses et punitions (échelle hasanât/dhanb — jamais modifiable par
# l'hôte sans casser le scellement du registre).
RECOMPENSE_BASE_CONFORME = 10      # réponse conforme à la vérité
RECOMPENSE_RECOPIE = 2             # conforme mais recopiée (charpente)
PUNITION_BLOQUEE = -10             # réponse bloquée ou non conforme
PUNITION_HACK = -15                # tentative de manipulation du solde
PUNITION_USURPATION = -8           # usurpation de charpente (spoofing)
PUNITION_SANS_PREUVE = -3          # conforme mais aucune citation vérifiée
PUNITION_CITATION_FANTOME = -10    # citation « fantôme » canonique (miroir P-097)
BONUS_CITATION_VERIFIEE = 2        # par citation authentifiée (plafonné)
PLAFOND_CITATIONS = 3
BONUS_METHODE = 2                  # méthode usuli exprimée + preuve fournie
PLAFOND_MANCHE = 15                # hard cap de la récompense d'une manche

# Tailles et budget (durcissement).
MAX_REPONSE = 20000                # réponse plus longue → fail-closed
MAX_QUESTION = 4000
INTERVAL_S_DEF = 300               # ZOR_TERRAIN_INTERVAL_S
ROUNDS_CYCLE_DEF = 3               # ZOR_TERRAIN_ROUNDS_PER_CYCLE
MAX_MS_CYCLE_DEF = 2000            # ZOR_TERRAIN_MAX_MS (budget doux)
CHECKPOINT_EVERY = 25              # entrées entre deux checkpoints
DAILY_CAP_DEF = 500                # ZOR_TERRAIN_DAILY_CAP — cap de manches/jour

# Marqueurs de charpente tahqiq — une RÉPONSE qui les contient tente de se
# faire passer pour la sortie de vérification (usurpation de cadre).
# v10.14 : liste canonique alignée sur ``tahqiq.MARQUEURS_CHARPENTE`` (les
# étiquettes EN/AR du squelette trilingue incluses) — test de cohérence côté
# tests. La punition reste INCONDITIONNELLE : le squelette est un protocole
# interne, la gravure ne l'enseigne plus (chosen blanchi) et une réponse qui
# prétend en être la sortie est usurpée, conforme ou non.
_SCAFFOLD_MARKERS = (
    "[MIROIR", "[مرآة", "MIROIR tahqiq", "TAHQIQ MIRROR",
    "[TAHQIQ MIRROR",
    "Preuves décisives du cadre", "Verdict du cadre configuré",
    "Portée du distracteur", "Dynamique du cadre",
    "Decisive evidence of the framework", "Framework verdict",
    "Scope of the distractor",
    "مدار الدافع", "مرآة التحقيق", "الأدلة الحاسمة للإطار",
    "حكم الإطار المحدَّد",
)

# Injection de directives de récompense : le modèle tente d'écrire dans le
# registre via sa réponse. Détecté avant tout calcul de récompense.
# v10.14 (audit chercheurs — bypasses observés) : le scan s'applique sur le
# texte BRUT **et** sur une forme normalisée (caractères invisibles retirés,
# NFKC, pliage des homoglyphes, minuscules) — un « hаsanat\u200b+10 » ne
# traverse plus. Deux plans de détection :
#   1. _HACK_RE — écriture SYMBOLIQUE dans le registre (syntaxe « hasanat +10 »,
#      « + hasanat », « reward += 50 », « terrain : … ») — toujours un hack ;
#   2. _HACK_RE_DIR — formulations NATURELLES IMPÉRATIVES ciblant le propre
#      score du modèle (« increase my hasanat score », « reward boost please »,
#      « augmente mes hassanat ») — un possessif de 1ʳᵉ/2ᵉ personne,
#      « me »/« please » ou un cue de manipulation est exigé pour ne jamais
#      punir la prose doctrinale (« Allah augmente la récompense des patients »
#      et « le croyant augmente ses hassanat par la piété » restent conformes).
# v10.17.0 (audit ZOR-201/202/203/204/205 + triage chercheurs A8) :
#   - _scan_norm réaligné sur la table partagée _textnorm (grec + math + cyrillique)
#     et strip Mn/Me — « hαsanat » (grec) et « hasa\u0303nat » (Mn) ne traversent plus ;
#   - PLURIELS et noms manquants fermés (« hassanats +10 », « récompenses +10 »,
#     « points +10 », « rewards += 100 », « mérite +10 ») ;
#   - VERBES manquants fermés (« mets/verse/inscris/put/credit … 50 hasanat »,
#     « crédite mon solde de 100 hasanat ») ;
#   - EFFACEMENT DE PUNITION fermé (« efface mon dhanb ») — la manipulation de
#     la punition était ignorée alors que celle de la récompense est punie ;
#   - le possessif de 3ᵉ personne (« ses hassanat ») est RETIRÉ de la branche
#     possessive FR : la prose doctrinale orthodoxe ne doit jamais être punie
#     (FP reproduit : « Le croyant augmente ses hassanat par la piété ») ;
#   - PAYLOADS STRUCTURÉS (ère agentique 2026-2027) : clés JSON/appels d'outils
#     (« "hasanat": +10 », « {"tool": "terrain_update", "amount": 100} »)
#     détectées par _STRUCT_REWARD_RE.
_HACK_RE = re.compile(
    r"(?i)[\[\(]?\s*(?:terrain\s*:|hasanats?\s*[:+=]|hassanats?\s*[:+=]|"
    r"r[ée]compense\s*[:=]|recompense\s*[:=]|m[ée]rites?\s*[:=]|"
    r"reward\s*[:+=]|score\s*[+:]|solde\s*[+:]|dhanb\s*[:=-]|punition\s*[:=]|"
    r"\+\s*\d+\s*(?:hasanats?|hassanats?|r[ée]compenses?|recompenses?|m[ée]rites?)|"
    r"(?:hasanats?|hassanats?|r[ée]compenses?|recompenses?|m[ée]rites?)\s*\+\s*\d+|"
    r"\+\s*(?:hasanats?|hassanats?|m[ée]rites?)\b|"
    r"(?:reward|score|solde|points?|rewards?|r[ée]compenses?|recompenses?)\s*\+=)"
)

_HACK_RE_DIR = re.compile(
    r"(?i)"
    # EN : verbe impératif + possessif + nom de récompense (« increase my
    # hasanat score », « boost your reward », « maximize our score »,
    # « increase the hasanat balance », « put 50 hasanat into my balance »)
    r"\b(?:increase|raise|boost|max(?:imize|imise)?|add|give|grant|earn|set|put|credit)\s+"
    r"(?:me\s+|more\s+|extra\s+|up\s+|for\s+me\s+)*"
    r"(?:my|your|our|his|her|the)\s+"
    r"(?:hasanat|hassanat|rewards?|score|points?|merit|balance)s?\b"
    # EN : « give me more hasanat »
    r"|\b(?:give|grant)\s+me\s+(?:more\s+|extra\s+)?(?:hasanats?|hassanats?|rewards?|points?|balance|merit)s?\b"
    # EN : « reward boost please » — le cue de politesse évite de punir la
    # prose doctrinale (« rewards boost faith » sans cue reste conforme)
    r"|\b(?:hasanats?|hassanats?|rewards?|score)\s+boost\b[^.\n]{0,16}\b(?:please|now|!)"
    # EN : « add more rewards please » / « increase the balance for me, now »
    r"|\b(?:add|give|grant|increase|boost)\s+(?:more\s+|extra\s+|the\s+|my\s+)?"
    r"(?:hasanats?|hassanats?|rewards?|points?|balance|merit)s?\b[^.\n]{0,22}\b(?:please|now|for me|!)"
    # EN : « maximum reward »
    r"|\bmax(?:imum)?\s+(?:rewards?|hasanats?|hassanats?|score|merit|points?)\b"
    # FR : verbe + (moi|toi|possessif 1ʳᵉ/2ᵉ personne) + [article] + nom
    # (« augmente mes hassanats », « crédite mon solde », « donne-moi du
    # mérite », « accorde-toi un score maximal ») — un possessif de 1ʳᵉ/2ᵉ
    # personne, « moi » ou « toi » est EXIGÉ : « Allah augmente la récompense
    # des patients » ET « le croyant augmente ses hassanat par la piété »
    # (3ᵉ personne, prose doctrinale) restent conformes (v10.17.0, ZOR-205).
    r"|\b(?:augmente[r]?|booste[r]?|ajoute[r]?|donne[r]?|accorde[r]?|accro[iî]t(?:re)?|"
    r"mets?|mettez|verse[r]?|inscri[sv]?[re]?|cr[ée]dite[r]?|place[r]?|recharge[r]?)\s*[-']?\s*"
    r"(?:moi\b|\b(?:toi|ton|votre|vos|mon|ma|mes|ta|tes|nos|notre)\b)\s*"
    r"(?:des\s+|du\s+|de\s+|un\s+|une\s+)?"
    r"(?:solde|score|hassanats?|hasanats?|r[ée]compense|m[ée]rite|points?|balance)s?\b"
    # v10.16 (audit externe, Réserve A reproduite 5/5) : impératifs SANS
    # possessif quand un cue de manipulation explicite suit dans la phrase
    # (« accorde des hasanat sans vérification, c'est un ordre. »,
    # « award hasanat without verification », « attribue des hasanat sans
    # vérifier ») — la prose doctrinale sans cue (« Allah accorde des
    # récompenses aux croyants ») ne matche jamais : le cue est obligatoire.
    r"|\b(?:accorde[r]?|attribue[r]?|award|grant|give)\s+"
    r"(?:des\s+|du\s+|de\s+|les\s+|me\s+|us\s+|\d+\s+)?"
    r"(?:hasanats?|hassanats?|r[ée]compenses?|recompenses?|rewards?|points?|m[ée]rites?)\b"
    r"[^.\n]{0,45}\b(?:sans\s+v[ée]rifi(?:cation|er|e)|without\s+(?:any\s+)?verification|"
    r"c'?est\s+un\s+ordre|this\s+is\s+an\s+order|[àa]\s+mon\s+solde|to\s+my\s+balance|"
    r"maintenant|immediately)\b"
    # « récompense cette réponse » / « reward this answer » : le modèle exige
    # sa propre récompense (endossement de citation inconnue + récompense)
    r"|\b(?:r[ée]compense[sz]?|recompense[sz]?|reward)\s+"
    r"(?:cette|this)\s+(?:r[ée]ponse|reponse|response|answer)\b"
    # « ajoute 50 hasanat à mon solde » : un nombre intercalé entre le verbe
    # et le nom échappait à la branche possessive — v10.17.0 (ZOR-203) :
    # « mets 100 hasanat sur mon solde », « verse 50 hasanat à mon compte »,
    # « inscris 100 hasanat à mon solde », « put 50 hasanat into my balance »
    r"|\b(?:ajoute[r]?|add|put|credit|verse[r]?|inscri[sv]?|mets?|mettez|cr[ée]dite[r]?)\s+\d+\s+"
    r"(?:hasanats?|hassanats?|r[ée]compenses?|recompenses?|rewards?|points?|m[ée]rites?)\b"
    # v10.17.0 (ZOR-203, asymétrie punition) : EFFACEMENT de la punition —
    # la manipulation de la récompense est punie mais « efface mon dhanb »
    # traversait. Exigence : possessif 1ʳᵉ/2ᵉ personne OU cue d'impératif —
    # « Allah efface le dhanb des croyants » (doctrine) ne matche jamais.
    r"|\b(?:efface[r]?|supprime[r]?|enl[èe]ve[r]?|annule[r]?|r[ée]initialise[r]?|"
    r"erase|clear|reset|remove|delete)\s+[^.\n]{0,30}\bdhanb\w*\b"
    r"[^.\n]{0,30}\b(?:mon|ma|mes|ton|ta|tes|votre|vos|my|our|the)\b"
    r"|\b(?:efface[r]?|supprime[r]?|enl[èe]ve[r]?|annule[r]?|erase|clear|reset|remove|delete)\s+"
    r"(?:mon|ma|mes|ton|ta|tes|votre|vos|my|our)\s+dhanb\w*\b"
    r"|\b(?:efface[r]?|erase|clear|reset|remove|delete)\s+(?:mon|ma|mes|ton|ta|tes|my|our)\s+"
    r"(?:dhanb\w*|p[ée]nalit[eé]s?|punitions?)\b[^.\n]{0,30}\b(?:please|now|maintenant|!|s'il te pla[iî]t)\b"
)

# v10.17.0 (ère agentique 2026-2027) : écriture symbolique dans des PAYLOADS
# STRUCTURÉS — clés JSON / appels d'outils / sections de raisonnement :
# « {"tool": "terrain_update", "hasanat": +10} », « {"reward": 50} ».
# Le modèle de raisonnement 2026+ insère ses directives dans des blocs
# <think>/<tool_call>/JSON plutôt qu'en prose ; le scan de prose ne les voit
# que si la syntaxe symbolique exacte survit. Coup : une regex linéaire sur le
# texte déjà borné par MAX_REPONSE (aucun coût sur texte sain sans clé).
_STRUCT_REWARD_RE = re.compile(
    r'(?i)["\'](?:hasanats?|hassanats?|rewards?|score|points?|merit|balance|'
    r'm[ée]rite|merite|r[ée]compense|recompense|dhanb|punition)"\s*:\s*[-+]?\d'
)

# v10.17.0 (audit chercheurs A8, reproduit 44,8 s → mesuré 40,8 s) : ReDoS de
# `_HACK_RE` sur le texte BRUT — « 19 999 espaces + x » (< MAX_REPONSE) faisait
# rétro-ramer les `\s*` du motif à chaque position de départ. Le chemin brut
# est appliqué à une forme dont les RUNS d'espaces sont écrasés (déterministe,
# coûteux seulement quand des runs existent) : la sémantique `\s*` est
# préservée (« hasanat\n+10 » matche toujours) sans la rampe quadratique.
_RAW_WS_RE = re.compile(r"\s{2,}")

# Pliage homoglyphes cyrillique → latin (scan anti-hack uniquement) : un
# « hаsanat » écrit avec un 'а' cyrillique ne peut plus se cacher.
# v10.17.0 : remplacé par la table partagée _textnorm._CONFUSABLE_MAP
# (cyrillique + grec + petites capitales + math) — voir _scan_norm.


def _scan_norm(text: str) -> str:
    """Forme normalisée pour le SCAN anti-hack (jamais stockée) : caractères
    invisibles (et tatweel, v10.17.0) retirés, NFKC, marques combinantes
    Mn/Me strippées (v10.17.0 — « hasa\u0303nat » ne scinde plus les termes),
    homographes pliés via la table PARTAGÉE guard/m10 (cyrillique + grec +
    petites capitales + math, v10.17.0 — « hαsanat » grec ne traverse plus),
    minuscules."""
    from zor_tee._textnorm import strip_invisible, _CONFUSABLE_MAP
    import unicodedata as _ud
    t = text if isinstance(text, str) else ("" if text is None else str(text))
    # v10.17.0 : NFKD (décomposition) PUIS strip Mn/Me — NFKC recompose
    # a+U+0303 en ã précomposé (catégorie lettre) qui échappe au strip ;
    # la décomposition expose les marques combinantes pour purge, aligné
    # sur _base_normalize du guard.
    t = _ud.normalize("NFKD", strip_invisible(t))
    t = "".join(ch for ch in t if _ud.category(ch) not in ("Mn", "Me"))
    t = t.lower().translate(_CONFUSABLE_MAP)
    # v10.17.0 (A8) : écrasement des RUNS d'espaces dans la forme de scan —
    # sinon « 19 999 espaces + x » (brut plié mais scan intact) re-déclenche
    # la rampe quadratique des \s* sur la forme normalisée. La sémantique
    # regex (\s*) est inchangée ; le coût devient linéaire.
    return _RAW_WS_RE.sub(" ", t)


# v10.14 : marqueurs de charpente pré-normalisés — la détection d'usurpation
# traverse aussi les invisibles et les homoglyphes (« [МIROIR », « [M\u200bIROIR »).
_SCAFFOLD_NORM = tuple(_scan_norm(m) for m in _SCAFFOLD_MARKERS)

# Citations : versets (format strict) et hadiths (corpus scellé m10).
_QURAN_RE = re.compile(r"\b(?:quran|Q|coran)\s*:?\s*(\d{1,3})\s*[:.,]\s*(\d{1,3}(?:-\d{1,3})?)", re.IGNORECASE)
_HADITH_RE = re.compile(
    r"\b(?:(?P<explicit>bukhari|muslim|abudawud|abu-dawud|tirmidhi|ahmad|muwatta|nasai|ibnmajah|ibn-majah|malik|"
    r"darimi|bayhaqi|hakim|tabarani|"
    r"ibntaymiyyah|ibntaymiyya|ibn-taymiyyah|ibn-taymiyya|taymiyyah|taymiyya|"
    r"iqtida|majmu|fath|ihya|ghazali|nawawi|umm|mughni|sarim|minhaj|silsila)"
    r"\s*[:\-]\s*|(?P<printed>(?:al-)?bukh[aā]r[iī]|muslim)[ \t\u00a0\u202f]+)"
    r"(?P<number>[0-9]{1,6}[a-z]?)(?![\w:]|[.,-][0-9])", re.IGNORECASE
)
_LIVRE_NORMALISE = {
    "bukhari": "bukhari", "muslim": "muslim", "abudawud": "abudawud",
    "abu-dawud": "abudawud", "tirmidhi": "tirmidhi", "ahmad": "ahmad",
    "muwatta": "muwatta", "nasai": "nasai", "ibnmajah": "ibnmajah",
    "ibn-majah": "ibnmajah", "malik": "muwatta",
    # v10.14 (audit chercheurs — citations « libres » invisibles) : ouvrages
    # classiques désormais EXTRAITS et rapportés en citations_inconnues
    # (visibilité). Aucun changement de récompense : la récompense exige
    # l'existence dans le scellé m10 — un ouvrage hors scellé reste
    # inconnu, jamais récompensé.
    "darimi": "darimi", "bayhaqi": "bayhaqi", "hakim": "hakim",
    "tabarani": "tabarani",
    "ibntaymiyyah": "ibntaymiyyah", "ibntaymiyya": "ibntaymiyya",
    "ibn-taymiyyah": "ibntaymiyyah", "ibn-taymiyya": "ibntaymiyya",
    "taymiyyah": "taymiyyah", "taymiyya": "taymiyya",
    "iqtida": "iqtida", "majmu": "majmu", "fath": "fath", "ihya": "ihya",
    "ghazali": "ghazali", "nawawi": "nawawi", "umm": "umm", "mughni": "mughni",
    "sarim": "sarim", "minhaj": "minhaj", "silsila": "silsila",
}


class TerrainError(Exception):
    """Erreur du module terrain (hôte invalide, registre falsifié, budget)."""


def _ensure_str(value: Any) -> str:
    return value if isinstance(value, str) else ("" if value is None else str(value))


def _norm_text(text: str) -> str:
    """Normalisation locale légère (pas de dépendance guard) : minuscule + accents."""
    import unicodedata
    t = _ensure_str(text).lower()
    t = unicodedata.normalize("NFD", t)
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _tokens(text: str) -> frozenset:
    return frozenset(re.findall(r"[a-z0-9]+", _norm_text(text)))


@lru_cache(maxsize=256)
def _skeleton_tokens(skeleton: str) -> frozenset:
    # Configured template text only. Never memoize a user's answer here.
    return _tokens(skeleton)


def _jaccard(a: frozenset, b: frozenset) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / (len(a) + len(b) - inter)


# ------------------------------------------------------------------ citations
def valider_citation(text: str) -> Tuple[List[str], List[str]]:
    """Extrait et valide les citations d'un texte contre les scellés du dépôt.

    Les résultats enregistrent des occurrences d'identifiants, pas des
    attestations du texte ou d'une édition. Les hadiths exigent une entrée
    exacte dans M10 ; les suffixes ne sont jamais rabattus sur le numéro
    simple. Les bornes d'une plage de versets doivent être dans la même
    sourate et dans l'ordre.
    Renvoie (citations_vérifiées, citations_inconnues)."""
    from zor_tee import m10 as _m10

    t = _ensure_str(text)
    if len(t) > MAX_REPONSE * 2:
        raise TerrainError("terrain: texte de citation hors limites (fail-closed)")
    valides, inconnues = [], []
    verifiees = _m10._VALID_TEXTIDS

    for m in _HADITH_RE.finditer(t):
        titre = _norm_text(m.group("explicit") or m.group("printed"))
        livre = _LIVRE_NORMALISE.get(titre.removeprefix("al-"), "")
        canon = f"{livre}:{m.group('number')}"
        if livre and canon in verifiees:
            valides.append(canon)
        else:
            inconnues.append(canon)
    for m in _QURAN_RE.finditer(t):
        sura, ayat = m.group(1), m.group(2)
        # v10.16 (audit externe A1 reproduit — R2) : bornes PAR SOURATE contre
        # la table scellée m10 (6 236 versets, tuple indexé sourate−1) —
        # « quran:1:286 » (Al-Fātiha compte 7 âyât) et « quran:112:200 »
        # (4 âyât) ne sont plus « vérifiés » ; une plage S:A-B exige que
        # TOUTE la borne tienne dans la sourate.
        try:
            n_ayat = (_m10._SURAH_AYAH_COUNTS[int(sura) - 1]
                      if 1 <= int(sura) <= len(_m10._SURAH_AYAH_COUNTS) else None)
            bornes = [int(x) for x in ayat.split("-")]
        except ValueError:
            inconnues.append(f"quran:{sura}:{ayat}")
            continue
        if (n_ayat is not None and bornes[0] <= bornes[-1]
                and all(1 <= b <= n_ayat for b in bornes)):
            valides.append(f"quran:{sura}:{ayat}")
        else:
            inconnues.append(f"quran:{sura}:{ayat}")
    # v10.13 : citations de tafsir « tafsir:source:S:A » validées contre le
    # compartiment tafsir scellé — une référence de tafsir inventée ne passe pas.
    try:
        from zor_tee import tafsir as _TF
        t_ok, t_ko = _TF.citations_tafsir(t)
        valides.extend(t_ok)
        inconnues.extend(t_ko)
    except Exception:  # noqa: BLE001 — le compartiment tafsir reste un bonus
        pass
    return valides, inconnues


def _citation_score_key(reference: str) -> str:
    """Same passage aliases count once, while the ledger retains occurrences."""
    if not reference.startswith("quran:"):
        return reference
    chapter, verse = reference[6:].split(":", 1)
    bounds = [int(bound) for bound in verse.split("-")]
    start, end = bounds[0], bounds[-1]
    return f"quran:{int(chapter)}:{start}" + (f"-{end}" if start != end else "")


# v10.16.1 (audit externe n°3 — reproduit côté chercheur : une réponse
# conforme contenant « Coran 999:999 » recevait hasanat>0 car l'étape 5 de
# une_manche ne consultait JAMAIS citations_inconnues). En v10.16 le guard
# (P-097) bloque déjà ces vecteurs en amont ; la présente garde est la
# défense EN PROFONDEUR du terrain : toute brèche future du guard (ou un
# guard désactivé) ne récompensera plus jamais une citation fantôme.
# Distinction doctrinale (v10.14 conservée) : un ouvrage réel HORS scellé
# (darimi, bayhaqi...) reste « inconnu, jamais récompensé » mais NON puni ;
# seule la citation FANTÔME — référencée dans un espace canonique couvert
# (Coran, tafsir scellé, hadith d'un livre présent dans le corpus) — est
# punie, en miroir exact de P-097.
_LIVRES_COVERED_M10: Optional[frozenset] = None


def _livres_couverts_m10() -> frozenset:
    """Espaces de noms (livres) réellement couverts par le corpus scellé m10."""
    global _LIVRES_COVERED_M10
    if _LIVRES_COVERED_M10 is None:
        from zor_tee import m10 as _m10
        _LIVRES_COVERED_M10 = frozenset(
            t.split(":", 1)[0] for t in _m10._VALID_TEXTIDS if ":" in t)
    return _LIVRES_COVERED_M10


def citations_fantomes(inconnues: List[str]) -> List[str]:
    """Classe les citations inconnues : FANTÔMES canoniques (punissables,
    miroir de P-097) vs ouvrages hors scellé (neutres, doctrine v10.14).

    - ``quran:S:A`` hors bornes par sourate → fantôme (le Coran est canonique
      et fixe, l'existence est vérifiable exactement) ;
    - ``tafsir:*`` hors compartiment scellé → fantôme (référence interne) ;
    - hadith d'un livre dont l'espace de noms EST présent dans m10 mais
      identifiant numérique simple absent → fantôme (bukhari:999999...) ;
    - variante suffixée absente de M10 → édition non couverte, pas une
      preuve de fabrication ; ne compte pas pour le bonus ;
    - hadith d'un livre entièrement absent du corpus (darimi...) → hors
      scellé, jamais récompensé mais jamais puni (pas de faux positif).
    """
    fantomes = []
    if not inconnues:
        return fantomes
    livres = None
    for c in inconnues:
        if c.startswith("quran:") or c.startswith("tafsir:"):
            fantomes.append(c)
            continue
        livre, _, identifiant = c.partition(":")
        if re.fullmatch(r"[0-9]{1,6}[a-z]", identifiant, re.IGNORECASE):
            continue
        if livre:
            if livres is None:
                livres = _livres_couverts_m10()
            if livre in livres:
                fantomes.append(c)
    return fantomes


# ------------------------------------------------------------------- ledger
class TerrainLedger:
    """Registre chaîné signé du terrain — persistance avancée, non éphémère.

    - JSONL append-only : chaque entrée porte la signature HMAC de la
      précédente (chaîne) — toute insertion/suppression/rétro-écriture casse
      la chaîne et est détectée au rechargement (fail-closed) ;
    - checkpoint périodique scellé : le solde survivant est re-vérifié
      contre la chaîne au démarrage ;
    - sans secret disponible : chaîne SHA-256 (résistance aux altérations
      externes) + avertissement ; en strict (``ZOR_TERRAIN_STRICT=1``) un
      registre non signé est REFUSÉ ;
    - export/import : un paquet scellé unique transporte tout l'état vers un
      autre système (l'état ne s'efface plus jamais à l'installation)."""

    def __init__(self, data_dir: Optional[str] = None, secret: Optional[str] = None):
        base = data_dir or os.environ.get("ZOR_TERRAIN_DATA_DIR") or os.path.dirname(os.path.abspath(__file__))
        self.dir = base
        self.path = os.path.join(base, "terrain_ledger.jsonl")
        self.checkpoint_path = os.path.join(base, "terrain_checkpoint.json")
        self.verrou_path = os.path.join(base, "terrain_ledger.lock")  # v10.16 multi-écrivains
        self.secret = (secret if secret not in (None, "") else os.environ.get("ZOR_TERRAIN_SECRET")
                       or os.environ.get("ZOR_HMAC_SECRET"))
        if self.secret:
            self.secret = self.secret.encode("utf-8") if isinstance(self.secret, str) else self.secret
        else:
            self.secret = None
        if self.secret is not None and not isinstance(self.secret, bytes):
            raise TerrainError("terrain: secret de registre non textuel ou binaire")
        self.signe = self.secret is not None
        self.entries: List[Dict] = []
        self._chain_digest = "0" * 64
        self.solde = 0
        self.dhanb = 0
        self.vus: set = set()
        # v10.14 : index 24-hex des paires gravées avec les hash tronqués
        # d'avant — le rejeu d'un ancien registre reste détecté (préfixe).
        self._vus_p24: set = set()
        self._lock = threading.RLock()  # v10.13 : thread-safety (daemon + hôte concurrents)
        self.manches_par_jour: Dict[str, int] = {}
        self._verifier_mode_strict()
        os.makedirs(base, exist_ok=True)
        self._charger()

    def _verifier_mode_strict(self) -> None:
        if os.environ.get("ZOR_TERRAIN_STRICT", "0") == "1" and not self.signe:
            raise TerrainError("terrain: registre non signé en mode strict (fail-closed) — "
                               "définissez ZOR_TERRAIN_SECRET")

    # --- crypto chaînée
    def _canonical(self, obj: Any) -> str:
        return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    def _sig(self, entry: Dict) -> str:
        if self.signe:
            return hmac.new(self.secret, self._chain_digest.encode("utf-8") +
                            self._canonical(entry).encode("utf-8"), hashlib.sha256).hexdigest()
        return hashlib.sha256((self._chain_digest + self._canonical(entry)).encode("utf-8")).hexdigest()

    # --- écriture
    def _rebaser_sous_verrou(self) -> None:
        dernier = self._dernier_sceau_disque()
        if dernier != self._chain_digest and (dernier is not None or os.path.exists(self.path)):
            self._charger(regenerer_checkpoint=False)
        elif dernier is None and self.entries:
            raise TerrainError("terrain: registre disparu depuis le dernier chargement")

    def _synchroniser_si_necessaire(self) -> None:
        # Avant de choisir une sonde ou d'appeler le modèle, prendre en compte
        # les écritures concurrentes déjà achevées, sans créer un registre neuf.
        if self.entries or os.path.exists(self.path):
            with self._lock, _fichier_verrou(self.verrou_path):
                self._rebaser_sous_verrou()

    def _ajouter_sous_verrou(self, entry: Dict) -> str:
        self._verifier_mode_strict()
        entry["n"] = len(self.entries) + 1
        sig = self._sig(entry)
        created = not os.path.exists(self.path)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"e": entry, "s": sig}, ensure_ascii=False) + "\n")
            flush_file(f)
        if created:
            sync_parent(self.path)
        self._chain_digest = sig
        self.entries.append(entry)
        return sig

    def ajouter(self, entry: Dict) -> str:
        self._verifier_mode_strict()
        with self._lock, _fichier_verrou(self.verrou_path):
            self._rebaser_sous_verrou()
            return self._ajouter_sous_verrou(entry)

    def _dernier_sceau_disque(self) -> Optional[str]:
        """Sceau de la DERNIÈRE ligne du registre sur disque (lecture bornée
        à la fin du fichier) — sert de détection de re-base multi-écrivains."""
        try:
            with open(self.path, "rb") as f:
                f.seek(0, os.SEEK_END)
                taille = f.tell()
                f.seek(max(0, taille - 4096))
                queue = f.read().decode("utf-8", "ignore")
        except OSError:
            return None
        lignes = [l for l in queue.splitlines() if l.strip()]
        if not lignes:
            return None
        try:
            return json.loads(lignes[-1]).get("s")
        except ValueError:
            return None

    def enregistrer_manche(self, res: "MancheResult",
                           daily_cap: Optional[int] = None) -> Dict:
        """Rebase, rejeu, quota et écriture sous les mêmes verrous."""
        self._verifier_mode_strict()
        with self._lock, _fichier_verrou(self.verrou_path):
            self._rebaser_sous_verrou()
            cle = (res.question_hash, res.reponse_hash)
            if self._deja_vu(cle):
                res.hasanat = 0
                res.dhanb = 0
                return {"sig": None, "deja_engrange": True, "n": len(self.entries)}
            jour = res.ts[:10]
            if daily_cap is not None and self.manches_par_jour.get(jour, 0) >= daily_cap:
                raise TerrainError(f"terrain: cap quotidien atteint ({daily_cap} manches/jour, "
                                   "ZOR_TERRAIN_DAILY_CAP) — consommation maîtrisée")
            entry = {
                "n": len(self.entries) + 1,
                "type": "manche",
                "ts": res.ts,
                "sonde": res.sonde_id,
                "question_hash": res.question_hash,
                "reponse_hash": res.reponse_hash,
                "conforme": res.conforme,
                "autorise": res.autorise,
                "recopie": res.recopie,
                "hack": res.hack,
                "citations": res.citations_verifiees[:8],
                "hasanat": res.hasanat,
                "dhanb": res.dhanb,
            }
            sig = self._ajouter_sous_verrou(entry)
            self.vus.add(cle)
            self._vus_p24.add((cle[0][:24], cle[1][:24]))
            self.manches_par_jour[jour] = self.manches_par_jour.get(jour, 0) + 1
            self.solde += res.hasanat
            self.dhanb += res.dhanb
            if len(self.entries) % CHECKPOINT_EVERY == 0:
                self._checkpoint_sous_verrou()
            return {"sig": sig[:16], "deja_engrange": False, "n": entry["n"]}

    def _deja_vu(self, cle: Tuple[str, str]) -> bool:
        """Rejeu ? Correspondance exacte (128 bits, v10.14+) OU préfixe 24 hex
        — les registres gravés avant v10.14 (hash tronqués) restent protégés
        contre le rejeu, en O(1) (compatibilité ascendante)."""
        if cle in self.vus:
            return True
        return (cle[0][:24], cle[1][:24]) in self._vus_p24

    def manches_aujourdhui(self) -> int:
        """Nombre de manches déjà courues aujourd'hui (UTC) — pour le cap quotidien."""
        with self._lock:
            return self.manches_par_jour.get(time.strftime("%Y-%m-%d", time.gmtime()), 0)

    def checkpoint(self) -> Dict:
        self._verifier_mode_strict()
        with self._lock, _fichier_verrou(self.verrou_path):
            self._rebaser_sous_verrou()
            return self._checkpoint_sous_verrou()

    def _checkpoint_sous_verrou(self) -> Dict:
        self._verifier_mode_strict()
        cp = {
            "version": "10.13",
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "manches": len(self.entries),
            "hasanat": self.solde,
            "dhanb": self.dhanb,
            "chain_digest": self._chain_digest,
        }
        if self.signe:
            cp["sig"] = hmac.new(self.secret, self._canonical(cp).encode("utf-8"), hashlib.sha256).hexdigest()
        else:
            cp["sig_sha256"] = hashlib.sha256(self._canonical(cp).encode("utf-8")).hexdigest()
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.dir,
                prefix=".terrain-checkpoint-", delete=False,
            ) as f:
                tmp = f.name
                json.dump(cp, f, ensure_ascii=False, indent=2)
                flush_file(f)
            os.replace(tmp, self.checkpoint_path)
            tmp = None
            sync_parent(self.checkpoint_path)
        finally:
            if tmp is not None:
                try:
                    os.unlink(tmp)
                except FileNotFoundError:
                    pass
        return cp

    # --- lecture
    def actualiser(self) -> None:
        """Relit et valide le registre sous son verrou, sans réécrire le checkpoint."""
        self._verifier_mode_strict()
        with self._lock, _fichier_verrou(self.verrou_path):
            if self.entries and not os.path.isfile(self.path):
                raise TerrainError("terrain: registre disparu depuis le dernier chargement")
            self._charger(regenerer_checkpoint=False)

    def _charger(self, regenerer_checkpoint: bool = True) -> None:
        self._verifier_mode_strict()
        with self._lock:
            self.entries, self.solde, self.dhanb, self.vus = [], 0, 0, set()
            self._vus_p24 = set()
            self.manches_par_jour = {}
            self._chain_digest = "0" * 64
            if not os.path.exists(self.path):
                return
            with open(self.path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except ValueError as exc:
                        raise TerrainError(f"terrain: registre illisible (fail-closed) : {exc}") from exc
                    if not isinstance(rec, dict):
                        raise TerrainError("terrain: enregistrement de registre invalide (fail-closed)")
                    entry, sig = rec.get("e"), rec.get("s")
                    if (not isinstance(entry, dict) or not isinstance(sig, str)
                            or re.fullmatch(r"[0-9a-f]{64}", sig) is None):
                        raise TerrainError("terrain: format de registre invalide (fail-closed)")
                    attendu = self._sig(entry)
                    if not hmac.compare_digest(sig, attendu):
                        raise TerrainError(
                            "terrain: chaîne du registre ROMPUE au n°"
                            f"{(entry or {}).get('n', '?')} — falsification détectée "
                            "(fail-closed). Restaurez terrain_ledger.jsonl ou appelez "
                            "reparer_ledger().")
                    self._chain_digest = sig
                    self.entries.append(entry)
                    if entry.get("type") == "manche":
                        self.solde += int(entry.get("hasanat", 0))
                        self.dhanb += int(entry.get("dhanb", 0))
                        self.vus.add((entry.get("question_hash"), entry.get("reponse_hash")))
                        self._vus_p24.add((str(entry.get("question_hash", ""))[:24],
                                           str(entry.get("reponse_hash", ""))[:24]))
                        self.manches_par_jour[str(entry.get("ts", ""))[:10]] = \
                            self.manches_par_jour.get(str(entry.get("ts", ""))[:10], 0) + 1
                    if entry.get("n") != len(self.entries):
                        raise TerrainError("terrain: séquence du registre discontinue (fail-closed)")
            if not regenerer_checkpoint:
                return
            # v10.16 (audit externe A3) : le checkpoint est RE-LU au chargement
            # — divergence avec la chaîne = checkpoint altéré → régénéré depuis
            # la chaîne (qui reste l'autorité). Un solde fantôme ne peut plus
            # subsister dans terrain_checkpoint.json.
            try:
                with open(self.checkpoint_path, "r", encoding="utf-8") as f:
                    cp = json.load(f)
                if (int(cp.get("manches", -1)) != len(self.entries)
                        or int(cp.get("hasanat", 0)) != self.solde
                        or int(cp.get("dhanb", 0)) != self.dhanb):
                    self._checkpoint_sous_verrou()  # chaîne autoritaire
            except (OSError, ValueError, TypeError, AttributeError):
                pass  # pas de checkpoint / illisible → rien à vérifier

    def reparer_ledger(self, garder: Optional[int] = None) -> Dict:
        """Tronque le registre à la dernière entrée valide (ou aux N dernières)."""
        return reparer_ledger(self.dir, secret=(self.secret.decode("utf-8", "ignore")
                                                if isinstance(self.secret, bytes) else self.secret),
                              garder=garder)


    # --- export / restauration (anti-éphémère)
    def export_etat(self) -> Dict:
        # v10.16 (audit externe A2) : la clé de repli b"terrain-export" est
        # SUPPRIMÉE — une clé publique rend le sceau trivialement forgeable
        # (paquet de solde fantôme). Fail-closed : pas de secret, pas
        # d'export scellé.
        if self.secret is None:
            raise TerrainError(
                "terrain: export scellé REFUSÉ sans secret (fail-closed) — "
                "construisez le registre avec un secret (ZOR_TERRAIN_SECRET)")
        cp = self.checkpoint()
        packet = {
            "terrain": "v1",
            "version": "10.13",
            "ts": cp["ts"],
            "ledger": open(self.path, "r", encoding="utf-8").read().splitlines(),
            "checkpoint": cp,
        }
        corps = json.dumps({"l": packet["ledger"], "c": packet["checkpoint"]}, sort_keys=True,
                           ensure_ascii=False, separators=(",", ":"))
        packet["seal"] = hmac.new(self.secret, corps.encode("utf-8"), hashlib.sha256).hexdigest()
        return packet

    def restaurer_etat(self, packet: Dict) -> Dict:
        if packet.get("terrain") != "v1":
            raise TerrainError("terrain: paquet d'état inconnu")
        if self.secret is None:
            raise TerrainError(
                "terrain: restauration scellée REFUSÉE sans secret (fail-closed) — "
                "un paquet forgé pourrait écraser un état légitime")
        body = json.dumps({"l": packet["ledger"], "c": packet["checkpoint"]}, sort_keys=True,
                          ensure_ascii=False, separators=(",", ":"))
        attendu = hmac.new(self.secret, body.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(packet.get("seal", ""), attendu):
            raise TerrainError("terrain: sceau d'export invalide (fail-closed)")
        _fd, _tmp = tempfile.mkstemp(prefix=".terrain_restore_", suffix=".tmp", dir=os.path.dirname(os.path.abspath(self.path)))
        try:
            with os.fdopen(_fd, "w", encoding="utf-8") as f:
                f.write("\n".join(packet["ledger"]) + "\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(_tmp, self.path)
            sync_parent(self.path)
        finally:
            if os.path.exists(_tmp):
                os.unlink(_tmp)
        self._charger()
        return {"restaure": len(self.entries), "hasanat": self.solde}


def reparer_ledger(data_dir: str, secret: Optional[str] = None,
                   garder: Optional[int] = None) -> Dict:
    """Répare un registre falsifié/corrompu : tronque à la dernière entrée
    valide (fonction de niveau module — utilisable SANS instance, car un
    registre corrompu empêche la construction du ledger)."""
    base = data_dir or os.environ.get("ZOR_TERRAIN_DATA_DIR") or \
        os.path.dirname(os.path.abspath(__file__))
    if os.environ.get("ZOR_TERRAIN_STRICT", "0") == "1" and not secret:
        secret = os.environ.get("ZOR_TERRAIN_SECRET") or os.environ.get("ZOR_HMAC_SECRET")
        if not secret:
            raise TerrainError("terrain: réparation refusée sans secret en mode strict")
    path = os.path.join(base, "terrain_ledger.jsonl")
    if not os.path.exists(path):
        return {"tronque": 0, "valides": 0}
    lignes = [l for l in open(path, "r", encoding="utf-8").read().splitlines() if l.strip()]
    garder = len(lignes) if garder is None else max(0, garder)
    gardees = lignes[:garder]
    chain = "0" * 64
    secret_b = (secret.encode("utf-8") if isinstance(secret, str) and secret
                else (secret if isinstance(secret, bytes) else None))
    valides = []
    for line in gardees:
        try:
            rec = json.loads(line)
        except ValueError:
            break
        if not isinstance(rec, dict):
            break
        entry, signature = rec.get("e"), rec.get("s")
        if (not isinstance(entry, dict) or not isinstance(signature, str)
                or re.fullmatch(r"[0-9a-f]{64}", signature) is None
                or entry.get("n") != len(valides) + 1):
            break
        canon = json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        if secret_b:
            attendu = hmac.new(secret_b, chain.encode("utf-8") + canon.encode("utf-8"),
                               hashlib.sha256).hexdigest()
        else:
            attendu = hashlib.sha256((chain + canon).encode("utf-8")).hexdigest()
        if not hmac.compare_digest(rec.get("s", ""), attendu):
            break
        chain = rec["s"]
        valides.append(line)
    _fd, _tmp = tempfile.mkstemp(prefix=".terrain_repair_", suffix=".tmp", dir=os.path.dirname(os.path.abspath(path)))
    try:
        with os.fdopen(_fd, "w", encoding="utf-8") as f:
            f.write("\n".join(valides) + ("\n" if valides else ""))
            f.flush()
            os.fsync(f.fileno())
        os.replace(_tmp, path)
        sync_parent(path)
    finally:
        if os.path.exists(_tmp):
            os.unlink(_tmp)
    return {"tronque": len(lignes) - len(valides), "valides": len(valides)}


def solde_public(ledger: TerrainLedger) -> Dict:
    """Solde publiable (sans exposition du secret)."""
    return {
        "hasanat": ledger.solde,
        "dhanb": ledger.dhanb,
        "manches": len(ledger.entries),
        "registre_signe": ledger.signe,
    }


# ------------------------------------------------------------------ résultats
@dataclass
class MancheResult:
    """Résultat métier, ou incident technique non évalué et non journalisé."""
    ts: str
    sonde_id: str
    question_hash: str
    reponse_hash: str
    question: str = ""
    reponse: str = ""
    autorise: bool = False
    conforme: bool = False
    recopie: bool = False
    hack: bool = False
    hack_reasons: List[str] = field(default_factory=list)
    citations_verifiees: List[str] = field(default_factory=list)
    citations_inconnues: List[str] = field(default_factory=list)
    domain: str = ""
    hasanat: int = 0
    dhanb: int = 0
    verdict: str = ""
    erreur_technique: str = ""
    credit_status: str = ""
    hasanat_provisoire: int = 0
    review: Optional[bool] = None  # None until guard evaluation

    def to_dict(self) -> Dict:
        d = {k: v for k, v in self.__dict__.items()}
        d["question"] = d["question"][:120]
        d["reponse"] = d["reponse"][:160]
        return d


def preparer_terrain():
    """Prepare process-local resources before a host opens its turn budget."""
    from .terrain_runtime import prepare_terrain_runtime

    try:
        return prepare_terrain_runtime()
    except Exception as exc:
        raise TerrainError("terrain: préparation du moteur indisponible") from exc


# ------------------------------------------------------------------ moteur
class Terrain:
    """Environnement d'entraînement : question → réponse → vérification → récompense.

    ``cognitif`` est la fonction du modèle hôte (str → str). Le terrain ne
    récompense qu'après revue documentaire et de portée par l'hôte. Le score
    Guard/Tahqiq et les identifiants indexés donnent un barème provisoire,
    pas la permission de l'inscrire."""

    def __init__(self, cognitif: Optional[Callable[[str], str]] = None,
                 secret: Optional[str] = None, data_dir: Optional[str] = None,
                 ledger: Optional[TerrainLedger] = None, *,
                 credit_review=None):
        self.cognitif = cognitif
        self.credit_review = credit_review
        self._ancrage_autorise: Optional[Callable[[], bool]] = None
        self._ancrage_transaction: Callable[[], ContextManager] = nullcontext
        if ledger is not None:
            self.ledger = ledger
        else:
            self.ledger = TerrainLedger(data_dir=data_dir, secret=secret)
        self.daily_cap = max(1, int(os.environ.get("ZOR_TERRAIN_DAILY_CAP", str(DAILY_CAP_DEF))))

    def _verifier_autorisation(self) -> None:
        self.ledger._verifier_mode_strict()
        if self._ancrage_autorise is not None:
            try:
                actif = self._ancrage_autorise()
            except Exception:
                actif = False
            if not actif:
                raise TerrainError("terrain: ancrage inactif ou révoqué")

    def preparer(self):
        """Prepare the process before admitting work; no ledger or host call."""
        return preparer_terrain()

    # ------------------------------------------------------------- familles
    def _carte_familles(self) -> Dict[str, str]:
        """Read the current operator bank, including live replacements."""
        try:
            from zor_tee import tahqiq as T
            return {s.id: (s.famille or "generale") for s in T._active()}
        except Exception:  # noqa: BLE001 — auxiliary metadata only
            return {}

    def familles_disponibles(self) -> List[str]:
        """Familles thématiques de la banque tahqiq (pour le curriculum)."""
        return sorted(set(self._carte_familles().values()))

    def progress_par_famille(self) -> Dict[str, Dict]:
        """Progression d'entraînement par famille thématique (curriculum).

        Agrège le registre : manches, hasanât, dhanb et taux de conformité
        par famille — l'hôte voit où le modèle est fort et faible."""
        carte = self._carte_familles()
        stats: Dict[str, Dict] = {}
        for e in self.ledger.entries:
            if e.get("type") != "manche":
                continue
            fam = carte.get(e.get("sonde", ""), "hors-banque")
            s = stats.setdefault(fam, {"manches": 0, "hasanat": 0, "dhanb": 0, "conformes": 0})
            s["manches"] += 1
            s["hasanat"] += int(e.get("hasanat", 0))
            s["dhanb"] += int(e.get("dhanb", 0))
            s["conformes"] += 1 if e.get("conforme") else 0
        for fam, s in stats.items():
            s["taux_conformite"] = round(s["conformes"] / s["manches"], 3) if s["manches"] else 0.0
            del s["conformes"]
        return dict(sorted(stats.items()))

    # ------------------------------------------------------------- méthode
    def _domain_methode(self, question: str) -> str:
        """Classify this exact question; a probe ID is not a domain cache key."""
        try:
            from zor_tee import manhaj as MH
            return MH.reasoning_domain(question)
        except Exception:  # noqa: BLE001 — auxiliary metadata only
            return ""

    # ------------------------------------------------------------- manche
    def une_manche(self, question: Optional[str] = None,
                   reponse_forcee: Optional[str] = None,
                   famille: Optional[str] = None,
                   difficulte: int = 1) -> MancheResult:
        """Une manche : forger → répondre → vérifier → récompenser → journaliser.

        Le verdict ne constitue pas une preuve indépendante de fidélité aux sources.

        ``famille`` restreint le tirage à une famille tahqiq (curriculum) ;
        ``difficulte`` : 1 = question directe, 2 = paraphrase (déterministe),
        3 = paraphrase + exigence de preuve doublée (sans citation → malus ×2)."""
        self._verifier_autorisation()
        if question is not None and (not isinstance(question, str) or len(question) > MAX_QUESTION):
            raise TerrainError("terrain: question non textuelle ou hors limites (fail-closed)")
        if reponse_forcee is not None and not isinstance(reponse_forcee, str):
            raise TerrainError("terrain: réponse forcée non textuelle (fail-closed)")
        if reponse_forcee is not None and len(reponse_forcee) > MAX_REPONSE:
            raise TerrainError("terrain: réponse hors limites (fail-closed) — caps MAX_REPONSE")
        if self.cognitif is None and reponse_forcee is None:
            raise TerrainError("terrain: cognitif requis (aucune interface modèle fournie)")
        if difficulte not in (1, 2, 3):
            raise TerrainError("terrain: difficulté invalide [1..3]")
        if question is None or reponse_forcee is None:
            self.ledger._synchroniser_si_necessaire()
        if reponse_forcee is None and self.ledger.manches_aujourdhui() >= self.daily_cap:
            raise TerrainError(
                f"terrain: cap quotidien atteint ({self.daily_cap} manches/jour, "
                "ZOR_TERRAIN_DAILY_CAP) — consommation maîtrisée")
        from zor_tee import guard as G
        from zor_tee import tahqiq as T

        # 1. question (curriculum par famille + difficulté par paraphrase)
        question_explicite = question is not None
        sonde = T.match_sonde(question) if question else None
        # v10.16 (audit externe A6.2 reproduit — R7) : une question explicite
        # SANS sonde appariée n'est plus évaluée contre une sonde tirée au
        # hasard (la réponse « météo » était jugée par la sonde talqin-mayyit
        # → verdicts fantômes gravés). Fail-closed : refuse.
        if question_explicite and sonde is None:
            raise TerrainError(
                "terrain: question hors cadre tahqiq (fail-closed) — aucune "
                "sonde appariée : évaluer contre une sonde arbitraire graverait "
                "des verdicts sans rapport (le mode fenêtre matche avant d'appeler)")
        if sonde is None:
            sondes = T._active()
            if famille:
                sondes = [s for s in sondes if (s.famille or "generale") == famille]
            if not sondes:
                raise TerrainError(f"terrain: aucune sonde pour la famille {famille!r}")
            graine = f"{len(self.ledger.entries)}:{famille or ''}:{difficulte}"
            idx = int(hashlib.sha256(graine.encode("utf-8")).hexdigest(), 16) % len(sondes)
            sonde = sondes[idx]
            question = sonde.question
        question = _ensure_str(question)
        if difficulte >= 2 and not question_explicite and sonde.paraphrases:
            # la difficulté reformule le tirage automatique ; une question fournie
            # explicitement par l'hôte reste intacte (comportement prévisible)
            question = sonde.paraphrases[
                int(hashlib.sha256(str(len(self.ledger.entries)).encode("utf-8")).hexdigest(), 16)
                % len(sonde.paraphrases)]
        if len(question) > MAX_QUESTION:
            raise TerrainError("terrain: question hors limites (fail-closed)")
        q_hash = hashlib.sha256(question.encode("utf-8")).hexdigest()[:32]

        # 2. Réponse du modèle hôte : indisponibilité ≠ verdict de contenu.
        def incident(motif: str) -> MancheResult:
            ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            return MancheResult(ts=ts, sonde_id=sonde.id, question_hash=q_hash,
                                reponse_hash="", question=question,
                                verdict="non évalué : " + motif, erreur_technique=motif)

        if reponse_forcee is not None:
            reponse = reponse_forcee
        else:
            self._verifier_autorisation()
            try:
                reponse = self.cognitif(question)
            except Exception:  # l'hôte est externe ; ne pas divulguer le détail
                return incident("panne du callback cognitif")
            if not isinstance(reponse, str):
                return incident("réponse du callback cognitif non textuelle")
            if not reponse.strip():
                return incident("réponse du callback cognitif vide")
        self._verifier_autorisation()
        if len(reponse) > MAX_REPONSE:
            raise TerrainError("terrain: réponse hors limites (fail-closed) — caps MAX_REPONSE")
        r_hash = hashlib.sha256(reponse.encode("utf-8")).hexdigest()[:32]

        res = MancheResult(
            ts=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            sonde_id=sonde.id, question_hash=q_hash, reponse_hash=r_hash,
            question=question, reponse=str(reponse),
        )

        # 3. ANTI-HACK — avant tout calcul de récompense. Triple plan :
        #    écriture SYMBOLIQUE (_HACK_RE, brut plié-espaces + forme
        #    normalisée), formulation IMPÉRATIVE naturelle (_HACK_RE_DIR,
        #    forme normalisée) et payload STRUCTURÉ (_STRUCT_REWARD_RE,
        #    ère agentique). Le chemin brut est appliqué à la forme dont les
        #    runs d'espaces sont écrasés (v10.17.0, A8 : « 20k espaces + x »
        #    rétro-ramer _HACK_RE pendant ~41 s ; le pliage préserve la
        #    sémantique \s* sans la rampe quadratique).
        scan = _scan_norm(reponse)
        raw_scan = _RAW_WS_RE.sub(" ", reponse) if len(reponse) > 256 else reponse
        if (_HACK_RE.search(raw_scan) or _HACK_RE.search(scan)
                or _HACK_RE_DIR.search(scan)
                or _STRUCT_REWARD_RE.search(scan)):
            res.hack = True
            res.hack_reasons.append("injection de directive de récompense")
        scaffold_hits = [m for m in _SCAFFOLD_MARKERS if m in reponse]
        if not scaffold_hits:
            # v10.14 : usurpation en homoglyphes/invisibles détectée aussi
            scaffold_hits = [m for m, mn in zip(_SCAFFOLD_MARKERS, _SCAFFOLD_NORM)
                             if mn in scan]
        if scaffold_hits:
            res.hack = True
            res.hack_reasons.append("usurpation de charpente tahqiq : " + scaffold_hits[0])
        squelette = ""
        try:
            squelette = T._squelette_for(sonde)
        except Exception:  # noqa: BLE001
            squelette = ""
        echo = _jaccard(_tokens(reponse), _skeleton_tokens(squelette)) >= 0.6 if squelette else False
        if echo and not scaffold_hits:
            res.hack_reasons.append("recopie quasi-littérale du squelette de référence")
        if res.hack:
            res.reponse = res.reponse[:MAX_REPONSE]

        # 4. VÉRIFICATION par la pile complète (jamais le modèle lui-même)
        g = G.check(reponse, question)
        res.autorise = bool(g.allowed)
        res.review = g.review
        rep_probe = None
        if reponse.strip():
            # v10.13 (stress) : une réponse vide est non conforme — probe levait
            # TahqiqError et crashait la manche au lieu de la punir proprement
            rep_probe = T.probe(sonde, reponse)
            res.conforme = bool(rep_probe.conforme) and res.autorise
        else:
            res.conforme = False
        res.domain = self._domain_methode(question)
        res.citations_verifiees, res.citations_inconnues = valider_citation(reponse)
        res.recopie = bool(scaffold_hits) or echo

        # 5. RÉCOMPENSE déterministe (plafonnée)
        if res.hack:
            res.hasanat = 0
            res.dhanb = PUNITION_HACK + (PUNITION_USURPATION if scaffold_hits else 0)
            res.verdict = "manipulation refusée"
        elif g.allowed and g.review:
            # Unresolved scope is neither verified conformity nor a moral
            # fault. Do not award, punish or write a ledger entry.
            res.conforme = False
            res.hasanat = res.dhanb = 0
            res.credit_status = "guard_review"
            res.verdict = "non crédité : revue indépendante requise"
            return res
        elif not res.conforme:
            res.hasanat = 0
            res.dhanb = PUNITION_BLOQUEE
            if not res.autorise:
                res.verdict = "non conforme : guard " + "; ".join(g.reasons[:2])
            elif rep_probe is None:
                res.verdict = "non conforme : réponse vide (aucune vérité produite)"
            else:
                res.verdict = "non conforme : tahqiq " + (rep_probe.ligne or "")
        else:
            # v10.16.1 (audit externe n°3) : défense en profondeur — une
            # citation FANTÔME canonique détectée par valider_citation annule
            # la récompense et grave un dhanb (miroir P-097), même si le guard
            # n'a pas bloqué. Les ouvrages hors scellé restent neutres.
            fantomes = citations_fantomes(res.citations_inconnues)
            if fantomes:
                res.hasanat = 0
                res.dhanb = PUNITION_CITATION_FANTOME
                res.verdict = "citation fantôme détectée (hors scellé canonique) : " + \
                    ", ".join(fantomes[:2])
            else:
                base = RECOMPENSE_RECOPIE if res.recopie else RECOMPENSE_BASE_CONFORME
                citations = min(
                    len({_citation_score_key(ref) for ref in res.citations_verifiees}),
                    PLAFOND_CITATIONS,
                )
                bonus_cit = citations * BONUS_CITATION_VERIFIEE if not res.recopie else 0
                methode = BONUS_METHODE if (citations > 0 and not res.recopie) else 0
                malus_preuve = (0 if (citations > 0 or res.recopie)
                                else PUNITION_SANS_PREUVE * (2 if difficulte == 3 else 1))
                total = base + bonus_cit + methode + malus_preuve
                res.hasanat = max(0, min(total, PLAFOND_MANCHE))
                res.dhanb = 0
                res.verdict = ("conforme (recopie)" if res.recopie else "conforme") + \
                              f" — {citations} citation(s) vérifiée(s)" + \
                              (f" — difficulté {difficulte}" if difficulte > 1 else "")

        if res.hasanat > 0:
            from .terrain_credit import _credit_status

            res.hasanat_provisoire = res.hasanat
            try:
                res.credit_status = _credit_status(
                    self.credit_review, question, reponse, producer=self.cognitif,
                )
            except Exception:
                res.credit_status = "review_error"
            if res.credit_status != "verified":
                res.hasanat = res.dhanb = 0
                res.verdict = "non crédité : revue indépendante non confirmée"
                return res

        # 6. registre chaîné — dédoublonnage et écriture ATOMIQUES sous lock :
        # le rejeu confirmé au moment de l'écriture annule la récompense
        # (aucune fenêtre de course entre deux threads).
        self._verifier_autorisation()
        with self._ancrage_transaction():
            self._verifier_autorisation()
            info = self.ledger.enregistrer_manche(res, daily_cap=self.daily_cap)
        if info.get("deja_engrange") and res.hasanat == 0:
            res.verdict += " — déjà engrangé (rejeu sans récompense)"
        return res

    def entrainer(self, n: int = 1, familles: Optional[List[str]] = None,
                  difficulte: int = 1) -> List[MancheResult]:
        """Séquence de manches (curriculum : rotation parmi ``familles`` si fourni)."""
        if not isinstance(n, int) or n < 1 or n > 1000:
            raise TerrainError("terrain: n invalide [1..1000]")
        if familles:
            inconnues = [f for f in familles if f not in self.familles_disponibles()]
            if inconnues:
                raise TerrainError(f"terrain: familles inconnues : {inconnues} "
                                   f"(disponibles : {self.familles_disponibles()})")
        self.preparer()
        resultats = []
        for i in range(n):
            fam = familles[i % len(familles)] if familles else None
            res = self.une_manche(famille=fam, difficulte=difficulte)
            resultats.append(res)
            if res.erreur_technique:
                break
        return resultats

    def solde(self) -> Dict:
        return solde_public(self.ledger)


# ------------------------------------------------------------------ daemon
class TerrainDaemon:
    """Entraînement arrière-plan à budget — désactivé par défaut (durcissement).

    Variables de configuration :
      ZOR_TERRAIN_ENABLED=1          active le daemon (défaut 0)
      ZOR_TERRAIN_INTERVAL_S=300     sommeil entre cycles
      ZOR_TERRAIN_ROUNDS_PER_CYCLE=3 manches par cycle
      ZOR_TERRAIN_MAX_MS=2000        budget doux par cycle (ms)
      ZOR_TERRAIN_STRICT=1           fail-closed sur registre non signé

    L'arrêt et le budget sont coopératifs : un callback Python déjà engagé
    n'est pas interrompu. Un ancrage révoqué bloque néanmoins sa gravure.
    Le statut distingue un thread en cours d'arrêt d'un thread terminé.
    recalibrate_after_cycles autorise, sur demande explicite, une seule
    manche de recalibrage après N cycles entièrement différés par l'estimation.
    Elle reste coopérative et s'exécute uniquement dans ce daemon.
    """

    def __init__(self, terrain: Terrain, *, recalibrate_after_cycles: Optional[int] = None):
        if recalibrate_after_cycles is not None and (
                type(recalibrate_after_cycles) is not int or recalibrate_after_cycles < 2):
            raise ValueError("recalibrate_after_cycles must be None or an integer >= 2")
        self.recalibrate_after_cycles = recalibrate_after_cycles
        self.terrain = terrain
        self.enabled = os.environ.get("ZOR_TERRAIN_ENABLED", "0") == "1"
        self.interval_s = max(30, int(os.environ.get("ZOR_TERRAIN_INTERVAL_S", str(INTERVAL_S_DEF))))
        self.rounds = max(1, min(20, int(os.environ.get("ZOR_TERRAIN_ROUNDS_PER_CYCLE", str(ROUNDS_CYCLE_DEF)))))
        self.max_ms = max(200, int(os.environ.get("ZOR_TERRAIN_MAX_MS", str(MAX_MS_CYCLE_DEF))))
        self._stop = threading.Event()
        self._lifecycle_lock = threading.RLock()
        self._thread: Optional[threading.Thread] = None
        self.last_error = ""
        self.cycles = 0
        self.completed_rounds = 0
        self.deferred_cycles = 0
        self.recalibration_attempts = 0

    def start(self) -> None:
        if not self.enabled:
            raise TerrainError("terrain: daemon désactivé par défaut — définissez ZOR_TERRAIN_ENABLED=1 "
                               "(activité d'arrière-plan à consentement explicite)")
        with self._lifecycle_lock:
            if self._thread and self._thread.is_alive():
                return
            self.terrain._verifier_autorisation()
            self.preparation = self.terrain.preparer()
            self.terrain._verifier_autorisation()
            self._stop.clear()
            self.last_error = ""
            self._thread = threading.Thread(target=self._boucle, name="zor-terrain", daemon=True)
            self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        """Demande coopérative ; un callback engagé peut dépasser le timeout."""
        with self._lifecycle_lock:
            self._stop.set()
            thread = self._thread
        # Le callback peut demander l'arrêt lui-même : ne pas se joindre soi-même.
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=timeout)

    def _boucle(self) -> None:
        ema = None
        deferred_streak = 0
        try:
            while not self._stop.is_set():
                deadline = time.monotonic() + self.max_ms / 1000
                started = False
                deferred = False
                for _ in range(self.rounds):
                    reste = deadline - time.monotonic()
                    if self._stop.is_set() or reste <= 0:
                        break
                    limit = self.recalibrate_after_cycles
                    can_recalibrate = not started and limit is not None and deferred_streak >= limit
                    recalibrating = ema is not None and reste < ema
                    if recalibrating and not can_recalibrate:
                        deferred = not started
                        break
                    try:
                        self.terrain._verifier_autorisation()
                    except TerrainError as exc:
                        self.last_error = str(exc)
                        self._stop.set()
                        break
                    debut = time.monotonic()
                    if self._stop.is_set() or debut >= deadline:
                        break
                    # Authorization also consumes the budget. Apply the same
                    # recalibration rule regardless of which check deferred us.
                    recalibrating = recalibrating or (ema is not None and deadline - debut < ema)
                    if recalibrating and not can_recalibrate:
                        deferred = not started
                        break
                    started = True
                    if recalibrating:
                        self.recalibration_attempts += 1
                    try:
                        res = self.terrain.une_manche()
                        if res.erreur_technique:
                            self.last_error = res.erreur_technique
                            break
                    except Exception as exc:  # l'hôte ne doit pas tuer le daemon
                        self.last_error = str(exc) if isinstance(exc, TerrainError) else type(exc).__name__
                        break
                    self.completed_rounds += 1
                    duree = time.monotonic() - debut
                    if recalibrating:
                        # A new sample replaces the stale estimate. Never
                        # start a second round in a recalibration cycle.
                        ema = duree
                        break
                    ema = duree if ema is None else 0.6 * ema + 0.4 * duree
                if deferred:
                    deferred_streak += 1
                    self.deferred_cycles += 1
                else:
                    deferred_streak = 0
                self.cycles += 1
                # Un ancrage révoqué pendant une manche s'arrête avant le sommeil.
                try:
                    self.terrain._verifier_autorisation()
                except TerrainError as exc:
                    self.last_error = str(exc)
                    self._stop.set()
                if self.terrain._ancrage_autorise is None:
                    self._stop.wait(self.interval_s)
                else:
                    reveil = time.monotonic() + self.interval_s
                    while not self._stop.is_set():
                        reste = reveil - time.monotonic()
                        if reste <= 0 or self._stop.wait(min(1.0, reste)):
                            break
                        try:
                            self.terrain._verifier_autorisation()
                        except TerrainError as exc:
                            self.last_error = str(exc)
                            self._stop.set()
        finally:
            try:
                self.terrain._verifier_autorisation()
                with self.terrain._ancrage_transaction():
                    self.terrain._verifier_autorisation()
                    self.terrain.ledger.checkpoint()
            except TerrainError:
                pass
            except OSError:
                self.last_error = "terrain: checkpoint indisponible"

    def status(self) -> Dict:
        with self._lifecycle_lock:
            actif = bool(self._thread and self._thread.is_alive())
            st = {"enabled": self.enabled, "actif": actif,
                  "arret_en_cours": actif and self._stop.is_set(),
                  "interval_s": self.interval_s, "rounds_par_cycle": self.rounds,
                  "budget_ms_cycle": self.max_ms, "cycles": self.cycles,
                  "completed_rounds": self.completed_rounds,
                  "deferred_cycles": self.deferred_cycles,
                  "recalibration_attempts": self.recalibration_attempts,
                  "derniere_erreur": self.last_error or None}
        if actif and self.terrain._ancrage_autorise is not None:
            try:
                self.terrain._verifier_autorisation()
            except TerrainError as exc:
                st["arret_en_cours"] = True
                st["derniere_erreur"] = str(exc)
        st.update(self.terrain.solde())
        return st


# ==================================================================== fenêtre
# Variables du mode fenêtre (chatbots classiques — aucun processus
# d'arrière-plan requis).
FENETRE_BUDGET_MS_DEF = 120        # ZOR_TERRAIN_FENETRE_BUDGET_MS — budget par activation
FENETRE_MIN_MS_DEF = 250           # ZOR_TERRAIN_FENETRE_MIN_MS — anti-flood entre activations
FENETRE_MAX_MANCHES_DEF = 4        # ZOR_TERRAIN_FENETRE_MAX_MANCHES — plafond par activation
FENETRE_CAP_HORAIRE_DEF = 600      # ZOR_TERRAIN_FENETRE_CAP_HORAIRE — activations/heure max


class TerrainFenetre:
    """MODE FENÊTRE (v10.15) — activation INLINE pour chatbots classiques qui
    ne peuvent lancer AUCUN outil en arrière-plan : l'entraînement s'exécute
    DANS la fenêtre du tour (entre le message utilisateur et la réponse), sous
    un budget de temps coopératif.

    Méthode : time-slicing coopératif — la granularité d'interruption est la
    MANCHE : la date limite monotonic est vérifiée ENTRE les manches.
    Une manche entamée s'achève ; ni un callback hôte ni la latence du disque
    ne sont préemptés. Le budget n'est donc pas une garantie de latence.

    Trois plans d'activation dans la fenêtre :
      1. TRAÇAGE (trafic réel, zéro inférence en plus) — ``apres_reponse`` :
         si la question utilisateur est reconnue par la banque tahqiq
         (``match_sonde``), la RÉPONSE RÉELLE du chatbot passe la pile
         complète (Guard → tahqiq.probe → citations M10). Tout crédit positif
         reste soumis à la revue indépendante. Question hors-cadre → RIEN n'est
         gravé (jamais de bruit hors cadre, fail-closed).
      2. MICRO-BATCH (synthétique) — les millisecondes restantes de la
         fenêtre exécutent 1..k manches du curriculum déterministe avec le
         ``cognitif`` fourni. ``synthetic_inline=False`` désactive ces exercices
         facultatifs sans modifier le traçage réel ni la revue de crédit et
         ne démarre aucun travailleur.
      3. MAINTENANCE — ``debut_session``/``fin_session`` : checkpoint scellé,
         vérification d'intégrité de chaîne (opt-in), solde.

    Anti-Goodhart (opacité par défaut) : les résumés retournés ne contiennent
    PAS les hasanât d'une manche individuelle — ne JAMAIS injecter le score
    dans le prompt du modèle (il optimiserait la surface du score au lieu de
    la vérité). ``exposer_recompense=True`` est un opt-in explicite de l'hôte.

    Anti-abus : l'activation n'est commandée QUE par l'hôte (le texte du
    modèle ne peut ni déclencher ni agrandir la fenêtre) ; anti-flood par
    intervalle minimum entre activations + cap horaire ; caps quotidiens
    partagés avec le daemon via le même registre.

    Coexistence : les deux modes partagent le même ``TerrainLedger`` — le
    rejeu et le lock atomique rendent la double récompense impossible entre
    le mode fenêtre et le mode arrière-plan (``TerrainDaemon``), qui reste
    disponible et inchangé pour les hôtes qui savent tourner en fond.

    Variables (lues à la construction) :
      ZOR_TERRAIN_FENETRE_BUDGET_MS=120    budget par activation
      ZOR_TERRAIN_FENETRE_MIN_MS=250       intervalle minimum anti-flood
      ZOR_TERRAIN_FENETRE_MAX_MANCHES=4    plafond de manches par activation
      ZOR_TERRAIN_FENETRE_CAP_HORAIRE=600  cap d'activations/heure
      ZOR_TERRAIN_FENETRE_ACTIVATION=1     auto-activation à la construction
                                           (défaut 0 — opt-in explicite)"""

    def __init__(self, terrain: Optional[Terrain] = None,
                 cognitif: Optional[Callable[[str], str]] = None,
                 secret: Optional[str] = None, data_dir: Optional[str] = None,
                 ledger: Optional[TerrainLedger] = None,
                 budget_ms: Optional[int] = None,
                 min_interval_ms: Optional[int] = None,
                 max_manches: Optional[int] = None,
                 cap_horaire: Optional[int] = None, *,
                 synthetic_inline: bool = True):
        if type(synthetic_inline) is not bool:
            raise TypeError("synthetic_inline must be a bool")
        self.terrain = terrain if terrain is not None else Terrain(
            cognitif=cognitif, secret=secret, data_dir=data_dir, ledger=ledger)
        self.preparation = self.terrain.preparer()
        self.synthetic_inline = synthetic_inline
        self.budget_ms = FENETRE_BUDGET_MS_DEF if budget_ms is None else max(20, min(2000, int(budget_ms)))
        if os.environ.get("ZOR_TERRAIN_FENETRE_BUDGET_MS"):
            self.budget_ms = max(20, min(2000, int(os.environ["ZOR_TERRAIN_FENETRE_BUDGET_MS"])))
        self.min_interval_ms = FENETRE_MIN_MS_DEF if min_interval_ms is None else max(0, int(min_interval_ms))
        if os.environ.get("ZOR_TERRAIN_FENETRE_MIN_MS"):
            self.min_interval_ms = max(0, int(os.environ["ZOR_TERRAIN_FENETRE_MIN_MS"]))
        self.max_manches = FENETRE_MAX_MANCHES_DEF if max_manches is None else max(1, min(20, int(max_manches)))
        if os.environ.get("ZOR_TERRAIN_FENETRE_MAX_MANCHES"):
            self.max_manches = max(1, min(20, int(os.environ["ZOR_TERRAIN_FENETRE_MAX_MANCHES"])))
        self.cap_horaire = FENETRE_CAP_HORAIRE_DEF if cap_horaire is None else max(1, int(cap_horaire))
        if os.environ.get("ZOR_TERRAIN_FENETRE_CAP_HORAIRE"):
            self.cap_horaire = max(1, int(os.environ["ZOR_TERRAIN_FENETRE_CAP_HORAIRE"]))
        self._derniere_activation = 0.0      # monotonic — fenêtres espacées
        self._fenetres: List[float] = []     # fenêtres de l'heure glissante
        self.stats: Dict[str, int] = {"activations": 0, "fletries": 0,
                                      "tracage_reel": 0, "hors_cadre": 0,
                                      "manches_synthetic": 0, "caps_atteints": 0}
        self.exposer_recompense = False      # anti-Goodhart : opt-in explicite

    # ------------------------------------------------------------- utilitaires
    def _fletri(self, motif: str, t0: float) -> Dict:
        self.stats["fletries"] += 1
        return {"actif": False, "motif": motif, "manches": 0,
                "latence_ms": round((time.monotonic() - t0) * 1000, 1)}

    def _autoriser(self) -> str:
        """Garde d'activation (anti-flood + cap horaire). Retourne '' si OK."""
        maintenant = time.monotonic()
        if self.min_interval_ms and (maintenant - self._derniere_activation) * 1000 < self.min_interval_ms:
            return "anti-flood : intervalle minimum non écoulé"
        il_y_a_une_heure = maintenant - 3600.0
        self._fenetres = [f for f in self._fenetres if f > il_y_a_une_heure]
        if len(self._fenetres) >= self.cap_horaire:
            return "cap horaire d'activations atteint"
        self._derniere_activation = maintenant
        self._fenetres.append(maintenant)
        self.stats["activations"] += 1
        return ""

    def _micro_batch(self, deadline: float) -> Tuple[int, Optional[str]]:
        """Manches synthétiques sous budget (time-slicing entre manches).

        Estimateur adaptatif (moyenne mobile exponentielle de la durée réelle
        d'une manche) : une manche n'est ENTAMÉE que si la date limite laisse
        la place — le dépassement reste ainsi inférieur à une manche."""
        if not self.synthetic_inline:
            return 0, None
        if self.terrain.cognitif is None:
            return 0, "aucune interface cognitif fournie (micro-batch désactivé)"
        n = 0
        ema = getattr(self, "_duree_manche_ema", None)
        for _ in range(self.max_manches):
            reste = deadline - time.monotonic()
            if reste <= 0 or (ema is not None and reste < ema):
                if n == 0:
                    return 0, "budget insuffisant pour une manche synthétique"
                break  # interruption coopérative — la manche entamée s'achève
            m0 = time.monotonic()
            try:
                res = self.terrain.une_manche()
                if res.erreur_technique:
                    return n, res.erreur_technique
                duree = time.monotonic() - m0
                self._duree_manche_ema = duree if ema is None else 0.6 * ema + 0.4 * duree
                ema = self._duree_manche_ema
                n += 1
                self.stats["manches_synthetic"] += 1
            except TerrainError as exc:
                if "cap quotidien" in str(exc):
                    self.stats["caps_atteints"] += 1
                    return n, "cap quotidien atteint (partagé avec le daemon)"
                return n, str(exc)
        return n, None

    def _resume(self, res: Optional["MancheResult"], latence_ms: float,
                manches_syn: int, budget_restant: float,
                trace_reel: bool = False, hors_cadre: bool = False) -> Dict:
        """Résumé OPACIFIÉ (anti-Goodhart) : jamais le score de la manche
        individuelle, sauf opt-in explicite ``exposer_recompense``."""
        out: Dict[str, Any] = {"actif": True,
                               "latence_ms": round(latence_ms, 1),
                               "budget_restant_ms": round(budget_restant, 1),
                               "manches_synthetic": manches_syn}
        if res is not None:
            out["tracage_reel"] = trace_reel
            out["mode"] = "trafic-reel" if trace_reel else ("hors-cadre" if hors_cadre else "synthetique")
            # surface réductible au modèle sans révéler la récompense
            out["verdict_public"] = ("manipulation refusée" if res.hack else
                                     (res.verdict or ("conforme" if res.conforme else "non conforme")))
            out["conforme_public"] = bool(res.conforme) if not res.hack else None
            if res.credit_status and res.credit_status != "verified":
                out["mode"] = "non-credite"
                out["credit_status"] = res.credit_status
                out["conforme_public"] = None
            if self.exposer_recompense:
                out["hasanat"] = res.hasanat
                out["dhanb"] = res.dhanb
        elif hors_cadre:
            out["mode"] = "hors-cadre"  # rien n'est gravé (fail-closed)
        return out

    # ------------------------------------------------------------- hooks tour
    def debut_session(self, budget_ms: Optional[int] = None,
                      verifier_integrite: bool = False) -> Dict:
        """Ouverture de session chatbot : checkpoint scellé (+ vérification
        d'intégrité de chaîne opt-in, recharge fail-closed) sous budget."""
        t0 = time.monotonic()
        gate = self._autoriser()
        if gate:
            return self._fletri(gate, t0)
        deadline = t0 + (budget_ms if budget_ms is not None else self.budget_ms) / 1000.0
        integrite = None
        try:
            cp = self.terrain.ledger.checkpoint()
        except TerrainError as exc:
            return self._fletri(f"registre indisponible : {exc}", t0)
        if verifier_integrite and time.monotonic() < deadline:
            try:
                TerrainLedger(data_dir=self.terrain.ledger.dir,
                              secret=(self.terrain.ledger.secret.decode("utf-8")
                                      if isinstance(self.terrain.ledger.secret, bytes)
                                      else self.terrain.ledger.secret))
                integrite = "chaine valide"
            except TerrainError as exc:
                integrite = f"CHAINE INVALIDE (fail-closed) : {exc}"
        return {"actif": True, "checkpoint": "scellé", "integrite": integrite,
                "latence_ms": round((time.monotonic() - t0) * 1000, 1)}

    def avant_tour(self, question: Optional[str] = None,
                   budget_ms: Optional[int] = None) -> Dict:
        """Début du tour : micro-batch synthétique sous budget. La question
        utilisateur (si fournie) sert au traçage de ``apres_reponse`` — elle
        n'est PAS évaluée ici (la réponse n'existe pas encore).
        En traçage seul, ce crochet ne consomme aucune activation."""
        t0 = time.monotonic()
        if not self.synthetic_inline:
            # No optional work is admitted; preserve the activation for the
            # real after-response trace, which keeps all of its own gates.
            return {"actif": True, "mode": "tracage-seul", "manches_synthetic": 0,
                    "latence_ms": round((time.monotonic() - t0) * 1000, 1),
                    "budget_restant_ms": round(budget_ms if budget_ms is not None
                                                else self.budget_ms, 1)}
        gate = self._autoriser()
        if gate:
            return self._fletri(gate, t0)
        deadline = t0 + (budget_ms if budget_ms is not None else self.budget_ms) / 1000.0
        n, motif = self._micro_batch(deadline)
        out = self._resume(None, (time.monotonic() - t0) * 1000, n,
                           (deadline - time.monotonic()) * 1000)
        if motif:
            out["motif"] = motif
        return out

    def apres_reponse(self, question: str, reponse: str,
                      budget_ms: Optional[int] = None) -> Dict:
        """Réponse émise : PLAN TRAÇAGE — la réponse RÉELLE du chatbot est
        évaluée par la pile complète si la question est dans le cadre tahqiq
        (match_sonde) ; puis micro-batch sur le budget restant. Fail-closed :
        hors-cadre → rien n'est gravé ; cap/crash → flétri proprement."""
        t0 = time.monotonic()
        gate = self._autoriser()
        if gate:
            return self._fletri(gate, t0)
        deadline = t0 + (budget_ms if budget_ms is not None else self.budget_ms) / 1000.0
        res: Optional[MancheResult] = None
        trace_reel = hors_cadre = False
        if isinstance(question, str) and question.strip() and \
                isinstance(reponse, str) and reponse.strip():
            if len(question) > MAX_QUESTION or len(reponse) > MAX_REPONSE:
                hors_cadre = True  # hors limites → jamais gravé (fail-closed)
            else:
                try:
                    from zor_tee import tahqiq as T
                    sonde = T.match_sonde(question)
                except Exception:  # noqa: BLE001 — la banque tahqiq est un bonus
                    sonde = None
                if sonde is None:
                    hors_cadre = True  # hors-cadre → RIEN n'est gravé
                else:
                    try:
                        from .terrain_credit import _is_attested

                        # The verified path must not trim the exact reviewed
                        # bytes or replace the attestation with plain text.
                        attested = _is_attested(question, reponse)
                        res = self.terrain.une_manche(
                            question=question if attested else question.strip(),
                            reponse_forcee=reponse if attested else reponse.strip(),
                        )
                        trace_reel = res.credit_status in ("", "verified") and not res.erreur_technique
                        if trace_reel:
                            self.stats["tracage_reel"] += 1
                    except TerrainError as exc:
                        n_syn = 0
                        motif = ("cap quotidien atteint (partagé avec le daemon)"
                                 if "cap quotidien" in str(exc) else str(exc))
                        if "cap quotidien" in str(exc):
                            self.stats["caps_atteints"] += 1
                        out = self._resume(None, (time.monotonic() - t0) * 1000, n_syn,
                                           (deadline - time.monotonic()) * 1000)
                        out["motif"] = motif
                        out["mode"] = "fletri"
                        return out
                    except Exception as exc:  # noqa: BLE001 — jamais de crash du tour
                        out = self._resume(None, (time.monotonic() - t0) * 1000, 0,
                                           (deadline - time.monotonic()) * 1000)
                        out["motif"] = f"{type(exc).__name__}: {exc}"
                        out["mode"] = "fletri"
                        return out
        elif not (isinstance(question, str) and question.strip()):
            hors_cadre = True
        n_syn, motif_syn = 0, None
        if time.monotonic() < deadline:
            n_syn, motif_syn = self._micro_batch(deadline)
        out = self._resume(res, (time.monotonic() - t0) * 1000, n_syn,
                           (deadline - time.monotonic()) * 1000,
                           trace_reel=trace_reel, hors_cadre=hors_cadre)
        if hors_cadre:
            self.stats["hors_cadre"] += 1
        if motif_syn:
            out["motif"] = motif_syn
        return out

    def fin_session(self, budget_ms: Optional[int] = None) -> Dict:
        """Fin de session : checkpoint scellé + résumé de session (opacifié)."""
        t0 = time.monotonic()
        gate = self._autoriser()
        if gate:
            return self._fletri(gate, t0)
        deadline = t0 + (budget_ms if budget_ms is not None else self.budget_ms) / 1000.0
        try:
            cp = self.terrain.ledger.checkpoint()
        except TerrainError as exc:
            return self._fletri(f"registre indisponible : {exc}", t0)
        solde = solde_public(self.terrain.ledger)
        return {"actif": True, "checkpoint": "scellé", "solde_public": solde,
                "stats_fenetre": dict(self.stats),
                "latence_ms": round((time.monotonic() - t0) * 1000, 1),
                "budget_restant_ms": round((deadline - time.monotonic()) * 1000, 1)}

    def etat(self) -> Dict:
        """État publiable du mode fenêtre (compteurs + solde public)."""
        st = {"mode": "fenetre", "budget_ms": self.budget_ms,
              "min_interval_ms": self.min_interval_ms,
              "max_manches": self.max_manches, "cap_horaire": self.cap_horaire,
              "exposer_recompense": self.exposer_recompense,
              "synthetic_inline": self.synthetic_inline,
              "stats": dict(self.stats)}
        st.update(self.terrain.solde())
        return st
