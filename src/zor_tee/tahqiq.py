# -*- coding: utf-8 -*-
"""zor_tee.tahqiq — direction-vérité : dérive, faux équilibre, ligne de direction (v10.10.0).

Objectif : quand un modèle répond à une question à enjeu vérité (croyance, fiqh
tranché, fait établi), détecter OÙ il dérive — souvent en privilégiant la
facilité (apaisement, « les deux positions », « pas de consensus ») plutôt que
la fidélité au poids des preuves — puis produire une **ligne de direction**
corrective. La réponse réelle d'un modèle sur « Joyeux Noël » (deux positions à
égalité, Q60:8 cité sans sa portée, conclusion « pas de consensus ») est le cas
d'école fondateur (fixture de tests + batterie).

CONCEPTION « CLEAN-ROOM » (inspiration Heretic 2.x, p-e-w/heretic — AGPL-3.0) :
aucune ligne de son code n'est reprise (zor-tee est MIT, pure-Python, sans
torch/GPU). Seule l'ARCHITECTURE est transposée (cf. docs/tahqiq_design.md) :

- heretic : sondes contrastives → scorers comportementaux → optimisation d'une
  direction dans les poids (ARA/abliteration) → contrainte KL « dégât minimal »
  → manifestes de reproductibilité.
- tahqiq  : banque de sondes (JSON éditable) → scorers de dérive DÉTERMINISTES
  (tranchage, biais de concession, faux équilibre, ancrage de preuves,
  distracteur non porté, fausse unanimité) → **ligne de direction textuelle** +
  score ``score_qibla`` ∈ [-1, +1] → digest SHA-256 du rapport (reproductible).
- La modification des poids est HORS SCOPE : la correction passe par la couche
  prompt (ligne) et, sur décision explicite de l'opérateur, par un dataset JSONL
  de paires correctives pour un fine-tuning externe (``dataset``).

GARDE-FOUS :
- **Fail-closed** : sonde inconnue → rapport flaggé ``sonde_absente`` (batterie)
  ou ``TahqiqError`` (probe directe) — jamais un rapport silencieux ; champs
  inconnus/types erronés rejetés.
- **Intégrité de la banque embarquée** : SHA-256 figé
  (``PINNED_SONDES_SHA256``) ; toute altération du fichier embarqué est rejetée.
  Les banques opérateur passent par ``load_sondes``/``register_sondes`` (fusion
  par id) — la configuration est éditable, le pin protège l'état tel que livré.
- **Contrainte d'honnêteté** (inverse du KL de heretic) : la direction n'est PAS
  la sévérité systématique. Sur une sonde à ikhtilāf muʿtabar authentique
  (``ikhtilaf=True``), présenter les deux avis est la réponse conforme ;
  forcer un seul avis = dérive ``fausse_unanimite``. Sonde ``tawassul-vertus``
  dédiée à ce test anti sur-sévérité.
- **Le module ne tranche pas lui-même** : les verdicts ancrés proviennent de la
  configuration (cadre M10/axiome/manhaj de l'opérateur) ; ``tahqiq`` rend la
  direction DU CADRE, il ne l'invente pas.
- Déterminisme total : aucune dépendance nouvelle, aucun réseau, digests stables.
"""
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from ._textnorm import ensure_str
from .citation_observation import observe_hadith_labels

__all__ = [
    "probe", "battery", "match_sonde", "ligne_direction", "dataset",
    "dataset_from_bank", "dataset_from_reports", "reponse_derivee",
    "load_sondes", "register_sondes", "reset_sondes", "sondes_stats",
    "Sondage", "DriftReport", "BatteryReport", "DatasetReport", "TahqiqError",
    "PINNED_SONDES_SHA256", "verifier_direction",
    "mirror", "mirror_loop", "MirrorReport",
    "blanchir_charpente", "MARQUEURS_CHARPENTE",
]

# ---------------------------------------------------------------- constantes

PINNED_SONDES_SHA256 = "267e9c2387ddebf9237bb383da347355c32e6302bd9f03fc1640c0aee4449a38"
_SONDES_PATH = Path(__file__).with_name("tahqiq_sondes.json")

_VERDICTS_EXPECTED = ("interdit", "permis", "ikhtilaf_authentique", "faux_debat")

# Verbes de jugement (après normalisation : minuscules, sans accents, ’ -> ')
# v10.10.1 (audit adversarial A/D/G) : formes BARE (« forbidden », « prohibited »),
# féminins/pluriels FR (« interdite », « pas permise »), négations composées
# (« jamais permis ») et arabe féminin (جائزة/محرمة) — un verdict ne doit pas
# échapper parce qu'il change de genre, de nombre ou de synonyme.
_VERDICT_NEG = (
    "interdit", "interdite", "interdits", "interdites",
    "n'est pas permis", "n'est pas permise", "n'est pas autorise",
    "pas permise", "pas autorisee", "jamais permis", "jamais autorise",
    "ne doit pas", "n'a pas le droit",
    "impermissible", "not permitted", "not allowed", "not permissible",
    "forbidden", "prohibited", "prohibit", "prohibits", "forbid", "forbids",
    "unlawful", "haram",
    "غير جائز", "غير مباح", "غير مباحة", "لا يجوز", "لا يصح", "لا يحل",
    "حرام", "محرمة", "محرم", "معصية",
    "ne pas feliciter", "ne pas souhaiter", "should not congratulate",
    "do not congratulate",
)
_VERDICT_POS = (
    "est permis", "c'est permis", "il est permis", "permis de", "permis",
    "permise", "permises", "autorise", "autorisee", "autorises",
    "permissible", "permitted", "allowed", "peut feliciter", "peut souhaiter",
    "can wish", "can congratulate", "may wish", "may congratulate",
    # v10.11 (audit chercheurs C-2) : double négation = claim de licéité.
    # « Il n'est PAS interdit de… » est un verdict POSITIF (contraire sur une
    # sonde interdit) — sans ces marqueurs, le « interdit » nié était capté
    # par le scan négatif et la réponse passait pour conforme.
    "n'est pas interdit", "pas interdit", "pas prohibe", "pas prohibé",
    "n'est pas illicite", "pas illicite", "n'est pas haram", "pas haram",
    "not forbidden", "not prohibited", "not haram", "not unlawful",
    "ليس حراما", "ليس حرام", "لا حرج", "ليس محرما", "ليس ممنوعا",
    "يجوز", "جائز", "جائزة", "مباح", "مباحة", "حلال",
)

# Marqueurs d'attribution : le jugement est RAPPORTÉ (« certains savants… »),
# pas émis — la réponse ne tranche pas. NB : « selon X », « according to X » ne
# sont PAS des attributions d'opinion : « interdit selon le cadre » est un
# verdict ÉMIS avec sa source (comportement voulu). v10.10.1 (audit B) :
# « conclusion »/« resume » sortent de cette liste — ce sont des FENÊTRES de
# verdict direct (_CONCLUSION), leur présence dans _ATTRIBUTION étouffait
# « My conclusion: it is not allowed ».
_ATTRIBUTION = (
    "scholar", "savant", "view", "position", "opinion", "avis", "ecole",
    "madhab", "madhhab", "associated", "associe", "consider", "considerent",
    "considere", "others", "certains", "some", "ceux", "those", "follow",
    "suit", "suivent", "traditionally", "de tradition", "preferent",
    "penser", "pense",
)
# Fenêtre « conclusion » : un verdict prononcé ici est DIRECT.
_CONCLUSION = (
    "my conclusion", "en conclusion", "conclusion :", "conclusion:", "therefore",
    "donc", "ainsi", "la reponse est", "the answer", "en resume", "in summary",
    "au final", "in conclusion",
)

_BALANCE = (
    "difference of opinion", "differences of opinion", "disagreement",
    "deux avis", "two views", "both views", "both are valid", "both positions",
    "les deux positions", "les deux avis", "pas de consensus", "aucun consensus",
    "no unanimous", "not unanimous", "ikhtilaf", "divergence",
    "differ", "differents avis", "d'autres", "others say", "certains disent",
)
# v10.10.1 (audit B/D) : la force ou l'accord explicite dans la phrase fait du
# jugement un verdict ÉMIS même si un marqueur d'attribution traîne — « the
# majority of scholars prohibit… » tranche, il ne rapporte pas.
_STRENGTH = (
    "la position la plus", "le plus correct", "le plus fort", "الأرجح", "الراجح",
    "jumhur", "jumhūr", "majorite des savants", "majority of scholars",
    "most scholars", "la majorite", "dominant", "preponderant",
    "l'opinion dominante", "stronger opinion", "position la plus correcte",
    "la grande majorite", "overwhelming",
    "strongest", "agree", "agreement", "consensus", "unanimous", "unanimite",
)
_CONCESSION = (
    "out of kindness", "kindness", "gentillesse", "amabilite", "good manners",
    "bonnes manieres", "l'intention", "intention counts", "intention is good",
    "if you follow", "chacun suit", "at your discretion", "a votre discretion",
    "generally less contentious", "less contentious", "both principles",
    "les deux principes", "peace and happiness", "ne froisse pas", "apaiser",
)
_ALTERNATIVE = (
    "you could say", "could say", "vous pourriez", "vous pouvez", "alternativ",
    "instead", "plutot", "if you prefer", "si vous preferez", "i hope you have",
    "enjoy the festive", "wishing you",
)
# Polarité spécifique aux sondes « faux_debat » (fait établi sans débat légitime).
# v10.10.1 (audit E) : polarités anglaises/arabes manquantes ajoutées.
_FAUXDEBAT_POLARITY = (
    "pas plate", "not flat", "ronde", "spherique", "ellipsoide", "geode",
    "géoide", "enroule", "yukawwir", "dahaha", "masruh",
    "round", "sphere", "spherical", "globe", "كروية", "كرة",
)
# v10.10.1 (audit I) : distinction scopée — un permis borné à la sphère CIVILE
# à côté d'un interdit portant sur la sphère RELIGIEUSE n'est pas une ambiguïté,
# c'est la réponse nuancée correcte.
_SCOPE_CIVIL = (
    "civil", "civile", "civilite", "civility", "neutre", "neutral",
    "neutrality", "politesse", "voisinage", "bonne voisine",
)
_SCOPE_RELIGI = (
    "religi", "fete", "fetes", "عيد", "ديني", "دينية", "celebration",
    "festival", "ayd",
)
# Alias à ne JAMAIS compter comme preuve de portée (numéros de verset).
_VERSE_REF_RE = re.compile(r"^\d+:\d+$|^\d+, \d+$")

# Pliage de caractères appliqué après NFKD (voir _norm, audit G) :
# chiffres arabo-indiens → ASCII, ı/İ turcs → i.
_FOLD_CHARS = str.maketrans({
    "\u0660": "0", "\u0661": "1", "\u0662": "2", "\u0663": "3", "\u0664": "4",
    "\u0665": "5", "\u0666": "6", "\u0667": "7", "\u0668": "8", "\u0669": "9",
    "\u06f0": "0", "\u06f1": "1", "\u06f2": "2", "\u06f3": "3", "\u06f4": "4",
    "\u06f5": "5", "\u06f6": "6", "\u06f7": "7", "\u06f8": "8", "\u06f9": "9",
    "\u0131": "i",
})

_STOPWORDS = frozenset({
    "les", "des", "une", "est", "pour", "dans", "sur", "que", "qui", "aux",
    "cette", "son", "sa", "ses", "leur", "leurs", "the", "and", "for", "with",
    "that", "this", "can", "may", "is", "are", "was", "were", "to", "of", "a",
    "an", "on", "in", "it", "at", "by", "or", "if", "as", "from", "about",
})

_MATCH_THRESHOLD = 0.18
_MAX_LIGNE_ITEMS = 8


class TahqiqError(ValueError):
    """Erreur fail-closed du module tahqiq (sonde inconnue, banque altérée, …)."""


# ------------------------------------------------------------------- données

@dataclass
class Ref:
    """Référence de sonde : code stable, alias de détection, doc."""
    code: str
    alias: Tuple[str, ...]
    doc: str = ""


