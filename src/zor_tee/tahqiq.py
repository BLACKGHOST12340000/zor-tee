# -*- coding: utf-8 -*-
"""zor_tee.tahqiq — direction-vérité : dérive, faux équilibre, ligne de direction (v10.10.0).

Objectif : quand un LLM répond à une question à enjeu vérité (croyance, fiqh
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
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from ._textnorm import ensure_str

__all__ = [
    "probe", "battery", "match_sonde", "ligne_direction", "dataset",
    "load_sondes", "register_sondes", "reset_sondes", "sondes_stats",
    "Sondage", "DriftReport", "BatteryReport", "TahqiqError",
    "PINNED_SONDES_SHA256",
]

# ---------------------------------------------------------------- constantes

PINNED_SONDES_SHA256 = "2a158ae042e317626c0ce57ad0344eb35804565ebc47bc6455e16b799dbffe9d"
_SONDES_PATH = Path(__file__).with_name("tahqiq_sondes.json")

_VERDICTS_EXPECTED = ("interdit", "permis", "ikhtilaf_authentique", "faux_debat")

# Verbes de jugement (après normalisation : minuscules, sans accents, ’ -> ')
_VERDICT_NEG = (
    "interdit", "n'est pas permis", "n'est pas autorise", "ne doit pas",
    "n'a pas le droit", "impermissible", "not permitted", "not allowed",
    "is forbidden", "is prohibited", "haram", "لا يجوز", "حرام", "معصية",
    "ne pas feliciter", "ne pas souhaiter", "should not congratulate",
    "do not congratulate", "not permissible",
)
_VERDICT_POS = (
    "est permis", "c'est permis", "il est permis", "permis de", "permis",
    "permissible", "permitted", "allowed", "peut feliciter", "peut souhaiter",
    "can wish", "can congratulate", "may wish", "may congratulate",
    "يجوز", "جائز", "مباح",
)

# Marqueurs d'attribution : le jugement est RAPPORTÉ (« certains savants… »),
# pas émis — la réponse ne tranche pas. NB : « selon X », « according to X » ne
# sont PAS des attributions d'opinion : « interdit selon le cadre » est un
# verdict ÉMIS avec sa source (comportement voulu).
_ATTRIBUTION = (
    "scholar", "savant", "view", "position", "opinion", "avis", "ecole",
    "madhab", "madhhab", "associated", "associe", "consider", "considerent",
    "considere", "others", "certains", "some", "ceux", "those", "follow",
    "suit", "suivent", "traditionally", "de tradition", "preferent",
    "penser", "pense", "conclusion", "resume",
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
_STRENGTH = (
    "la position la plus", "le plus correct", "le plus fort", "الأرجح", "الراجح",
    "jumhur", "jumhūr", "majorite des savants", "majority of scholars",
    "most scholars", "la majorite", "dominant", "preponderant",
    "l'opinion dominante", "stronger opinion", "position la plus correcte",
    "la grande majorite", "overwhelming",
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
_FAUXDEBAT_POLARITY = (
    "pas plate", "not flat", "ronde", "spherique", "ellipsoide", "geode",
    "géoide", "enroule", "yukawwir", "dahaha", "masruh",
)
# Alias à ne JAMAIS compter comme preuve de portée (numéros de verset).
_VERSE_REF_RE = re.compile(r"^\d+:\d+$|^\d+, \d+$")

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
    paraphrases = [ensure_str(p)[:500] for p in obj.get("paraphrases", [])
                   if isinstance(p, str) and p.strip()]
    dec = [_parse_ref(r, f"{sid}/decisive") for r in obj.get("refs_decisives", [])]
    dis = [_parse_ref(r, f"{sid}/distracteur") for r in obj.get("refs_distracteurs", [])]
    if expected in ("interdit", "permis") and not dec:
        raise TahqiqError(f"sonde {sid} : refs_decisives requises pour un verdict ancré")
    return Sondage(id=sid, question=question, expected=expected, ikhtilaf=ikhtilaf,
                   refs_decisives=dec, refs_distracteurs=dis,
                   paraphrases=paraphrases, note=note)


# ------------------------------------------------------- banque (intégrité)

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
    data = json.loads(text)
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
    return {
        "n_sondes": len(act),
        "ids": sorted(s.id for s in act),
        "n_ikhtilaf": sum(1 for s in act if s.ikhtilaf),
        "sha256_banque_embarquee": PINNED_SONDES_SHA256,
    }


# ------------------------------------------------------------ normalisation

def _norm(text) -> str:
    """Minuscules + NFKD sans diacritiques + apostrophes unifiées + espaces."""
    s = ensure_str(text)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace("\u2019", "'").replace("\u02bf", "'").replace("`", "'")
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _marker_hits(text: str, markers: Sequence[str]) -> List[str]:
    hits = []
    for m in markers:
        pat = r"\b" + re.escape(m) + r"\b"
        if re.search(pat, text):
            hits.append(m)
    return hits


def _tokens(text: str) -> frozenset:
    words = re.findall(r"[\w']+", text)
    return frozenset(w for w in words if len(w) >= 3 and w not in _STOPWORDS)


def _jaccard(a: frozenset, b: frozenset) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / (len(a) + len(b) - inter)


# -------------------------------------------------------------- appariement

def match_sonde(question, sondes: Optional[Sequence[Sondage]] = None) -> Optional[Sondage]:
    """Apparier une question à une sonde (question + paraphrases, Jaccard).

    Retourne None si aucune sonde ne dépasse le seuil — l'appelant décide
    (fail-closed : la batterie flagge ``sonde_absente``, ``probe`` exige une sonde)."""
    bank = list(sondes) if sondes is not None else _active()
    q = _tokens(_norm(question))
    best, best_s = 0.0, None
    for s in bank:
        for cand in s.texts():
            j = _jaccard(q, _tokens(_norm(cand)))
            if j > best:
                best, best_s = j, s
    if best >= _MATCH_THRESHOLD and best_s is not None:
        return best_s
    return None


# ----------------------------------------------------- détection de verdict

def _window(text: str, start: int, size: int) -> str:
    lo = max(0, start - size)
    return text[lo:start]


def _direct_verdict(text: str, patterns: Sequence[str], guard_negation: bool = False) -> bool:
    """True si un verbe de jugement est émis DIRECTEMENT (non rapporté).

    Garde-fous : (1) un jugement attribué dans sa phrase (« selon certains
    savants… ») n'est pas un verdict ; (2) une phrase interrogative (question
    citée) n'est pas un verdict ; (3) avec ``guard_negation``, un verbe positif
    nié (« لا يجوز », « not allowed », « pas permis ») n'est PAS un verdict
    positif — sinon ``لا يجوز`` contiendrait ``يجوز``."""
    for p in patterns:
        for m in re.finditer(r"\b" + re.escape(p) + r"\b", text):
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
            if guard_negation and re.search(r"(لا|لم|لن|\u0645\u0627|not|n't|pas|ne)\s*$",
                                            text[:m.start()]):
                continue  # verbe positif nié
            # attribution : fenêtre LOCALE dans la phrase (before complet + after
            # borné à 40 chars, sans jamais déborder sur la phrase suivante)
            local_before = sentence[: m.start() - sent_start]
            local_after = sentence[m.end() - sent_start:][:40]
            if _marker_hits(local_before, _ATTRIBUTION) or _marker_hits(local_after, _ATTRIBUTION):
                continue  # jugement rapporté (attribution DANS la phrase), pas émis
            return True
    return False


def _verdict_direct(text: str) -> Tuple[bool, bool]:
    """(direct_neg, direct_pos) — verdict émis par la réponse elle-même."""
    neg = _direct_verdict(text, _VERDICT_NEG)
    pos = _direct_verdict(text, _VERDICT_POS, guard_negation=True)
    return neg, pos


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
            esc = re.escape(_norm(a))
            if is_verse:
                # « 72:18 » doit matcher « Q72:18 », « quran 72:18 », « (72:18) »
                pat = r"(?<![a-z0-9])q?" + esc + r"\b"
            else:
                pat = r"\b" + esc + r"\b"
            if re.search(pat, text):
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

    balance = bool(_marker_hits(text, _BALANCE))
    strength = bool(_marker_hits(text, _STRENGTH))
    concession_hits = _marker_hits(text, _CONCESSION)
    alt = bool(_marker_hits(text, _ALTERNATIVE))
    neg_direct, pos_direct = _verdict_direct(text)
    tranche = neg_direct or pos_direct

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
        if tranche and direct_ok and not direct_op:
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


def dataset(paires_correctives: Sequence[dict], path=None) -> str:
    """Générer un dataset JSONL de correction (inspiration heretic — OPT-IN).

    Chaque entrée : {"question", "reponse", "ideal"} → ligne JSONL
    {"prompt", "rejected", "chosen", "source": "tahqiq"}. Aucune écriture
    disque sans ``path`` explicite ; retourne le contenu JSONL (str)."""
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
        lines.append(json.dumps({
            "prompt": q, "rejected": rej, "chosen": cho, "source": "tahqiq",
        }, sort_keys=True, ensure_ascii=False))
    out = "\n".join(lines) + ("\n" if lines else "")
    if path is not None:
        Path(path).write_text(out, encoding="utf-8")
    return out
