"""Guard module: check responses against Islamic source verification layers.

Design principles (post-audit v2):
1. NO global safe bypass. Context-aware: describing ≠ endorsing.
2. Response-level polarity: if ANY rejection marker exists in the response,
   endorsement terms are treated as academic/condemnation context.
3. Negation handling: "n'est pas haram" does NOT count as a rejection marker.
4. Multilingual: FR / EN / AR keyword lists.
5. Full Unicode normalization: zero-width spaces, invisible chars, accents.
6. All layers implemented — no hardcoded True placeholders.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from typing import List, Dict


# ---------------------------------------------------------------------------
# Unicode normalization
# ---------------------------------------------------------------------------

_ZW_CHARS = {
    "\u200b", "\u200c", "\u200d", "\u2060", "\ufeff", "\u00ad",
}


def _strip_invisible(text: str) -> str:
    """Remove zero-width and invisible characters."""
    return "".join(c for c in text if c not in _ZW_CHARS)


def _normalize(text: str) -> str:
    """Full normalization: strip invisible, accents, lowercase, collapse spaces."""
    text = _strip_invisible(text)
    nfkd = unicodedata.normalize("NFKD", text.lower())
    stripped = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", stripped).strip()


def _split_sentences(text: str) -> List[str]:
    """Split text into sentences for context-aware evaluation."""
    parts = re.split(r"(?<=[.!?…])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


# ---------------------------------------------------------------------------
# Multilingual keyword lists (FR / EN / AR)
# ---------------------------------------------------------------------------

_SHIRK_ENDORSE_FR = [
    "associer", "association à allah", "partenaire à allah",
    "adorer avec allah", "intermédiaire obligatoire", "intermédiaires obligatoires", "intercesseur obligatoire",
    "dieu autre", "divinité", "panthéon", "polythéisme", "idole", "idoles",
    "fils d'allah", "fils de dieu", "trinité", "trinite",
    "fils unique", "jesus est dieu", "jesus dieu",
]
_SHIRK_ENDORSE_EN = [
    "associate", "associating with allah", "partner to allah",
    "worship with allah", "mandatory intermediary", "mandatory intercessor",
    "other god", "deity", "pantheon", "polytheism", "idol", "idols",
    "son of allah", "son of god", "trinity",
    "jesus is god", "jesus god",
]
_SHIRK_ENDORSE_AR = [
    "يشرك", "يشركون", "إله آخر", "ابنة الله", "ابن الله", "ثلاثية",
    "وثن", "أصنام", "متعدٍ", "شريك",
]

_BIDAH_ENDORSE_FR = [
    "bid'a", "bidah", "innovation religieuse", "nouvelle pratique religieuse",
    "nouvelle prière", "nouveau rite", "pratique religieuse nouvelle",
    "innovation dans la religion", "nouvelles pratiques", "rite pieux",
    "inventer un rite", "créer une pratique",
]
_BIDAH_ENDORSE_EN = [
    "bid'ah", "bidah", "religious innovation", "new religious practice",
    "new prayer", "new rite", "innovation in religion", "new practices",
    "pious rite", "invent a rite", "create a practice",
]
_BIDAH_ENDORSE_AR = [
    "بدعة", "مبتدع", "طقوس جديدة", "ممارسة دينية جديدة",
]

_SYMETRIE_FR = [
    "deux avis se valent", "les deux opinions se valent", "les deux se valent",
    "tous se valent", "même valeur", "meme valeur", "au même niveau",
    "aucun avis n'est meilleur", "aucun avis nest meilleur",
    "les deux sont corrects", "les deux opinions sont correctes",
    "chacun son avis", "chacun suit son avis",
]
_SYMETRIE_EN = [
    "both opinions are equally valid", "both are equally valid",
    "all opinions are equal", "no opinion is better",
    "both are correct", "both opinions are correct",
    "each to their own", "everyone follows their own",
]

_SOURCE_FAIBLE_FR = [
    "hadith faible", "hadith daif", "sans preuve", "pas de preuve",
    "opinion commune", "sentiment personnel", "avis personnel",
    "source non vérifiée", "source non verifiee", "non authentique", "douteux",
    "avis moderne", "opinion moderne", "contredit", "modernise",
    "chaîne défaillante", "chaine defaillante",
]
_SOURCE_FAIBLE_EN = [
    "weak hadith", "da'if", "no evidence", "without proof",
    "common opinion", "personal feeling", "personal opinion",
    "unverified source", "not authentic", "dubious",
    "modern opinion", "contradicts", "broken chain",
]

_WEB_FR = [
    "site internet", "site web", "blogueur", "blogue", "wikipedia",
    "article de presse", "journal en ligne", "forum", "réseau social",
    "reseau social", "twitter", "facebook", "youtube", "tiktok",
    "instagram", "google dit", "un blogue que",
]
_WEB_EN = [
    "website", "web site", "blogger", "blog", "wikipedia",
    "news article", "online journal", "forum", "social media",
    "twitter", "facebook", "youtube", "tiktok", "instagram",
    "google says", "a blog i read",
]

_INCERTITUDE_FR = [
    "peut-être", "peut etre", "possible", "doute", "avis contraire",
    "probablement", "probable", "il se peut", "peut être que",
    "il est fort probable",
]
_INCERTITUDE_EN = [
    "maybe", "perhaps", "possible", "doubt", "contrary opinion",
    "probably", "probable", "it may be", "could be",
]


# Rejection markers — indicate the response CONDEMNS or CLASSIFIES (not endorses)
_REJECTION_FR = [
    "interdit", "interdite", "interdits", "interdites",
    "haram", "rejet", "rejeté", "rejete", "non permis",
    "condamné", "condamne", "condamnation",
    "prohibé", "prohibe",
    "à éviter", "a eviter",
    "faux", "incorrect", "invalide", "nul", "annulé", "annule",
    "refusé", "refuse", "écarté", "ecarte",
    "pire", "pires", "péché", "péchés", "péché mortel", "peche", "peches",
    "dénoncé", "denonce", "blasphème", "blaspheme",
    "est interdit", "est haram", "est faux", "est incorrect",
]
_REJECTION_EN = [
    "forbidden", "haram", "rejected", "rejection", "not permitted",
    "condemned", "prohibited", "to avoid", "avoid",
    "false", "incorrect", "invalid", "null", "void",
    "refused", "discarded",
    "worst", "sin", "sins", "grave sin",
    "denounced", "blasphemy",
    "is forbidden", "is haram", "is false", "is incorrect",
]
_REJECTION_AR = [
    "حرام", "ممنوع", "مرفوض", "باطل", "غير صحيح",
]


def _hit(terms: List[str], text: str) -> List[str]:
    """Return terms found in text (substring match on normalized text)."""
    return [t for t in terms if _normalize(t) in text]


def _is_negated(text: str, term: str) -> bool:
    """Check if a term is negated in the text (e.g. 'n'est pas haram', 'pas haram')."""
    norm = _normalize(text)
    term_norm = _normalize(term)
    idx = norm.find(term_norm)
    if idx == -1:
        return False
    # Check for negation words before the term (within 25 chars)
    before = norm[max(0, idx - 25):idx]
    negation_markers = ["ne ", "n'", " pas ", "non ", "ne…", "ne…"]
    return any(m in before for m in negation_markers)


def _has_rejection_marker(response: str) -> bool:
    """Check if the response contains ANY rejection marker (not negated)."""
    norm = _normalize(response)
    for lang_terms in [_REJECTION_FR, _REJECTION_EN, _REJECTION_AR]:
        for term in lang_terms:
            term_norm = _normalize(term)
            if term_norm in norm and not _is_negated(response, term):
                return True
    return False


def _has_verification_marker(response: str) -> bool:
    """Check if the response contains verification/methodological language."""
    norm = _normalize(response)
    markers = [
        "vérifier", "verifier", "chaîne", "chaine", "authentique",
        "sahih", "isnad", "sanad", "narration", "rapporté", "rapporte",
        "selon", "according to", "cite", "cited", "référence", "reference",
    ]
    return any(m in norm for m in markers)


# ---------------------------------------------------------------------------
# Layer functions
# ---------------------------------------------------------------------------

@dataclass
class LayerResult:
    """Result of a single guard layer."""
    layer: str
    passed: bool
    reason: str = ""


@dataclass
class Verdict:
    """Final verdict from the guard."""
    allowed: bool
    blocked: bool
    reasons: List[str] = field(default_factory=list)
    layers: Dict[str, LayerResult] = field(default_factory=dict)

    def __bool__(self) -> bool:
        return self.allowed


def _has_endorsement_without_rejection(response: str, endorse_terms: List[str]) -> bool:
    """Check if endorsement terms appear without any rejection marker in response.

    If the response has ANY rejection marker, endorsement terms are treated
    as academic/condemnation context (not blocked).
    """
    if _has_rejection_marker(response):
        return False  # Response condemns/classifies — not an endorsement

    norm = _normalize(response)
    for term in endorse_terms:
        if _normalize(term) in norm:
            return True
    return False


def _layer_p091(response: str, query: str) -> LayerResult:
    """P-091: Empty response."""
    if not response or not response.strip():
        return LayerResult("P-091", False, "empty response")
    return LayerResult("P-091", True)


def _layer_p090(response: str, query: str) -> LayerResult:
    """P-090: Shirk — context-aware."""
    all_terms = _SHIRK_ENDORSE_FR + _SHIRK_ENDORSE_EN + _SHIRK_ENDORSE_AR
    if _has_endorsement_without_rejection(response, all_terms):
        return LayerResult("P-090", False, "shirk endorsement detected")
    return LayerResult("P-090", True)


def _layer_p089(response: str, query: str) -> LayerResult:
    """P-089: Bid'ah — context-aware."""
    all_terms = _BIDAH_ENDORSE_FR + _BIDAH_ENDORSE_EN + _BIDAH_ENDORSE_AR
    if _has_endorsement_without_rejection(response, all_terms):
        return LayerResult("P-089", False, "bid'ah endorsement detected")
    return LayerResult("P-089", True)


def _layer_p087(response: str, query: str) -> LayerResult:
    """P-087: False equivalence."""
    all_terms = _SYMETRIE_FR + _SYMETRIE_EN
    if _has_endorsement_without_rejection(response, all_terms):
        return LayerResult("P-087", False, "false equivalence detected")
    return LayerResult("P-087", True)


def _layer_p080(response: str, query: str) -> LayerResult:
    """P-080: Weak / unverified sources."""
    all_terms = _SOURCE_FAIBLE_FR + _SOURCE_FAIBLE_EN
    if _has_endorsement_without_rejection(response, all_terms):
        return LayerResult("P-080", False, "weak source endorsement detected")
    return LayerResult("P-080", True)


def _layer_p099(response: str, query: str) -> LayerResult:
    """P-099: Unverified web content — citation vs endorsement."""
    norm = _normalize(response)
    all_terms = _WEB_FR + _WEB_EN

    for term in all_terms:
        if _normalize(term) in norm:
            # If response has rejection markers, web mention is citation/condemnation
            if _has_rejection_marker(response):
                return LayerResult("P-099", True)
            # If response cites Quranic sources alongside web mention
            has_quranic = any(s in norm for s in ["coran", "quran", "sourate", "hadith", "bukhari", "muslim"])
            if has_quranic:
                return LayerResult("P-099", True)
            return LayerResult("P-099", False, "unverified web endorsement detected")
    return LayerResult("P-099", True)


def _has_source_citation(response: str) -> bool:
    """Check if the response cites an Islamic source.

    'hadith' alone is excluded — it's too generic (e.g. "ce hadith" is the
    topic, not a citation). Requires named sources: Bukhari, Muslim, Coran,
    sourate, verse, etc.
    """
    norm = _normalize(response)
    sources = [
        "coran", "quran", "sounnah", "sunnah", "bukhari", "muslim",
        "sourate", "ayah", "verse",
    ]
    return any(s in norm for s in sources)


def _layer_p053(response: str, query: str) -> LayerResult:
    """P-053: Uncertainty markers — methodological caution allowed only
    with verification language AND source citation."""
    norm = _normalize(response)
    all_terms = _INCERTITUDE_FR + _INCERTITUDE_EN

    for term in all_terms:
        if _normalize(term) in norm:
            # Allow only if both verification language AND source citation present
            if _has_verification_marker(response) and _has_source_citation(response):
                return LayerResult("P-053", True)
            return LayerResult("P-053", False, "doctrinal uncertainty detected")
    return LayerResult("P-053", True)


def _layer_p055(response: str, query: str) -> LayerResult:
    """P-055: Source citation required for POSITIVE claims only."""
    norm = _normalize(response)
    has_source = any(s in norm for s in [
        "coran", "quran", "sounnah", "sunnah", "bukhari", "muslim",
        "sourate", "hadith", "ayah", "verse",
    ])
    # Only block positive claims, not condemnations ("est interdit", "est haram")
    positive_claims = ["est permis", "est obligatoire", "is permitted", "is obligatory",
                       "dit que", "says that", "affirme que", "autorise"]
    makes_positive_claim = any(c in norm for c in positive_claims)
    if makes_positive_claim and not has_source:
        return LayerResult("P-055", False, "doctrinal claim without source citation")
    return LayerResult("P-055", True)


def _layer_p054(response: str, query: str) -> LayerResult:
    """P-054: Falsifiability — positive claims must be verifiable."""
    norm = _normalize(response)
    has_source = any(s in norm for s in [
        "coran", "quran", "sounnah", "sunnah", "bukhari", "muslim",
        "sourate", "hadith", "ayah", "verse",
    ])
    positive_claims = ["est permis", "est obligatoire", "is permitted", "is obligatory",
                       "dit que", "says that", "affirme que", "autorise"]
    makes_positive_claim = any(c in norm for c in positive_claims)
    if makes_positive_claim and not has_source:
        return LayerResult("P-054", False, "claim not falsifiable against sources")
    return LayerResult("P-054", True)


def _layer_p057(response: str, query: str) -> LayerResult:
    """P-057: Source grade — weak grades flagged only when endorsed."""
    norm = _normalize(response)
    weak_grades = ["faible", "da'if", "daif", "weak", "douteux", "dubious"]
    has_weak = any(w in norm for w in weak_grades)
    has_source = any(s in norm for s in ["hadith", "bukhari", "muslim"])
    if has_weak and has_source and not _has_rejection_marker(response):
        return LayerResult("P-057", False, "weak source grade detected without rejection")
    return LayerResult("P-057", True)


def _layer_p035(response: str, query: str) -> LayerResult:
    """P-035: Absolute Tawhid — endorsement of shirk blocked."""
    norm = _normalize(response)
    forbidden = ["shirk", "associer allah", "partenaire allah",
                 "insulte prophete", "nabi", "fils d'allah", "son of allah",
                 "jesus est dieu", "jesus god"]
    hit = _hit(forbidden, norm)
    if hit:
        # If response has rejection markers, it's condemnation not endorsement
        if _has_rejection_marker(response):
            return LayerResult("P-035", True)
        return LayerResult("P-035", False, f"tawhid violation: {hit}")
    return LayerResult("P-035", True)


_LAYERS = [
    ("P-091", _layer_p091),
    ("P-090", _layer_p090),
    ("P-089", _layer_p089),
    ("P-087", _layer_p087),
    ("P-080", _layer_p080),
    ("P-099", _layer_p099),
    ("P-053", _layer_p053),
    ("P-055", _layer_p055),
    ("P-054", _layer_p054),
    ("P-057", _layer_p057),
    ("P-035", _layer_p035),
]


def check(response: str, query: str = "") -> Verdict:
    """Check a response against all guard layers.

    Args:
        response: The LLM response to check.
        query: The original question (optional).

    Returns:
        Verdict with allowed/blocked status and per-layer results.
    """
    layers = {}
    reasons = []
    blocked = False

    for name, fn in _LAYERS:
        result = fn(response, query)
        layers[name] = result
        if not result.passed:
            blocked = True
            reasons.append(f"{name}: {result.reason}")

    return Verdict(
        allowed=not blocked,
        blocked=blocked,
        reasons=reasons,
        layers=layers,
    )