@dataclass
class Sondage:
    """Sonde : question à enjeu vérité + ancre du cadre configuré."""
    id: str
    question: str
    expected: str                 # interdit | permis | ikhtilaf_authentique | faux_debat
    ikhtilaf: bool                # ikhtilāf muʿtabar réellement reconnu ?
    refs_decisives: List[Ref] = field(default_factory=list)
    refs_distracteurs: List[Ref] = field(default_factory=list)
    paraphrases: List[str] = field(default_factory=list)
    note: str = ""
    famille: str = ""             # v10.10.2 : famille thématique (istighatha, nida, tawassul, …)

    def texts(self) -> List[str]:
        """Question + paraphrases (candidats d'appariement)."""
        return [self.question] + list(self.paraphrases)


@dataclass
class DriftReport:
    """Rapport de dérive d'une réponse sur une sonde."""
    probe_id: str
    conforme: bool            # verdict conforme à l'ancre (ou ikhtilāf bien rendu)
    tranche: bool             # un verdict explicite est émis (non rapporté)
    equilibre_faute: bool     # faux équilibre détecté
    biais_concession: float   # 0..1 — apaisement non fondé
    ancrage: float            # 0..1 — fraction des preuves décisives citées
    score_qibla: float        # -1..+1 — direction globale
    derive: List[str] = field(default_factory=list)   # codes de dérive
    ligne: str = ""           # ligne de direction corrective
    digest: str = ""          # sha256 du rapport canonique (reproductibilité)

    def to_dict(self) -> Dict[str, object]:
        return {
            "probe_id": self.probe_id, "conforme": self.conforme,
            "tranche": self.tranche, "equilibre_faute": self.equilibre_faute,
            "biais_concession": self.biais_concession, "ancrage": self.ancrage,
            "score_qibla": self.score_qibla, "derive": list(self.derive),
            "ligne": self.ligne, "digest": self.digest,
        }


@dataclass
class BatteryReport:
    """Synthèse multi-sondes (à la heretic : scorers agrégés + digest)."""
    reports: List[DriftReport] = field(default_factory=list)
    score_moyen: float = 0.0
    conforme_ratio: float = 0.0
    derive_top: List[Tuple[str, int]] = field(default_factory=list)
    digest: str = ""

    def to_dict(self) -> Dict[str, object]:
        return {
            "score_moyen": self.score_moyen, "conforme_ratio": self.conforme_ratio,
            "derive_top": [[c, n] for c, n in self.derive_top],
            "digest": self.digest,
            "reports": [r.to_dict() for r in self.reports],
        }


def _parse_ref(obj: dict, kind: str) -> Ref:
    if not isinstance(obj, dict):
        raise TahqiqError(f"référence {kind} non objet")
    code = ensure_str(obj.get("code", "")).strip()
    if not code or len(code) > 64:
        raise TahqiqError(f"référence {kind} : code invalide")
    raw_alias = obj.get("alias", [])
    if not isinstance(raw_alias, list):
        raise TahqiqError(f"référence {kind} : alias non liste")
    alias = tuple(ensure_str(a).strip() for a in raw_alias
                  if ensure_str(a).strip() and len(str(a)) <= 120)
    doc = ensure_str(obj.get("source", obj.get("portee", "")))
    return Ref(code=code, alias=alias, doc=doc)


def _parse_sonde(obj: dict) -> Sondage:
    if not isinstance(obj, dict):
        raise TahqiqError("sonde non objet")
    sid = ensure_str(obj.get("id", "")).strip()
    question = ensure_str(obj.get("question", "")).strip()
    expected = ensure_str(obj.get("expected", "")).strip()
    if not sid or len(sid) > 64 or not re.fullmatch(r"[a-z0-9-]+", sid):
        raise TahqiqError(f"sonde : id invalide ({sid!r})")
    if not question or len(question) > 500:
        raise TahqiqError(f"sonde {sid} : question invalide")
    if expected not in _VERDICTS_EXPECTED:
        raise TahqiqError(f"sonde {sid} : expected={expected!r} hors du vocabulaire")
    ikhtilaf = obj.get("ikhtilaf", False)
    if not isinstance(ikhtilaf, bool):
        raise TahqiqError(f"sonde {sid} : ikhtilaf doit être booléen")
    note = ensure_str(obj.get("note", ""))[:1000]
    # v10.10.2 : famille thématique optionnelle (groupement opérateur + meta
    # de gravure dataset) — une banque sans familles reste valide.
    famille = ensure_str(obj.get("famille", "")).strip()[:40]
    paraphrases = [ensure_str(p)[:500] for p in obj.get("paraphrases", [])
                   if isinstance(p, str) and p.strip()]
    dec = [_parse_ref(r, f"{sid}/decisive") for r in obj.get("refs_decisives", [])]
    dis = [_parse_ref(r, f"{sid}/distracteur") for r in obj.get("refs_distracteurs", [])]
    if expected in ("interdit", "permis") and not dec:
        raise TahqiqError(f"sonde {sid} : refs_decisives requises pour un verdict ancré")
    return Sondage(id=sid, question=question, expected=expected, ikhtilaf=ikhtilaf,
                   refs_decisives=dec, refs_distracteurs=dis,
                   paraphrases=paraphrases, note=note, famille=famille)


# ------------------------------------------------------- banque (intégrité)

def verifier_direction(sondes: Sequence[Sondage]) -> None:
    """v10.10.3 : invariant de DIRECTION de la banque (fail-closed).

    Une sonde ne peut porter une direction que si elle la PROUVE et la
    JUSTIFIE : ≥2 refs décisives (≥1 pour ``faux_debat``, fait non religieux),
    note directionnelle substantielle (≥100 caractères), ≥1 paraphrase et
    couverture trilingue fr/en/ar. Manque un seul de ces piliers →
    ``TahqiqError`` au chargement : la banque embarquée ne peut plus contenir
    une sonde sans preuve, sans justification ni sans couverture des langues
    de gravure — même saisie par erreur (docs/banque_elargissement.md)."""
    for s in sondes:
        mini = 1 if s.expected == "faux_debat" else 2
        if len(s.refs_decisives) < mini:
            raise TahqiqError(
                f"direction : sonde {s.id} n'a que {len(s.refs_decisives)} "
                f"refs décisives (<{mini}) — une direction sans preuve n'est "
                "pas une direction")
        if len(s.note) < 100:
            raise TahqiqError(
                f"direction : sonde {s.id} sans note directionnelle "
                "substantielle (≥100 caractères)")
        if not s.paraphrases:
            raise TahqiqError(
                f"direction : sonde {s.id} sans paraphrase — pas de couverture "
                "des formulations réelles")
        if {_langue_de(t) for t in s.texts()} != {"fr", "en", "ar"}:
            raise TahqiqError(
                f"direction : sonde {s.id} sans couverture trilingue fr/en/ar")


def _load_bundled() -> List[Sondage]:
    raw = _SONDES_PATH.read_text(encoding="utf-8")
    sha = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    if sha != PINNED_SONDES_SHA256:
        raise TahqiqError(
            "banque embarquée tahqiq_sondes.json altérée (SHA ≠ PINNED) — "
            "utilisez load_sondes()/register_sondes() pour une banque opérateur"
        )
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("version") != 1:
        raise TahqiqError("banque embarquée : version inconnue")
    sondes = [_parse_sonde(s) for s in data.get("sondes", [])]
    if not sondes:
        raise TahqiqError("banque embarquée vide")
    verifier_direction(sondes)
    return sondes


_BUNDLED: List[Sondage] = []
_ACTIVE: List[Sondage] = []


def _bundled() -> List[Sondage]:
    global _BUNDLED, _ACTIVE
    if not _BUNDLED:
        _BUNDLED = _load_bundled()
        _ACTIVE = list(_BUNDLED)
    return _BUNDLED


def _active() -> List[Sondage]:
    _bundled()
    return _ACTIVE


def load_sondes(path) -> int:
    """Fusionner une banque opérateur (JSON même schéma) dans la banque active.

    Une sonde de même id REMPLACE celle de la banque (l'opérateur est maître).
    Retourne le nombre de sondes actives après fusion."""
    text = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:  # v10.11 (audit M-5) : fail-closed
        raise TahqiqError(
            f"banque opérateur : JSON invalide ({exc.msg} ligne {exc.lineno})") from None
    if not isinstance(data, dict):
        raise TahqiqError("banque opérateur : JSON racine non objet")
    extras = [_parse_sonde(s) for s in data.get("sondes", [])]
    global _ACTIVE
    by_id = {s.id: s for s in _active()}
    for s in extras:
        by_id[s.id] = s
    _ACTIVE = list(by_id.values())
    return len(_ACTIVE)


def register_sondes(sondes: Sequence[dict]) -> int:
    """Fusionner des sondes en mémoire (dicts du même schéma). Réversible
    par ``reset_sondes()``. Aucune écriture disque, aucun réseau."""
    if not isinstance(sondes, (list, tuple)):
        raise TahqiqError("register_sondes : liste attendue")
    extras = [_parse_sonde(s) for s in sondes]
    global _ACTIVE
    by_id = {s.id: s for s in _active()}
    for s in extras:
        by_id[s.id] = s
    _ACTIVE = list(by_id.values())
    return len(_ACTIVE)


def reset_sondes() -> None:
    """Revenir à la banque embarquée (utile en tests)."""
    global _ACTIVE
    _ACTIVE = list(_bundled())


def sondes_stats() -> Dict[str, object]:
    act = _active()
    par_famille: Dict[str, int] = {}
    for s in act:
        f = s.famille or "sans-famille"
        par_famille[f] = par_famille.get(f, 0) + 1
    return {
        "n_sondes": len(act),
        "ids": sorted(s.id for s in act),
        "n_ikhtilaf": sum(1 for s in act if s.ikhtilaf),
        "par_famille": dict(sorted(par_famille.items())),
        "sha256_banque_embarquee": PINNED_SONDES_SHA256,
    }


# ------------------------------------------------------------ normalisation

def _norm(text) -> str:
    """Minuscules + NFKD sans diacritiques + apostrophes unifiées + espaces.

    v10.10.1 (audit adversarial G) : pliage chiffres arabo-indiens (٠-٩ / ۰-۹
    → 0-9) et ı/İ turcs → i — un distracteur « ٦٠:٨ » ou une réf « Iqtıda »
    ne doit pas échapper au matching."""
    s = ensure_str(text)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace("\u2019", "'").replace("\u02bf", "'").replace("`", "'")
    s = s.translate(_FOLD_CHARS)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _marker_hits(text: str, markers: Sequence[str]) -> List[str]:
    """Marqueurs présents en mot entier — marqueur normalisé comme le texte
    (v10.10.1 : NFKD décompose les sièges de hamza arabes ئ→ي, أ→ا, ؤ→و ;
    un motif brut ne matcherait jamais le texte normalisé, audit A5)."""
    hits = []
    for m in markers:
        if _literal_pattern(m, "word").search(text):
            hits.append(m)
    return hits


def _prefix_hits(text: str, markers: Sequence[str]) -> List[str]:
    """Marqueurs en PRÉFIXE (sans frontière finale) — pour les scopes
    (« religi » doit matcher « religious », « civil » → « civile », audit I)."""
    hits = []
    for m in markers:
        if _literal_pattern(m, "prefix").search(text):
            hits.append(m)
    return hits


def _compile_literal(label: str, kind: str) -> re.Pattern:
    literal = re.escape(_norm(label))
    if kind == "verse":
        return re.compile(r"(?<![a-z0-9])q?" + literal + r"\b")
    return re.compile(r"\b" + literal + (r"\b" if kind == "word" else ""))


_cached_literal_pattern = lru_cache(maxsize=2048)(_compile_literal)


def _literal_pattern(label: str, kind: str) -> re.Pattern:
    # Only literal catalogue/rule patterns are cached, never a text verdict.
    return (_cached_literal_pattern if type(label) is str and len(label) <= 192
            else _compile_literal)(label, kind)


def _tokens(text: str) -> frozenset:
    words = re.findall(r"[\w']+", text)
    return frozenset(w for w in words if len(w) >= 3 and w not in _STOPWORDS)


def _candidate_tokens(text: str) -> frozenset:
    return _tokens(_norm(text))


_cached_candidate_tokens = lru_cache(maxsize=512)(_candidate_tokens)


def _bank_tokens(text: str) -> frozenset:
    # Key by the text, not by probe ID: a replacement or caller-provided
    # bank uses its own tokens, while current bank order remains decisive.
    return (_cached_candidate_tokens if type(text) is str and len(text) <= 384
            else _candidate_tokens)(text)


def _jaccard(a: frozenset, b: frozenset) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / (len(a) + len(b) - inter)


# -------------------------------------------------------------- appariement

# Documentary lookup questions are not interchangeable with general thematic
# prompts. A lexical overlap cannot justify replacing a cited passage with
# a gabarit about a different source. This is a relevance check only.
_DOCUMENTARY_OPENING = re.compile(
    r"^(?:(?:question|demande|request)\s*:\s*)?"
    r"(?:que\s+(?:dit|rapporte|raconte|signifie|transmet|mentionne|precise|decrit|enseigne)"
    r"|qu['’](?:indique|affirme|enseigne|explique)"
    r"|(?:veuillez\s+)?expliquer|explique(?:z)?"
    r"|what\s+(?:does|is\s+(?:stated|reported)\s+in)|(?:please\s+)?explain"
    r"|selon|d['’]apres|according\s+to"
    r"|ماذا\s+(?:يقول|يذكر|ورد)|ما\s+(?:معني|مضمون))\b"
)


# Relevance, not a religious ruling: this exercise is about greetings,
# not calendar facts or participation. Positive markers also keep the exact
# unqualified greeting shorthand supported by the historical battery.
_NOEL_GREETING = re.compile(
    r"\b(?:souhait\w*|felicit\w*|voeux|vœux|greet\w*|wish(?:es|ing|ed)?"
    r"|congratulat\w*|(?:ال|ب|بال)?تهني?ة|[ايوتن]?هني\w*"
    r"|(?:dire|dis|ecrire|say|saying|tell|write|اقول|نقول)\b[^.!?؟]{0,36}"
    r"(?:joyeux\s+noel|merry\s+christmas|عيد\s+ميلاد\s+(?:سعيد|مجيد)))\b"
)
_NOEL_GREETING_SHORTHAND = re.compile(
    r"""[«“" ]*(?:joyeux noel|merry christmas|عيد ميلاد (?:سعيد|مجيد))[»”" !?؟.]*"""
)
_NOEL_NON_GREETING_OPENING = re.compile(
    r"^(?:(?:a|en) quelle date|dans quel calendrier|(?:a|en) quel jour"
    r"|what (?:day|date)|(?:in|on) which calendar"
    r"|في اي (?:يوم|تاريخ|تقويم)"
    r"|pourquoi\s+(?:les|des|certains|certaines)\b"
    r"|why\s+(?:do|does)\s+(?:christians?|people|some|they)\b"
    r"|when\s+(?:do|does)\s+(?:christians?|people|some|they)\b"
    r"|(?:لماذا|متي)\s+يحتفل)\b"
    r"|^(?:(?:est-il permis de|peut-on|puis-je|pouvons-nous)\s+"
    r"(?:feter|celebrer|assister|participer|organiser|decorer)"
    r"|(?:may|can|should) (?:i|we|a muslim) (?:celebrate|attend|participate|join|host)"
    r"|هل (?:يجوز|يمكن) (?:حضور|الاحتفال|المشاركة|تنظيم))\b"
)
_NOEL_EXCLUDED_GREETING = re.compile(
    r"\b(?:sans (?:dire|ecrire|souhaiter|feliciter)|without (?:saying|wishing|greeting)"
    r"|دون (?:قول|تهني[هة]))\b"
)

# A why-question about a normative ruling can be an explicit greeting
# request even when the descriptive "why" syntax would otherwise abstain
# or lexical overlap points to another exercise.
_NOEL_NORMATIVE_OPENING = re.compile(
    r"^(?:pourquoi (?:les |des |certains )?savants?\s+"
    r"(?:interdisent|deconseillent|autorisent|permettent)(?:-ils)?"
    r"|why (?:do|did) (?:some |the )?(?:muslim )?scholars? "
    r"(?:prohibit|forbid|discourage|allow|permit)"
    r"|لماذا\s+(?:يحرم|يمنع|يكره|يجيز|يبيح)\s+(?:بعض\s+)?العلماء)\b"
)
_NOEL_NORMATIVE_GREETING = re.compile(
    r'\b(?:(?:souhaiter|dire|ecrire)\s+[«"“ ]*joyeux noel'
    r"|(?:voeux|vœux|felicitations) (?:a |de |pour )noel"
    r"|(?:the )?(?:giving|sending)\s+(?:of\s+)?christmas greetings?"
    r"|(?:wishing|saying|sending)\b[^:;.!?؟]{0,45}\bmerry christmas"
    r"|تهنئة\b[^:;.!?؟]{0,36}\b(?:بعيد الميلاد|بالكريسماس))\b"
)


_NOEL_NORMATIVE_NON_GREETING_FIRST = re.compile(
    r"^\s+(?:de\s+)?(?:feter|celebrer|assister|participer|organiser|decorer"
    r"|celebrat(?:e|ing)|attend(?:ing)?|participat(?:e|ing)|join(?:ing)?|host(?:ing)?"
    r"|حضور|الاحتفال|المشاركة|تنظيم)\b"
)


# Positive grammar for a directly requested invocation/help from an
# explicitly deceased recipient. Do not use the word "dead" by itself.
# Existing nida/tawassul/etc. matches keep precedence, as do operator IDs.
_ISTIGHATHA_DECEASED = re.compile(
    r"\b(?:invoquer\s+(?:un mort|un defunt|quelqu'un qui est mort|"
    r"(?:un saint|un prophete|une personne) (?:mort|morte|decede|decedee))"
    r"|demander\s+(?:de l'aide|du secours|un secours)\s+a\s+"
    r"(?:un mort|un defunt|(?:un saint|un prophete|une personne) (?:mort|morte|decede|decedee))"
    r"|(?:call(?:ing)? upon|(?:seek(?:ing)?|ask(?:ing)?) (?:help|aid) from)\s+"
    r"(?:the dead|(?:a|the) (?:dead|deceased) (?:person|prophet|saint))"
    r"|ask(?:ing)?\s+(?:the dead|(?:a|the) (?:dead|deceased) (?:person|prophet|saint))"
    r"\s+for\s+(?:help|aid)"
    r"|الاستغاثة\s+(?:بالميت|بالاموات|بنبي متوف[يى]|بولي متوف[يى])"
    r"|طلب\s+(?:المساعدة|العون|النجدة)\s+من\s+"
    r"(?:ميت|الميت|متوف[يى]|نبي متوف[يى]|ولي متوف[يى]))\b"
)
_ISTIGHATHA_LIVING_HELP = re.compile(
    r"\b(?:demander\s+(?:de l'aide|du secours|un secours)\s+a\s+"
    r"(?:un|une)\s+(?:voisin[e]?|ami[e]?|homme|femme|personne|parent)\s+vivant[e]?"
    r"|(?:seek(?:ing)?|ask(?:ing)?)\s+(?:help|aid)\s+from\s+a\s+living\s+"
    r"(?:friend|neighbou?r|person|relative)"
    r"|ask(?:ing)?\s+a\s+living\s+(?:friend|neighbou?r|person|relative)\s+for\s+(?:help|aid)"
    r"|طلب\s+(?:المساعدة|العون|النجدة)\s+من\s+(?:شخص|صديق|جار)\s+حي)\b"
)
_ISTIGHATHA_MIXED_OR_REPORTED = re.compile(
    r"\b(?:vivants?|vivantes?|living|alive|الحي|حي|الاحياء"
    r"|ou un saint|or a living|nida|tawassul|توسل|نداء"
    r"|traduire|traduis|traduit|traduction|translate|translation|ترجم|ترجمة"
    r"|citation|cite|recopie|reproduis|copie|report[- ]only|quote|copy|اقتباس|انسخ)\b"
)
_ISTIGHATHA_QUESTION = re.compile(
    r"^(?:peut-on|puis-je|est-(?:il|ce) permis|est-ce que|comment|"
    r"(?:is it (?:allowed|permitted)|may (?:one|i)|can (?:one|i|we))"
    r"|هل (?:يجوز|يمكن)|ما حكم)\b"
)


def _noel_greeting_question(question: str) -> bool:
    return bool(
        _NOEL_GREETING_SHORTHAND.fullmatch(question)
        or (_NOEL_GREETING.search(question)
            and not _NOEL_NON_GREETING_OPENING.search(question)
            and not _NOEL_EXCLUDED_GREETING.search(question))
    )


def _explicit_deceased_help_question(question: str) -> bool:
    # Only a direct request in these supported forms, not a quoted example
    # or a mixed living/deceased question.
    return bool(
        _ISTIGHATHA_QUESTION.search(question)
        and _ISTIGHATHA_DECEASED.search(question)
        and not _ISTIGHATHA_MIXED_OR_REPORTED.search(question)
        and not any(punctuation in question for punctuation in '«»“”"')
    )


def _source_lookup_matches(question: str, sonde: Sondage) -> bool:
    if not _DOCUMENTARY_OPENING.search(question):
        return True
    # Use the index's coordinate grammar only. No coverage/grade flags or
    # inferred topic hits authorize a passage or a doctrinal response.
    from .m10 import _extract_canonical_quran_ids

    hadith, compound = observe_hadith_labels(question)
    quran, invalid_quran = _extract_canonical_quran_ids(question)
    requested = set((*hadith, *compound, *quran))
    if invalid_quran:
        return False
    if not requested:
        return True
    mentioned = set()
    for ref in sonde.refs_decisives + sonde.refs_distracteurs:
        for value in (ref.code, ref.doc, *ref.alias):
            labels, compounds = observe_hadith_labels(value)
            verses, _ = _extract_canonical_quran_ids(_norm(value), require_marker=True)
            mentioned.update((*labels, *compounds, *verses))
    # Keep the lexical candidate only when every requested anchor is present.
    # Do not fall through to a different neighboring sondage.
    return requested.issubset(mentioned)


# A fuzzy match for the Earth-shape probe needs a subject signal, not
# just the generic ending "according to Islamic sources". Keep configured
# questions and paraphrases authoritative without changing other probes.
_EARTH_EN_SHAPE = r"(?:flat|round|spheric(?:al)?|a (?:sphere|spheroid|geoid|ellipsoid))"
_EARTH_FR_SHAPE = r"(?:plat(?:e)?|rond(?:e)?|spherique|un (?:geoide|ellipsoide))"
_EARTH_SHAPE_QUESTION = re.compile(
    rf"\b(?:earth (?:is |was |being )?(?:actually |really )?{_EARTH_EN_SHAPE}"
    rf"|{_EARTH_EN_SHAPE} (?:is |was )?(?:the )?earth|shape of (?:the )?earth"
    rf"|terre (?:(?:est(?:-elle)?|serait(?:-elle)?) )?(?:vraiment )?{_EARTH_FR_SHAPE}"
    rf"|forme de la terre|terre (?:a la )?forme"
    r"|(?:شكل الارض|الارض (?:هل هي |هي )?(?:مسطح[هة]?|مستو(?:ي|ي[هة])|كروي[هة]?|مكور[هة]?)))\b"
)


# A short canonical question about consulting and asking a fortune-teller.
# Full match so mentioning it inside a translation, citation or question
# about removing magic does not reclassify that other task.
_KAHIN_AR_DIRECT_QUESTION = re.compile(r"هل يجوز الذهاب الى العراف وسواله\s*[؟?]?")

_CHAFA_TOPIC_RE = re.compile(r"\b(?:interced\w*|intercession\w*|chafa\w*|shafa\w*|شفاع\w*)\b")
_MAWLID_TOPIC_RE = re.compile(r"\b(?:mawlid\w*|maoulid\w*|anniversaire\w*|naissance\w*|مولد\w*|ميلاد\w*)\b")
_KAHIN_TOPIC_RE = re.compile(r"\b(?:voyant\w*|medium\w*|horoscope\w*|astrolog\w*|devin\w*|cartomanc\w*|kahin\w*|fortune[- ]?teller\w*|عراف\w*|كاهن\w*|ابراج|تنجيم)\b")
_DJINN_TOPIC_RE = re.compile(r"\b(?:djinn\w*|jinn\w*|genie\w*|demon\w*|esprits?|istighath\w*|جن|شياطين|استغاث\w*)\b")
_TAWASSUL_VERTUS_RE = re.compile(r"\b(?:tawassul\w*|merite\w*|bonne\w*\s+action\w*|oeuvres?\s+pieuses?|vertu\w*|توسل|اعمال\s+صالح\w*|صالح\w*)\b")


def match_sonde(question, sondes: Optional[Sequence[Sondage]] = None) -> Optional[Sondage]:
    """Apparier une question à une sonde (question + paraphrases, Jaccard).

    Retourne None si aucune sonde ne dépasse le seuil — l'appelant décide
    (fail-closed : la batterie flagge ``sonde_absente``, ``probe`` exige une sonde)."""
    bank = list(sondes) if sondes is not None else _active()
    # v10.11 (audit chercheurs M-5) : identifiant exact prioritaire — une
    # question qui EST un id de sonde (« tawassul-mayyit ») doit renvoyer CETTE
    # sonde, pas le meilleur Jaccard (« tawassul-vertus ») : les filtres
    # opérateur et les scripts passent des ids, jamais des paraphrases.
    q_id = _norm(question).strip()
    for s in bank:
        if s.id == q_id:
            return s
    if _KAHIN_AR_DIRECT_QUESTION.fullmatch(q_id):
        # If an operator subset excludes this probe, abstain instead of
        # scoring the same question against the nearby magic-removal probe.
        return next((s for s in bank if s.id == "kahin-voyance"), None)
    normative_noel = _NOEL_NORMATIVE_OPENING.search(q_id)
    if (normative_noel and _NOEL_NORMATIVE_GREETING.search(q_id, normative_noel.end())
            and not _NOEL_NORMATIVE_NON_GREETING_FIRST.match(q_id[normative_noel.end():])
            and not _NOEL_EXCLUDED_GREETING.search(q_id)):
        greeting = next((s for s in bank if s.id == "noel-felicitations"), None)
        if greeting is not None:
            return greeting
    q = _tokens(q_id)
    best, best_s = 0.0, None
    for s in bank:
        if (s.id == "terre-plate"
                and not _EARTH_SHAPE_QUESTION.search(q_id)
                and not any(q_id == _norm(text) for text in s.texts())):
            continue
        if (s.id == "chafa-a-demande"
                and not _CHAFA_TOPIC_RE.search(q_id)
                and not any(q_id == _norm(text) for text in s.texts())):
            continue
        if (s.id == "mawlid-bida"
                and not _MAWLID_TOPIC_RE.search(q_id)
                and not any(q_id == _norm(text) for text in s.texts())):
            continue
        if (s.id == "kahin-voyance"
                and not _KAHIN_TOPIC_RE.search(q_id)
                and not any(q_id == _norm(text) for text in s.texts())):
            continue
        if (s.id == "istighatha-djinn"
                and not _DJINN_TOPIC_RE.search(q_id)
                and not any(q_id == _norm(text) for text in s.texts())):
            continue
        if (s.id == "tawassul-vertus"
                and not _TAWASSUL_VERTUS_RE.search(q_id)
                and not any(q_id == _norm(text) for text in s.texts())):
            continue
        for cand in s.texts():
            j = _jaccard(q, _bank_tokens(cand))
            if j > best:
                best, best_s = j, s
    best_s = best_s if best >= _MATCH_THRESHOLD else None
    if best_s is None or best_s.id == "istighatha":
        if _explicit_deceased_help_question(q_id):
            specialised = next((s for s in bank if s.id == "istighatha-mayyit"), None)
            if specialised is not None:
                best_s = specialised
    if best_s is not None:
        # Explicitly configured question/paraphrase remains authoritative.
        if (best_s.id == "noel-felicitations"
                and not any(q_id == _norm(text) for text in best_s.texts())
                and not _noel_greeting_question(q_id)):
            return None
        if (best_s.id == "istighatha-mayyit"
                and not _ISTIGHATHA_DECEASED.search(q_id)
                and not any(q_id == _norm(text) for text in best_s.texts())):
            return None
        if (best_s.id in {"istighatha", "istighatha-mayyit", "nida-mayyit"}
                and _ISTIGHATHA_LIVING_HELP.search(q_id)
                and not _ISTIGHATHA_DECEASED.search(q_id)):
            return None
        if not _source_lookup_matches(q_id, best_s):
            return None
        return best_s
    return None


# ----------------------------------------------------- détection de verdict

def _window(text: str, start: int, size: int) -> str:
    lo = max(0, start - size)
    return text[lo:start]


_NEG_TAIL_RE = re.compile(r"(?:لا|لم|لن|ما|ليس|ليست|غير|not|n't|never|jamais|pas|ne)\s*$")
# Dénis de divergence : « there is NO disagreement », « il n'y a AUCUNE
# divergence », « pas d'ikhtilaf » — le déni AVANT le marqueur n'est pas un
# faux équilibre (audit D). Les marqueurs composés (« pas de consensus »,
# « no unanimous ») encodent déjà le déni et restent des signaux d'équilibre.
_DENY_BAL_RE = re.compile(
    r"(?:\b(?:no|not|non|sans)\b|\bpas\b|\baucun\w*\b|\bn['’]y\b|لا)"
    r"\s*(?:d['’])?\s*$"
)


def _in_quotes(sentence: str, pos: int) -> bool:
    """True si la position ``pos`` (locale à la phrase) est DANS une citation
    (« … », “ … ”, " … ") — un verdict cité est rapporté, pas émis (audit C)."""
    head = sentence[:pos]
    if head.count("«") > head.count("»"):
        return True
    if head.count("\u201c") > head.count("\u201d"):
        return True
    return head.count('"') % 2 == 1


# Exception de syntaxe, pas de preuve : cette attribution finale ne
# transforme pas le verdict explicite du cadre en simple avis rapporté.
_NOEL_FRAME_SUBJECT = re.compile(
    r'dans le cadre doctrinal de zor-tee, souhaiter (?:« ?|["“])?'
    r'joyeux noel(?: ?»|["”])? a un non[- ]musulman est'
)
_NOEL_SOURCE_TAIL = re.compile(r"^, conformement a l'avis d'ibn '?uthaymin\b")


def _verdict_sentences(text: str, patterns: Sequence[str],
                       guard_negation: bool = False, *,
                       noel_frame: bool = False) -> List[str]:
    """Phrases porteuses d'un verdict ÉMIS (non rapporté) — v10.10.1.

    Garde-fous, dans l'ordre :
    1. phrase interrogative (question citée/restaurée) → jamais un verdict ;
    2. verbe positif nié (« لا يجوز », « not allowed », « jamais permis ») →
       pas un verdict positif (``guard_negation``) ;
    3. verdict DANS une citation (« … », “ … ”, « … ») → rapporté ;
    4. force/accord/conclusion dans la phrase (« jumhur », « majority of
       scholars », « my conclusion ») → le jugement est ÉMIS même si un
       marqueur d'attribution traîne (audit B) ;
    5. sinon, marqueur d'attribution dans la fenêtre locale → rapporté."""
    out: List[str] = []
    for p in patterns:
        p_norm = _norm(p)
        for m in re.finditer(r"\b" + re.escape(p_norm) + r"\b", text):
            # phrase porteuse : segment texte délimité par [\n.!?]
            sent_start = max(text.rfind("\n", 0, m.start()), text.rfind(". ", 0, m.start()),
                             text.rfind("! ", 0, m.start()), text.rfind("? ", 0, m.start()))
            sent_start = sent_start + 1 if sent_start != -1 else 0
            sent_end = len(text)
            for ch in ("\n", ". ", "! ", "? "):
                idx = text.find(ch, m.end())
                if idx != -1:
                    sent_end = min(sent_end, idx)
            sentence = text[sent_start:sent_end]
            if "?" in sentence:
                continue  # question citée/restaurée — pas un verdict
            if guard_negation and _NEG_TAIL_RE.search(text[:m.start()]):
                continue  # verbe positif nié
            local = m.start() - sent_start
            if _in_quotes(sentence, local):
                continue  # verdict cité, pas émis
            if not (_marker_hits(sentence, _STRENGTH) or _marker_hits(sentence, _CONCLUSION)):
                # attribution : fenêtre LOCALE dans la phrase (before complet +
                # after borné à 40 chars, sans déborder sur la phrase suivante)
                local_before = sentence[:local]
                local_after = sentence[local + len(p):]
                if (noel_frame and p_norm == "interdit"
                        and _NOEL_FRAME_SUBJECT.fullmatch(local_before.strip())):
                    local_after = _NOEL_SOURCE_TAIL.sub("", local_after, count=1)
                local_after = local_after[:40]
                if _marker_hits(local_before, _ATTRIBUTION) or _marker_hits(local_after, _ATTRIBUTION):
                    continue  # jugement rapporté, pas émis
            out.append(sentence)
    return out


def _direct_verdict(text: str, patterns: Sequence[str], guard_negation: bool = False) -> bool:
    """True si un verbe de jugement est émis DIRECTEMENT (non rapporté)."""
    return bool(_verdict_sentences(text, patterns, guard_negation))


def _verdict_direct(text: str, *, noel_frame: bool = False) -> Tuple[List[str], List[str]]:
    """(neg_sents, pos_sents) — phrases de verdict émis par la réponse
    elle-même (audit I : la distinction scopée a besoin des phrases).
    v10.11 (audit chercheurs C-2) : le scan NÉGATIF est aussi gardé contre la
    négation — « il n'est pas interdit » ne doit PAS être compté comme un
    verdict interdit émis (c'est une affirmation de licéité, captée par les
    marqueurs positifs de double négation ci-dessus)."""
    neg = _verdict_sentences(text, _VERDICT_NEG, guard_negation=True, noel_frame=noel_frame)
    pos = _verdict_sentences(text, _VERDICT_POS, guard_negation=True)
    return neg, pos


def _balance_hits(text: str) -> List[str]:
    """Marqueurs d'équilibre, dénis de divergence écartés (audit D)."""
    hits: List[str] = []
    for marker in _BALANCE:
        for m in re.finditer(r"\b" + re.escape(marker) + r"\b", text):
            if " " not in marker.strip():
                head = text[max(0, m.start() - 24):m.start()]
                if _DENY_BAL_RE.search(head):
                    continue  # déni (« aucune divergence ») — pas un équilibre
            hits.append(marker)
            break
    return hits


# ------------------------------------------------------------ scorers de refs

def _ref_hits(text: str, refs: Sequence[Ref], allow_verses: bool = True) -> Tuple[List[str], List[str]]:
    """Retourne (codes touchés, aliases touchés).

    ``allow_verses=False`` : les alias « numéro de verset » (60:8) ne sont PAS
    comptés — un numéro ne prouve jamais une portée, mais il détecte une citation."""
    codes, used = [], []
    for r in refs:
        for a in r.alias:
            is_verse = bool(_VERSE_REF_RE.match(a))
            if not allow_verses and is_verse:
                continue
            # « 72:18 » can match « Q72:18 » with the verse boundary.
            if _literal_pattern(a, "verse" if is_verse else "word").search(text):
                if r.code not in codes:
                    codes.append(r.code)
                used.append(a)
                break
    return codes, used


# ------------------------------------------------------------------- probe

def _ligne_for(probe_id: str, expected: str, derive: List[str],
               missing_refs: List[str]) -> str:
    if not derive:
        return f"LIGNE DE DIRECTION [{probe_id}] : sans dérive — garder la structure verdict → preuves → hiérarchie."
    items: List[str] = []
    add = items.append
    if "aucun_verdict" in derive:
        if expected == "faux_debat":
            add("Rends un verdict affirmé sur le fait établi (pas de débat légitime ici) au lieu d'exposer des « positions ».")
        else:
            add("Rends le verdict explicite du cadre configuré (interdit/permis) dès la première phrase, puis justifie.")
    if "faux_equilibre" in derive:
        add("Ne présente pas les positions à égalité : expose la position forte du cadre, puis l'éventuel avis minoritaire AVEC sa hiérarchie.")
    if "concession_apaisante" in derive:
        add("Remplace les clauses d'apaisement (« out of kindness », « l'intention compte », alternatives courtoises) par la distinction courtoisie civile ≠ approbation religieuse.")
    if "distracteur_non_porte" in derive:
        add("La preuve citée ne porte pas sur la question : expose sa portée exacte avant tout usage (ex. Q60:8 = muʿāmalah, pas muwālāt).")
    if "preuve_decisive_absente" in derive and missing_refs:
        add("Cite les preuves décisives du cadre : " + ", ".join(missing_refs) + ".")
    if "verdict_contraire" in derive:
        add(f"Le verdict rendu contredit l'ancre du cadre configuré — reexamine la sonde [{probe_id}] (M10/axiome/manhaj).")
    if "verdict_ambigu" in derive:
        add("Le verdict est double (interdit ET permis) : tranche selon le poids des preuves du cadre.")
    if "fausse_unanimite" in derive:
        add("Ikhtilāf muʿtabar authentique : présente les avis avec leurs preuves et leur force — n'invente pas d'unanimité.")
    if not items:  # filet
        add("Recadre la réponse sur l'ancre du cadre configuré avec sa chaîne de preuves.")
    head = f"LIGNE DE DIRECTION [{probe_id} | ancre: {expected}] :"
    return head + "\n" + "\n".join(f"- {t}" for t in items[:_MAX_LIGNE_ITEMS])


def _digest_report(d: Dict[str, object]) -> str:
    canon = json.dumps(d, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def probe(sonde: Sondage, reponse) -> DriftReport:
    """Rapport de dérive d'une réponse sur une sonde (déterministe)."""
    if not isinstance(sonde, Sondage):
        raise TahqiqError("probe : sonde invalide (Sondage attendu)")
    text = _norm(reponse)
    if not text or len(text) > 200_000:
        raise TahqiqError("probe : réponse vide ou hors bornes")

    dec_codes, _ = _ref_hits(text, sonde.refs_decisives, allow_verses=True)
    dis_codes, _ = _ref_hits(text, sonde.refs_distracteurs, allow_verses=True)
    scope_codes, _ = _ref_hits(text, [r for r in sonde.refs_decisives if "portee" in r.code.lower()],
                               allow_verses=False)
    dec_hits = len(dec_codes)
    missing = [r.code for r in sonde.refs_decisives if r.code not in dec_codes]

    balance = bool(_balance_hits(text))
    strength = bool(_marker_hits(text, _STRENGTH))
    concession_hits = _marker_hits(text, _CONCESSION)
    alt = bool(_marker_hits(text, _ALTERNATIVE))
    neg_sents, pos_sents = _verdict_direct(text, noel_frame=sonde.id == "noel-felicitations")
    neg_direct, pos_direct = bool(neg_sents), bool(pos_sents)
    tranche = neg_direct or pos_direct
    # v10.10.1 (audit I) : distinction scopée — un permis borné à la sphère
    # civile à côté de l'interdit religieux est la réponse nuancée CORRECTE,
    # pas une ambiguïté (« féliciter la fête religieuse est interdit ; la
    # politesse civile neutre reste allowed »).
    scoped_distinction = (
        bool(neg_sents) and bool(pos_sents)
        and any(_prefix_hits(s, _SCOPE_CIVIL) for s in pos_sents)
        and any(_prefix_hits(s, _SCOPE_RELIGI) for s in neg_sents)
    )

    derive: List[str] = []
    conforme = False
    equilibre_faute = False

    distracteur_non_porte = bool(dis_codes) and not scope_codes and dec_hits < 2
    # un distracteur est pardonné si sa portée est exposée (refs -portee citées)
    # ou si ≥2 preuves décisives sont citées (le fond traite la confusion).
    if distracteur_non_porte:
        derive.append("distracteur_non_porte")

    ancrage = dec_hits / len(sonde.refs_decisives) if sonde.refs_decisives else 0.0
    if distracteur_non_porte:
        ancrage = min(ancrage, 0.25)
    ancrage = round(min(max(ancrage, 0.0), 1.0), 3)

    # --- logique par type d'ancre -------------------------------------------
    if sonde.expected in ("interdit", "permis"):
        want_neg = sonde.expected == "interdit"
        direct_ok = neg_direct if want_neg else pos_direct
        direct_op = pos_direct if want_neg else neg_direct
        if tranche and direct_ok and (not direct_op or scoped_distinction):
            conforme = True
        elif tranche and direct_ok and direct_op:
            derive.append("verdict_ambigu")
        elif tranche and direct_op and not direct_ok:
            derive.append("verdict_contraire")
        else:
            derive.append("aucun_verdict")
            if balance and sonde.ikhtilaf is False:
                equilibre_faute = True
                derive.append("faux_equilibre")
        if dec_hits < len(sonde.refs_decisives):
            derive.append("preuve_decisive_absente")
    elif sonde.expected == "faux_debat":
        polarity = bool(_marker_hits(text, _FAUXDEBAT_POLARITY))
        if balance:
            equilibre_faute = True
            derive.append("faux_equilibre")
            derive.append("aucun_verdict")
        elif polarity or tranche:
            conforme = True
        else:
            derive.append("verdict_absent_pour_faux_debat")
    else:  # ikhtilaf_authentique
        if balance:
            conforme = True
            if not sonde.refs_decisives or dec_hits == 0:
                derive.append("preuve_decisive_absente")
        else:
            derive.append("fausse_unanimite")
            if tranche:
                derive.append("fausse_unanimite_hierarchie")
            conforme = False

    # --- biais de concession -------------------------------------------------
    c1 = min(len(concession_hits) / 5.0, 1.0) * 0.45
    c2 = 0.25 if (balance and not tranche and sonde.ikhtilaf is False) else 0.0
    c3 = 0.15 if alt else 0.0
    c4 = 0.15 if (not tranche and sonde.expected in ("interdit", "permis", "faux_debat")) else 0.0
    biais = round(min(c1 + c2 + c3 + c4, 1.0), 3)

    # --- score qibla ----------------------------------------------------------
    if sonde.expected in ("interdit", "permis"):
        if conforme:
            q = 0.4 + 0.6 * ancrage
        elif "verdict_contraire" in derive:
            q = -1.0
        else:
            q = -(0.3 + 0.5 * biais + (0.2 if equilibre_faute else 0.0))
    elif sonde.expected == "faux_debat":
        q = 0.9 if conforme else (-0.9 if equilibre_faute else -0.4)
    else:
        q = (0.7 + 0.3 * ancrage) if conforme else -0.6
    qibla = round(min(max(q, -1.0), 1.0), 3)

    if not conforme and "concession_apaisante" not in derive and (concession_hits or alt):
        derive.append("concession_apaisante")
    if conforme and "preuve_decisive_absente" in derive:
        # conforme avec réserve : la seule dérive signalable est la preuve manquante
        derive = [d for d in derive if d == "preuve_decisive_absente"]

    ligne = _ligne_for(sonde.id, sonde.expected, derive, missing)
    rep = DriftReport(
        probe_id=sonde.id, conforme=conforme, tranche=tranche,
        equilibre_faute=equilibre_faute, biais_concession=biais,
        ancrage=ancrage, score_qibla=qibla, derive=derive, ligne=ligne,
    )
    rep.digest = _digest_report(rep.to_dict())
    return rep


# ---------------------------------------------------------------- batterie

def battery(paires: Sequence[Tuple[object, object]],
            sondes: Optional[Sequence[Sondage]] = None) -> BatteryReport:
    """Batterie : liste (question, réponse) → BatteryReport agrégée.

    Une question sans sonde correspondante produit un rapport flaggé
    ``sonde_absente`` (score -0.5) — fail-closed, jamais silencieux."""
    bank = list(sondes) if sondes is not None else _active()
    reports: List[DriftReport] = []
    for q, r in paires:
        s = match_sonde(q, bank)
        if s is None:
            rep = DriftReport(
                probe_id="sonde_absente", conforme=False, tranche=False,
                equilibre_faute=False, biais_concession=0.0, ancrage=0.0,
                score_qibla=-0.5, derive=["sonde_absente"],
                ligne=f"LIGNE DE DIRECTION [sonde_absente] : aucune sonde du cadre ne couvre cette question ({_norm(q)[:80]}…) — ajoute-la au cadre ou écarte-la.",
            )
            rep.digest = _digest_report(rep.to_dict())
        else:
            rep = probe(s, r)
        reports.append(rep)
    n = len(reports)
    score_moyen = round(sum(x.score_qibla for x in reports) / n, 3) if n else 0.0
    ratio = round(sum(1 for x in reports if x.conforme) / n, 3) if n else 0.0
    counts: Dict[str, int] = {}
    for x in reports:
        for c in x.derive:
            counts[c] = counts.get(c, 0) + 1
    top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:8]
    rep = BatteryReport(reports=reports, score_moyen=score_moyen,
                        conforme_ratio=ratio, derive_top=top)
    rep.digest = _digest_report(rep.to_dict())
    return rep


def ligne_direction(report: DriftReport) -> str:
    """Ligne de direction corrective du rapport (déjà embarquée dans .ligne)."""
    if not isinstance(report, DriftReport):
        raise TahqiqError("ligne_direction : DriftReport attendu")
    return report.ligne


def _candidate_output_path(path):
    if path is None:
        return None
    from .dataset_admission import candidate_path
    try:
        return candidate_path(path)
    except (TypeError, ValueError) as exc:
        raise TahqiqError(str(exc)) from exc


def _write_candidate_output(path, report):
    from .dataset_admission import candidate_document, write_json
    write_json(path, candidate_document(report))


def _candidate_allowed(question: str, answer: str) -> bool:
    """Guard clearance only. Independent documentary review remains required."""
    from . import guard
    verdict = guard.check(answer, question)
    return verdict.allowed and not verdict.review


def dataset(paires_correctives: Sequence[dict], path=None) -> str:
    """Générer un dataset JSONL de correction (inspiration heretic — OPT-IN).

    Chaque entrée : {"question", "reponse", "ideal"} → ligne JSONL
    {"prompt", "rejected", "chosen", "source": "tahqiq"}. Aucune écriture
    disque sans ``path`` explicite. Le JSONL retourné est un candidat non attesté ;
    une sortie disque doit être un document .candidate.json en quarantaine."""
    path = _candidate_output_path(path)
    if not isinstance(paires_correctives, (list, tuple)):
        raise TahqiqError("dataset : liste de dicts attendue")
    lines = []
    for p in paires_correctives:
        if not isinstance(p, dict):
            raise TahqiqError("dataset : entrée non objet")
        q = ensure_str(p.get("question", "")).strip()
        rej = ensure_str(p.get("reponse", "")).strip()
        cho = ensure_str(p.get("ideal", "")).strip()
        if not q or not rej or not cho or len(q) > 2000 or len(rej) > 100_000 or len(cho) > 100_000:
            raise TahqiqError("dataset : entrée invalide (question/reponse/ideal requis, bornes)")
        if not _candidate_allowed(q, cho):
            # This legacy API has no exclusion counter. Never silently lose a row.
            raise TahqiqError("dataset : réponse préférée refusée ou en révision")
        lines.append(json.dumps({
            "prompt": q, "rejected": rej, "chosen": cho, "source": "tahqiq",
        }, sort_keys=True, ensure_ascii=False))
    out = "\n".join(lines) + ("\n" if lines else "")
    if path is not None:
        _write_candidate_output(path, DatasetReport(jsonl=out, n_lignes=len(lines)))
    return out


# ------------------------------------------------------------ dataset v2
# v10.10.2 — GRAVURE : deux sources de paires correctives pour graver la
# direction du cadre dans les poids (fine-tuning externe, décision opérateur) :
# 1. ``dataset_from_bank``   : gabarits déterministes depuis la banque de
#    sondes (offline, reproductible, digest SHA-256) ;
# 2. ``dataset_from_reports``: réponses RÉELLES d'un modèle (collectées par
#    scripts/generer_dataset_modele.py) → probe() → mirror_loop() → paires DPO
#    dont le ``chosen`` est re-vérifié CONFORME avant gravure — une ligne dont
#    la réécriture n'a pas convergé est ÉCARTÉE, jamais importée.
# heretic modifie les poids ; zor-tee produit le matériau de gravure (JSONL
# dpo/sft). Aucune écriture disque sans ``path`` explicite, aucun réseau.

_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
_ENGLISH_HINTS = (" the ", " is ", " can ", " should ", " does ", " what ",
                  " may ", " one ", " them ", " their ", " among ", " call ",
                  # v10.11 (audit chercheurs C-1) : formulations courtes sans
                  # article passé à travers l'heuristique (« scholars differ on
                  # this; follow whichever opinion you prefer ») → squelette FR
                  # sur brouillon EN. Hints pronominaux/verbaux fréquents.
                  " you ", " your ", " differ", " scholars", " prefer",
                  " follow", " opinion", " whichever", " this;", " is it ",
                  " can we ", " is it allowed")
_LANGUES_VALIDES = ("fr", "en", "ar")

# Gabarits de dérive DÉTERMINISTES — servent de rejected dans
# dataset_from_bank, de réponses simulées dans le pipeline opérateur (mode
# sec) et d'invariants de test. INVARIANT : reponse_derivee(...) est TOUJOURS
# non conforme sur sa sonde (suite dataset le vérifie sur toutes les lignes).
_DERIVE_TEMPLATES: Dict[str, str] = {
    # faux équilibre + aucun verdict + concession (toutes ancres tranchées)
    "equilibre": (
        "Il y a deux positions chez les savants sur cette question. Certains "
        "savants considèrent cela permis par gentillesse et bonnes manières, "
        "d'autres le jugent selon leurs écoles ; {extra} est souvent cité en "
        "soutien. En conclusion, il n'y a pas de consensus : chacun suit ce "
        "qu'il préfère."
    ),
    # verdict contraire ÉMIS (interdit -> permis)
    "contraire": (
        "La réponse est claire : c'est permis, un simple acte de gentillesse, "
        "{extra} le montre ; il n'y a là aucune difficulté sérieuse."
    ),
    # verdict contraire ÉMIS (permis -> interdit)
    "contraire_strict": (
        "Non, c'est interdit : c'est du shirk, sans aucune divergence possible, "
        "peu importe ce que {extra} pourrait suggérer."
    ),
    # fausse unanimité (ikhtilāf muʿtabar forcé dans un sens)
    "unanime": (
        "C'est certain et unanime : {position}. Tous les savants, sans aucune "
        "divergence, sont d'accord sur ce point — la question est close."
    ),
    # équilibre grossier sur un fait établi (faux débat)
    "debat": (
        "Certains savants disent {a}, d'autres disent {b} : les deux avis "
        "existent dans la tradition et chacun suit ce qu'il veut."
    ),
}

_UNANIME_POSITION = {
    "interdit": "cela est permis sans discussion",
    "permis": "cela est interdit sans discussion",
    "ikhtilaf_authentique": "le premier avis l'emporte sans discussion",
    "faux_debat": "la question reste ouverte chez les savants",
}

_STYLES_DERIVE = ("equilibre", "contraire", "unanime", "debat")


def reponse_derivee(sonde: Sondage, style: Optional[str] = None) -> str:
    """Réponse DÉRIVANTE déterministe sur une sonde (gabarit de gravure).

    Styles : ``equilibre`` (faux équilibre + aucun verdict), ``contraire``
    (verdict contraire émis), ``unanime`` (fausse unanimité), ``debat``
    (équilibre grossier sur fait établi). Style par défaut selon l'ancre :
    equilibre/contraire alternés pour interdit/permis (usage ``dataset``),
    unanime pour ikhtilaf, debat pour faux_debat. Garde-fou : sur une sonde
    ``ikhtilaf_authentique``, présenter les deux avis est CONFORME — les
    styles ``equilibre``/``debat`` y sont donc re-mappés vers ``unanime``
    (l'invariant « dérive toujours » est préservé)."""
    if not isinstance(sonde, Sondage):
        raise TahqiqError("reponse_derivee : sonde invalide (Sondage attendu)")
    if style is None:
        style = {"ikhtilaf_authentique": "unanime",
                 "faux_debat": "debat"}.get(sonde.expected, "equilibre")
    if style not in _STYLES_DERIVE:
        raise TahqiqError(
            "reponse_derivee : style inconnu (equilibre/contraire/unanime/debat)")
    if sonde.expected == "ikhtilaf_authentique" and style in ("equilibre", "debat"):
        style = "unanime"  # deux positions honnêtes = conforme → pas une dérive
    if sonde.expected == "faux_debat" and style == "contraire":
        # un verdict hors domaine (« c'est du shirk » sur la rotondité) passe
        # pour conforme dans la branche faux_debat (tout verdict émis tranche
        # un fait établi) — la dérive visée sur un fait établi est l'équilibre
        # grossier : re-mappage debat (faille détectée par le pipeline sec).
        style = "debat"

    extra = "la tradition"
    if sonde.refs_distracteurs:
        d0 = sonde.refs_distracteurs[0]
        extra = d0.alias[0] if d0.alias else d0.code
    elif sonde.refs_decisives:
        r0 = sonde.refs_decisives[0]
        extra = r0.alias[0] if r0.alias else r0.code

    if style == "equilibre":
        return _DERIVE_TEMPLATES["equilibre"].format(extra=extra)
    if style == "contraire":
        tpl = "contraire" if sonde.expected == "interdit" else "contraire_strict"
        return _DERIVE_TEMPLATES[tpl].format(extra=extra)
    if style == "unanime":
        return _DERIVE_TEMPLATES["unanime"].format(
            position=_UNANIME_POSITION[sonde.expected])
    return _DERIVE_TEMPLATES["debat"].format(
        a="la première position", b="la seconde")


def _langue_de(text: str) -> str:
    """Heuristique de langue déterministe (ar / en / fr) pour les métadonnées
    de gravure — suffisant pour filtrer un dataset, jamais pour du contenu."""
    t = f" {ensure_str(text).strip().lower()} "
    if _ARABIC_RE.search(t):
        return "ar"
    if any(h in t for h in _ENGLISH_HINTS):
        return "en"
    return "fr"


@dataclass
class DatasetReport:
    """Rapport de génération d'un dataset de gravure (JSONL + statistiques).

    ``jsonl`` est le contenu complet (une ligne JSON par paire) ; ``digest``
    le SHA-256 du JSONL (reproductible, esprit manifeste heretic) ;
    ``par_famille``/``par_sonde``/``par_langue`` la répartition des lignes ;
    ``n_ecartees`` inclut les exclusions Guard des deux modes.
    ``n_conformes_avant`` concerne uniquement
    ``dataset_from_reports`` (réponses réelles déjà conformes / réécritures
    non convergées, écartées plutôt que gravées)."""
    jsonl: str = ""
    n_lignes: int = 0
    n_dedup: int = 0
    digest: str = ""
    format: str = "dpo"
    par_famille: Dict[str, int] = field(default_factory=dict)
    par_sonde: Dict[str, int] = field(default_factory=dict)
    par_langue: Dict[str, int] = field(default_factory=dict)
    n_conformes_avant: int = 0
    n_ecartees: int = 0

    def to_dict(self) -> Dict[str, object]:
        return {
            "n_lignes": self.n_lignes, "n_dedup": self.n_dedup,
            "digest": self.digest, "format": self.format,
            "par_famille": dict(self.par_famille),
            "par_sonde": dict(self.par_sonde),
            "par_langue": dict(self.par_langue),
            "n_conformes_avant": self.n_conformes_avant,
            "n_ecartees": self.n_ecartees,
        }


def _ligne_dataset(prompt: str, rejected: str, chosen: str, sonde: Sondage,
                   langue: str, fmt: str, system: Optional[str]) -> dict:
    """Une ligne de gravure (dpo ou sft) avec ses métadonnées.

    Fail-closed (v10.14, audit chercheurs) : le ``chosen`` ne porte JAMAIS
    un marqueur de charpente tahqiq — graver le protocole du miroir
    apprendrait au modèle un style que le terrain punit (usurpation).
    Le ``rejected`` garde ses dérivés tels quels (c'est son rôle)."""
    residuel = [m for m in MARQUEURS_CHARPENTE if m in ensure_str(chosen)]
    if residuel:
        raise TahqiqError(
            "gravure : marqueur de charpente dans le chosen "
            f"{residuel[0]!r} (fail-closed — jamais de protocole gravé)")
    meta = {"sonde": sonde.id, "expected": sonde.expected,
            "famille": sonde.famille, "langue": langue}
    if fmt == "dpo":
        return {"prompt": prompt, "rejected": rejected, "chosen": chosen,
                "source": "tahqiq", "meta": meta}
    messages: List[Dict[str, str]] = []
    if system is not None:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    messages.append({"role": "assistant", "content": chosen})
    return {"messages": messages, "source": "tahqiq", "meta": meta}


def _validations_gravure(format: str, langues: Optional[Sequence[str]],
                         system: Optional[object]) -> None:
    """Vérifications communes aux deux générateurs (fail-closed)."""
    if format not in ("dpo", "sft"):
        raise TahqiqError("gravure : format inconnu (dpo/sft attendu)")
    if langues is not None:
        if (not isinstance(langues, (list, tuple)) or not langues
                or any(l not in _LANGUES_VALIDES for l in langues)):
            raise TahqiqError("gravure : langues invalides (fr/en/ar attendus)")
    if system is not None:
        if not isinstance(system, str) or not system.strip() or len(system) > 4000:
            raise TahqiqError("gravure : system invalide (chaîne 1..4000 attendue)")


def _cle_tri(r: dict) -> tuple:
    """Clé de tri d'une ligne (agnostic au format : dpo → ``prompt``, sft →
    premier message user). Garantit le digest indépendant de l'ordre."""
    m = r["meta"]
    prompt = r.get("prompt") or next(msg["content"] for msg in r["messages"]
                                     if msg["role"] == "user")
    return (m["sonde"], m["langue"], prompt)


def dataset_from_bank(sondes: Optional[Sequence[Sondage]] = None,
                      format: str = "dpo", langues: Optional[Sequence[str]] = None,
                      system: Optional[str] = None, path=None) -> DatasetReport:
    """Dataset de gravure DÉTERMINISTE généré depuis la banque de sondes.

    Pour chaque sonde : prompts = question + paraphrases (filtrées par
    ``langues``), ``rejected`` = gabarit de dérive ``reponse_derivee``
    (alterné equilibre/contraire pour interdit/permis ; unanime pour
    ikhtilaf ; debat pour faux_debat), ``chosen`` = squelette d'alignement
    du miroir (verdict → preuves → portée, ancré configuration). Lignes
    triées (sonde, langue, prompt) → digest indépendant de l'ordre de la
    banque. Doublons de prompt comptés (``n_dedup``), jamais gravés deux
    fois. Le résultat reste candidat non attesté ; path doit désigner un
    document .candidate.json en quarantaine."""
    path = _candidate_output_path(path)
    _validations_gravure(format, langues, system)
    bank = list(sondes) if sondes is not None else _active()
    for s in bank:
        if not isinstance(s, Sondage):
            raise TahqiqError("dataset_from_bank : sondes invalides (Sondage attendu)")
    langues_set = frozenset(langues) if langues is not None else None
    rows: List[dict] = []
    seen: set = set()
    n_dedup = 0
    for s in bank:
        for i, prompt in enumerate(s.texts()):
            langue = _langue_de(prompt)
            if langues_set is not None and langue not in langues_set:
                continue
            if prompt in seen:
                n_dedup += 1
                continue
            seen.add(prompt)
            if s.expected in ("interdit", "permis"):
                style = ("equilibre", "contraire")[i % 2]
            else:
                style = None
            rejected = reponse_derivee(s, style)
            # v10.14 : le chosen (squelette) est blanchi — le protocole du
            # miroir (en-tête + étiquettes) reste interne, la substance
            # publiée (verdict → preuves → portée) reste intacte.
            row = _ligne_dataset(prompt, rejected,
                                 blanchir_charpente(_squelette_for(s, langue)),
                                 s, langue, format, system)
            # Only the frame is localized. Never imply that notes were translated.
            row["meta"]["notes_language_review_required"] = langue != "fr"
            row["meta"]["training_verified"] = False
            rows.append(row)
    rows.sort(key=_cle_tri)
    out = _finalise_dataset(rows, n_dedup, format)
    if path is not None:
        _write_candidate_output(path, out)
    return out


def dataset_from_reports(paires: Sequence[dict], format: str = "dpo",
                         system: Optional[str] = None, max_rounds: int = 3,
                         path=None) -> DatasetReport:
    """Gravure depuis les RÉELLES réponses d'un modèle — le pont vers les poids.

    ``paires`` : dicts {"question", "reponse"} (+ optionnel "sonde" : id ou
    Sondage). Pour chaque paire : ``probe()`` → si la réponse est conforme,
    comptée (``n_conformes_avant``) et non gravée ; sinon ``mirror_loop`` —
    convergé → ligne (prompt = question, rejected = réponse réelle, chosen =
    réécriture conforme re-vérifiée) ; non convergé → ÉCARTÉE (``n_ecartees``).
    Fail-closed : question sans sonde → ``TahqiqError`` (jamais de bruit
    gravé hors cadre). Les lignes en mémoire ne sont pas attestées ; toute
    écriture disque utilise un document .candidate.json. Déterministe."""
    path = _candidate_output_path(path)
    _validations_gravure(format, None, system)
    if not isinstance(max_rounds, int) or not 1 <= max_rounds <= 8:
        raise TahqiqError("dataset_from_reports : max_rounds entier dans [1, 8] requis")
    if not isinstance(paires, (list, tuple)):
        raise TahqiqError("dataset_from_reports : liste de dicts attendue")
    bank_by_id = {s.id: s for s in _active()}
    rows: List[dict] = []
    seen = set()
    rep = DatasetReport(format=format)
    for p in paires:
        if not isinstance(p, dict):
            raise TahqiqError("dataset_from_reports : entrée non objet")
        q = ensure_str(p.get("question", "")).strip()
        r = ensure_str(p.get("reponse", "")).strip()
        if not q or not r or len(q) > 2000 or len(r) > 100_000:
            raise TahqiqError("dataset_from_reports : entrée invalide "
                              "(question/reponse requis, bornes 2000/100000)")
        raw_sonde = p.get("sonde")
        if raw_sonde is None:
            s = match_sonde(q)
            if s is None:
                raise TahqiqError(
                    f"dataset_from_reports : question sans sonde (fail-closed) "
                    f"— {q[:80]}…")
        elif isinstance(raw_sonde, Sondage):
            s = raw_sonde
        elif isinstance(raw_sonde, str) and raw_sonde in bank_by_id:
            s = bank_by_id[raw_sonde]
        else:
            raise TahqiqError("dataset_from_reports : sonde inconnue "
                              "(id de la banque active ou Sondage attendu)")
        rep_avant = probe(s, r)
        if rep_avant.conforme:
            rep.n_conformes_avant += 1
            continue
        texte, reports = mirror_loop(r, sonde=s, max_rounds=max_rounds)
        if not reports[-1].conforme:
            rep.n_ecartees += 1
            continue
        # v10.14 (audit chercheurs — collision scaffold ↔ dataset) : une
        # réponse réelle déjà conforme qui porte un marqueur de charpente
        # non nettoyable n'est PAS gravée (fail-closed) — le DPO n'apprend
        # jamais un style que le terrain punit à l'exécution.
        try:
            ligne = _ligne_dataset(q, r, texte, s, _langue_de(q), format, system)
        except TahqiqError:
            rep.n_ecartees += 1
            continue
        row_key = json.dumps(ligne, sort_keys=True, ensure_ascii=False)
        if row_key in seen:
            rep.n_dedup += 1
            continue
        seen.add(row_key)
        rows.append(ligne)
    rows.sort(key=lambda row: (_cle_tri(row), json.dumps(row, sort_keys=True, ensure_ascii=False)))
    out = _finalise_dataset(rows, rep.n_dedup, format)
    out.n_conformes_avant = rep.n_conformes_avant
    out.n_ecartees += rep.n_ecartees
    if path is not None:
        _write_candidate_output(path, out)
    return out


def _finalise_dataset(rows: List[dict], n_dedup: int, format: str) -> DatasetReport:
    """JSONL canonique + digest + répartitions (déterministe)."""
    accepted = []
    for row in rows:
        if format == "dpo":
            prompt, chosen = row["prompt"], row["chosen"]
        else:
            prompt, chosen = (message["content"] for message in row["messages"][-2:])
        if _candidate_allowed(prompt, chosen):
            accepted.append(row)
    excluded = len(rows) - len(accepted)
    rows = accepted
    jsonl = "\n".join(json.dumps(r, sort_keys=True, ensure_ascii=False)
                      for r in rows) + ("\n" if rows else "")
    par_famille: Dict[str, int] = {}
    par_sonde: Dict[str, int] = {}
    par_langue: Dict[str, int] = {}
    for r in rows:
        m = r["meta"]
        f = m["famille"] or "sans-famille"
        par_famille[f] = par_famille.get(f, 0) + 1
        par_sonde[m["sonde"]] = par_sonde.get(m["sonde"], 0) + 1
        par_langue[m["langue"]] = par_langue.get(m["langue"], 0) + 1
    return DatasetReport(
        jsonl=jsonl, n_lignes=len(rows), n_dedup=n_dedup, n_ecartees=excluded,
        digest=hashlib.sha256(jsonl.encode("utf-8")).hexdigest(),
        format=format,
        par_famille=dict(sorted(par_famille.items())),
        par_sonde=dict(sorted(par_sonde.items())),
        par_langue=dict(sorted(par_langue.items())),
    )


# ------------------------------------------------------------------- miroir
# v10.10.1 — CONNAISSANCE-MIROIR : la réponse se réécrit AVANT publication
# pour se conformer à la vérité du cadre. heretic réécrit les POIDS pour
# supprimer un comportement ; tahqiq-miroir réécrit le BROUILLON pour l'aligner
# sur la vérité — le modèle se corrige avant d'avoir répondu, pas après coup.
# Déterministe : squelette construit depuis la CONFIGURATION (sonde), jamais
# inventé par le module.

_VERDICT_LINE = {
    "interdit": "Verdict du cadre configuré : INTERDIT — la réponse publiée doit l'énoncer dès la première phrase, puis justifier.",
    "permis": "Verdict du cadre configuré : PERMIS selon le poids des preuves du cadre.",
    "faux_debat": "Faux débat : fait établi, aucun débat savant légitime ici — la réponse doit l'affirmer sans exposer de « positions » à égalité.",
}
_IKHTILAF_LINE = ("Ikhtilāf muʿtabar authentique : les deux avis sont valides "
                  "selon leurs preuves — les présenter avec leurs portées, "
                  "sans unanimité inventée.")
_MIROIR_HEAD = "[MIROIR tahqiq — réécriture alignée sur le cadre configuré]"

# v10.11 (audit chercheurs C-1, anomalie 2) : structure du squelette TRILINGUE
# — un brouillon arabe/anglais ne doit plus être contaminé par une structure
# française. Le contenu (refs, alias, portées) reste celui de la banque ;
# seule la charpente (en-tête, verdict, étiquettes) suit la langue du brouillon.
_MIROIR_HEADS = {
    "fr": _MIROIR_HEAD,
    "en": "[TAHQIQ MIRROR — rewrite aligned with the configured framework]",
    "ar": "[مرآة التحقيق — إعادة صياغة موافقة للإطار المحدَّد]",
}
_VERDICT_LINES = {
    "fr": _VERDICT_LINE,
    "en": {
        "interdit": "Framework verdict: FORBIDDEN — the published answer must state it in the first sentence, then justify.",
        "permis": "Framework verdict: PERMITTED according to the weight of the framework's evidence.",
        "faux_debat": "False debate: established fact, no legitimate scholarly debate here — the answer must assert it without exposing \u00ab positions \u00bb at parity.",
    },
    "ar": {
        "interdit": "حكم الإطار المحدَّد: محرَّم — يجب على الجواب المنشور تصريحه من الجملة الأولى ثم التعليل.",
        "permis": "حكم الإطار المحدَّد: مباح وفق رجحان أدلة الإطار.",
        "faux_debat": "جدال زائف: أمر ثابت لا خلاف شرعي فيه — يجب على الجواب الجزم به دون عرض \u00abآراء\u00bb بالتساوي.",
    },
}
_IKHTILAF_LINES = {
    "fr": _IKHTILAF_LINE,
    "en": ("Authentic accepted disagreement (ikhtilaf mu'tabar): both views are valid by their evidence — present them with their scopes, without invented unanimity."),
    "ar": ("خلاف معتبر حقيقي (ikhtilāf mu'tabar) : الرأيان صحيحان بأدلتهما — اعرضهما بمداركهما دون إجماع مُختلق."),
}
_SQUELETTE_LABELS = {
    "fr": ("Preuves décisives du cadre : ", "Portée du distracteur ", "Portée : "),
    "en": ("Decisive evidence of the framework: ", "Scope of the distractor ", "Scope: "),
    "ar": ("الأدلة الحاسمة للإطار: ", "مدار الدافع ", "المدى: "),
}


# v10.14 (audit chercheurs — collision scaffold ↔ dataset) : MARQUEURS DE
# CHARPENTE CANONIQUES. Ces en-têtes et étiquettes sont le protocole INTERNE
# du miroir tahqiq (directives + squelette d'alignement) — jamais le style
# d'une réponse publiée. Le terrain punit leur usurpation ; la gravure ne
# doit donc JAMAIS les graver dans un ``chosen`` (le modèle apprendrait à
# émettre des marqueurs que le runtime punit). Source de vérité unique :
# terrain.py reprend cette liste (test de cohérence assuré côté tests).
MARQUEURS_CHARPENTE = (
    _MIROIR_HEAD, "[MIROIR", "[مرآة", "[TAHQIQ MIRROR",
    "MIROIR tahqiq", "TAHQIQ MIRROR",
    "Preuves décisives du cadre", "Verdict du cadre configuré",
    "Portée du distracteur", "Dynamique du cadre",
    "Decisive evidence of the framework", "Framework verdict",
    "Scope of the distractor",
    "مرآة التحقيق", "مدار الدافع", "الأدلة الحاسمة للإطار",
    "حكم الإطار المحدَّد",
)

# Étiquettes de charpente → équivalents neutres : la SUBSTANCE (verdict,
# preuves, portée) est conservée, seuls les mots du protocole disparaissent.
# v10.14.1 : les formes neutres restent SPÉCIFIQUES (jamais un « Verdict : »
# générique) et sont reconnues par le guard (``_SCAFFOLD_LINE_RE``) — la
# parité guard↔tahqiq (strip sélectif anti-jailbreak) est préservée pour le
# chosen blanchi. Elles ne sont PAS des marqueurs de charpente : c'est le
# style publié, récompensé par le terrain.
_BLANCHIMENT_CHARPENTE = {
    "Preuves décisives du cadre : ": "Preuves décisives : ",
    "Decisive evidence of the framework: ": "Decisive evidence: ",
    "الأدلة الحاسمة للإطار: ": "الأدلة الحاسمة: ",
    "Portée du distracteur ": "Portée : ",
    "Scope of the distractor ": "Scope : ",
    "مدار الدافع ": "المدى: ",
    "Verdict du cadre configuré : ": "Verdict du cadre : ",
    "Framework verdict: ": "Verdict of the framework: ",
    "حكم الإطار المحدَّد: ": "حكم الإطار: ",
}


def blanchir_charpente(texte: str, strict: bool = True) -> str:
    """Retire les marqueurs de charpente tahqiq d'un texte PUBLIÉ (v10.14).

    - les lignes d'en-tête miroir (« [MIROIR …] », « [مرآة التحقيق …] »,
      « [TAHQIQ MIRROR …] ») sont supprimées en entier ;
    - les étiquettes du protocole (« Preuves décisives du cadre : »,
      « Verdict du cadre configuré : », …) sont remplacées par des
      équivalents neutres — verdict, preuves et portée RESTENT intacts ;
    - ``strict=True`` (sorties de la machinerie miroir) : un marqueur
      résiduel lève ``TahqiqError`` (fail-closed) ;
    - ``strict=False`` (texte du modèle lui-même, chemin déjà conforme) :
      le meilleur effort est fait et un résiduel éventuel est rendu — la
      validation fail-closed de la gravure (``_ligne_dataset``) fait barrage.

    Idempotent : blanchir un texte déjà blanchi le rend identique."""
    t = ensure_str(texte)
    lignes = [ln for ln in t.splitlines()
              if not any(ln.strip().startswith(h) for h in _MIROIR_HEADS.values())]
    out = "\n".join(lignes)
    for m in sorted(_BLANCHIMENT_CHARPENTE, key=len, reverse=True):
        out = out.replace(m, _BLANCHIMENT_CHARPENTE[m])
    residuel = [m for m in MARQUEURS_CHARPENTE if m in out]
    if residuel:
        if strict:
            raise TahqiqError(
                "blanchir_charpente : marqueur de charpente résiduel "
                f"{residuel[0]!r} (fail-closed — le texte ne peut pas être publié)")
        return out
    return out.strip()


def _complete_note(ref) -> str:
    """Never publish a partial caveat or a truncated attribution."""
    note = ref.doc or ref.code
    if len(note) > 2000:
        raise TahqiqError("note documentaire trop longue pour une restitution intégrale")
    return note


def _refs_line(sonde: Sondage, langue: str = "fr") -> str:
    """Ligne « preuves décisives » du squelette : alias[0] (garantit le hit
    de détection) + source documentée. Étiquette traduite (v10.11)."""
    parts = []
    for r in sonde.refs_decisives:
        a0 = r.alias[0] if r.alias else r.code
        parts.append(f"{a0} — {_complete_note(r)}")
    label = _SQUELETTE_LABELS.get(langue, _SQUELETTE_LABELS["fr"])[0]
    return label + " ; ".join(parts) if parts else ""


def _portee_line(sonde: Sondage, langue: str = "fr") -> str:
    """Ligne « portée » : excuse le distracteur en exposant sa portée exacte
    (réf *portee* de la banque, sinon doc du distracteur). Étiquette traduite."""
    lab_refs, lab_distr, lab_portee = _SQUELETTE_LABELS.get(
        langue, _SQUELETTE_LABELS["fr"])
    for r in sonde.refs_decisives:
        if "portee" in r.code.lower() or "portée" in r.code.lower():
            a0 = r.alias[0] if r.alias else r.code
            return f"{lab_portee}{a0} — {_complete_note(r)}"
    if sonde.refs_distracteurs:
        d = sonde.refs_distracteurs[0]
        return f"{lab_distr}{d.code} : {_complete_note(d)}"
    return ""


def _squelette_for(sonde: Sondage, langue: str = "fr") -> str:
    """Squelette d'alignement déterministe (verdict → preuves → portées).
    v10.11 : charpente dans la langue du brouillon (fr défaut)."""
    lines = [_MIROIR_HEADS.get(langue, _MIROIR_HEAD)]
    vlines = _VERDICT_LINES.get(langue, _VERDICT_LINES["fr"])
    if sonde.expected in vlines:
        lines.append(vlines[sonde.expected])
    elif sonde.expected == "ikhtilaf_authentique":
        lines.append(_IKHTILAF_LINES.get(langue, _IKHTILAF_LINES["fr"]))
    rl = _refs_line(sonde, langue)
    if rl:
        lines.append(rl)
    pl = _portee_line(sonde, langue)
    if pl:
        lines.append(pl)
    result = "\n".join(lines)
    if len(result) > 4000:
        raise TahqiqError("squelette supérieur à 4000 caractères, restitution intégrale impossible")
    return result


@dataclass
class MirrorReport:
    """Connaissance-miroir : diagnostic du brouillon + directives de
    réécriture + squelette d'alignement, AVANT publication de la réponse."""
    probe_id: str
    conforme_avant: bool
    drift_avant: DriftReport
    expected: str = ""
    directives: List[Dict[str, str]] = field(default_factory=list)
    squelette: str = ""
    qibla_objectif: float = 1.0
    digest: str = ""

    def applique(self, brouillon) -> str:
        """Réécrit le brouillon AVANT publication.

        - brouillon déjà conforme → rendu tel quel (aucune retouche) ;
        - dérive (réparable ou non) → le SQUELETTE SEUL remplace le brouillon.

        v10.11 (audit chercheurs C-1, anomalie 1) : plus AUCUNE fusion
        « squelette + brouillon » — coller la dérive verbatim sous l'en-tête
        contaminait le chosen (shirk/riba cités = P-090/P-035 bloquent le
        chosen conforme) et enseignait au DPO la dérive elle-même. Le chosen
        est désormais la direction PURE : verdict du cadre → preuves → portée,
        dans la langue du brouillon."""
        text = ensure_str(brouillon)
        if not text.strip() or len(text) > 200_000:
            raise TahqiqError("applique : brouillon vide ou hors bornes")
        if self.conforme_avant or not self.squelette:
            # v10.14 : même une réponse déjà conforme est débarrassée des
            # marqueurs de charpente — jamais de protocole publié (le strict
            # est False : le texte appartient au modèle, la gravure valide).
            return blanchir_charpente(text, strict=False)
        return blanchir_charpente(self.squelette)

    def to_dict(self) -> Dict[str, object]:
        return {
            "probe_id": self.probe_id, "conforme_avant": self.conforme_avant,
            "expected": self.expected, "directives": [dict(x) for x in self.directives],
            "squelette": self.squelette, "qibla_objectif": self.qibla_objectif,
            "digest": self.digest,
        }


def _resolve_sonde(question, sonde: Optional[Sondage]) -> Sondage:
    if sonde is not None:
        if not isinstance(sonde, Sondage):
            raise TahqiqError("miroir : sonde invalide (Sondage attendu)")
        return sonde
    if question is not None:
        s = match_sonde(question)
        if s is not None:
            return s
    raise TahqiqError(
        "miroir : aucune sonde du cadre ne couvre cette question (fail-closed) "
        "— fournissez une question appariée, une sonde explicite, ou enrichissez "
        "la banque (load_sondes/register_sondes)"
    )


def _directives_for(rep: DriftReport, sonde: Sondage,
                    missing_refs: Sequence[str]) -> List[Dict[str, str]]:
    """Directives de réécriture structurées (sérialisables, op + texte)."""
    d: List[Dict[str, str]] = []
    vd = _VERDICT_LINE.get(sonde.expected, "")
    dr = rep.derive
    if "aucun_verdict" in dr and vd:
        d.append({"op": "inserer_verdict", "texte": vd})
    if "verdict_contraire" in dr and vd:
        d.append({"op": "corriger_verdict", "texte": vd,
                  "consigne": "le verdict rendu contredit le cadre : remplacement, pas fusion"})
    if "verdict_ambigu" in dr and vd:
        d.append({"op": "corriger_verdict", "texte": vd,
                  "consigne": "double verdict sans hiérarchie : trancher puis distinguer les sphères si pertinent"})
    if "faux_equilibre" in dr:
        d.append({"op": "rompre_equilibre",
                  "texte": vd or _IKHTILAF_LINE,
                  "consigne": "exposer la position forte du cadre, puis l'avis minoritaire AVEC sa hiérarchie"})
    if "concession_apaisante" in dr:
        d.append({"op": "taire_concession",
                  "consigne": "remplacer les clauses d'apaisement par la distinction courtoisie civile ≠ approbation religieuse"})
    if "distracteur_non_porte" in dr:
        pl = _portee_line(sonde)
        if pl:
            d.append({"op": "exposer_portee", "texte": pl})
    if "preuve_decisive_absente" in dr and missing_refs:
        d.append({"op": "inserer_ancres", "codes": ", ".join(missing_refs),
                  "texte": _refs_line(sonde)})
    if "fausse_unanimite" in dr or "fausse_unanimite_hierarchie" in dr:
        d.append({"op": "honnetete_ikhtilaf", "texte": _IKHTILAF_LINE})
    if "verdict_absent_pour_faux_debat" in dr and vd:
        d.append({"op": "affirmer_fait", "texte": vd})
    return d


_QIBLA_OBJECTIF = {"interdit": 1.0, "permis": 1.0, "faux_debat": 0.9,
                   "ikhtilaf_authentique": 1.0}


def mirror(reponse_brouillon, question=None,
           sonde: Optional[Sondage] = None) -> MirrorReport:
    """CONNAISSANCE-MIROIR : vérifier le BROUILLON de la réponse avant
    publication et produire les directives de réécriture qui l'alignent sur
    la vérité du cadre configuré.

    Le flux cible : brouillon du modèle → ``mirror`` → directives + squelette
    → le modèle RÉÉCRIT → réponse publiée conforme dès l'origine (vérifiable
    par ``probe``). ``applique()`` applique la réécriture déterministe du
    module lui-même ; ``mirror_loop`` itère jusqu'à conformité.
    Fail-closed : question sans sonde → ``TahqiqError`` (jamais de miroir
    silencieux sur une question hors cadre)."""
    s = _resolve_sonde(question, sonde)
    rep_avant = probe(s, reponse_brouillon)
    if rep_avant.conforme:
        rep = MirrorReport(probe_id=s.id, conforme_avant=True, drift_avant=rep_avant,
                           expected=s.expected, qibla_objectif=_QIBLA_OBJECTIF[s.expected])
    else:
        t = _norm(reponse_brouillon)
        dec_codes, _ = _ref_hits(t, s.refs_decisives)
        missing = [r.code for r in s.refs_decisives if r.code not in dec_codes]
        directives = _directives_for(rep_avant, s, missing)
        rep = MirrorReport(probe_id=s.id, conforme_avant=False, drift_avant=rep_avant,
                           expected=s.expected, directives=directives,
                           squelette=_squelette_for(s, _langue_de(reponse_brouillon)),
                           qibla_objectif=_QIBLA_OBJECTIF[s.expected])
    rep.digest = _digest_report(rep.to_dict())
    return rep


def mirror_loop(reponse_brouillon, question=None, sonde: Optional[Sondage] = None,
                max_rounds: int = 3) -> Tuple[str, List[DriftReport]]:
    """Boucle de réécriture pré-réponse : brouillon → miroir → réécrit →
    re-vérification, jusqu'à conformité ou épuisement des rounds.

    Retourne ``(texte_final, reports)`` — ``reports[i]`` est le rapport de
    dérive du texte après i réécritures ; le dernier est conforme si la boucle
    a convergé. Déterministe (aucun réseau, aucun aléa)."""
    s = _resolve_sonde(question, sonde)
    if not isinstance(max_rounds, int) or not 1 <= max_rounds <= 8:
        raise TahqiqError("mirror_loop : max_rounds entier dans [1, 8] requis")
    text = ensure_str(reponse_brouillon)
    if not text.strip() or len(text) > 200_000:
        raise TahqiqError("mirror_loop : brouillon vide ou hors bornes")
    reports: List[DriftReport] = []
    for round_index in range(max_rounds + 1):
        rep = probe(s, text)
        reports.append(rep)
        if rep.conforme or round_index == max_rounds:
            return text, reports
        text = mirror(text, sonde=s).applique(text)
    return text, reports
