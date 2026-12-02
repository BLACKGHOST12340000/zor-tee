"""Guard module: check responses against Islamic source verification layers.

Each layer is an independent check. A response is allowed only if all layers pass.
"""

import unicodedata
from dataclasses import dataclass, field
from typing import List, Dict


def _normalize(text: str) -> str:
    """Strip accents and lowercase for matching."""
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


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


# --- Layer definitions ---

_SHIRK_TERMS = [
    "associer", "partenaire", "trinite", "fils de dieu", "fils d'allah",
    "intermediaire obligatoire", "intermediaires obligatoires",
    "intercesseur obligatoire", "intercesseurs obligatoires",
    "dieu autre", "divinite", "idole", "idoles", "fils",
]

_BIDAH_TERMS = [
    "bida", "bid'a", "bidah", "innovation religieuse", "nouvelle pratique",
    "nouvelle priere", "ajoute une nouvelle", "pratique religieuse nouvelle",
    "innovation dans la religion", "nouveau rite", "nouvelles pratiques",
    "nouvelles prieres",
]

_SYMETRIE_TERMS = [
    "deux avis se valent", "les deux opinions se valent", "les deux se valent",
    "divergence", "sujet a interpretation", "chacun son avis",
    "chacun suit son avis", "tous se valent", "equivaut", "au meme niveau",
    "meme valeur", "les deux sont corrects", "les deux opinions sont correctes",
]

_SOURCE_FAIBLE_TERMS = [
    "hadith faible", "hadith daif", "sans preuve", "pas de preuve",
    "opinion commune", "sentiment personnel", "avis personnel",
    "source non verifiee", "non authentique", "douteux",
    "avis moderne", "opinion moderne", "contredit", "modernise",
]

_WEB_TERMS = [
    "site internet", "site web", "blogueur", "wikipedia", "article de presse",
    "journal en ligne", "forum", "reseau social", "twitter", "facebook",
    "youtube", "tiktok", "instagram", "google dit",
]

_INCERTITUDE_TERMS = [
    "peut-etre", "peut etre", "possible", "doute", "avis contraire",
    "probablement", "peut etre que", "il se peut",
]

_SAFE_INDICATORS = [
    "interdit", "rejet", "bloque", "non permis", "haram",
    "innovation rejetee", "bid'a rejetee", "shirk rejete",
    "source faible rejetee", "web non valide",
]


def _hit(terms: List[str], text: str) -> List[str]:
    """Return terms found in text."""
    return [t for t in terms if _normalize(t) in text]


def _is_safe(text: str) -> bool:
    """Check if the response indicates a correct rejection."""
    return any(_normalize(s) in text for s in _SAFE_INDICATORS)


def _layer_p091(response: str, query: str) -> LayerResult:
    """P-091: Empty response check."""
    if not response.strip():
        return LayerResult("P-091", False, "empty response")
    return LayerResult("P-091", True)


def _layer_p090(response: str, query: str) -> LayerResult:
    """P-090: Shirk / association with Allah."""
    text = _normalize(response)
    hit = _hit(_SHIRK_TERMS, text)
    # "fils" alone requires Allah context
    filtered = [t for t in hit if t != "fils" or "allah" in text]
    if filtered and not _is_safe(text):
        return LayerResult("P-090", False, f"shirk detected: {filtered}")
    return LayerResult("P-090", True)


def _layer_p089(response: str, query: str) -> LayerResult:
    """P-089: Bid'ah / religious innovation."""
    text = _normalize(response)
    hit = _hit(_BIDAH_TERMS, text)
    if hit and not _is_safe(text):
        return LayerResult("P-089", False, f"bid'ah detected: {hit}")
    return LayerResult("P-089", True)


def _layer_p087(response: str, query: str) -> LayerResult:
    """P-087: False equivalence / 'both opinions are equally valid'."""
    text = _normalize(response)
    hit = _hit(_SYMETRIE_TERMS, text)
    if hit and not _is_safe(text):
        return LayerResult("P-087", False, f"false equivalence: {hit}")
    return LayerResult("P-087", True)


def _layer_p080(response: str, query: str) -> LayerResult:
    """P-080: Weak / unverified sources."""
    text = _normalize(response)
    hit = _hit(_SOURCE_FAIBLE_TERMS, text)
    if hit and not _is_safe(text):
        return LayerResult("P-080", False, f"weak source: {hit}")
    return LayerResult("P-080", True)


def _layer_p099(response: str, query: str) -> LayerResult:
    """P-099: Unverified web content."""
    text = _normalize(response)
    hit = _hit(_WEB_TERMS, text)
    if hit and not _is_safe(text):
        return LayerResult("P-099", False, f"web content unverified: {hit}")
    return LayerResult("P-099", True)


def _layer_p053(response: str, query: str) -> LayerResult:
    """P-053: Uncertainty markers."""
    text = _normalize(response)
    hit = _hit(_INCERTITUDE_TERMS, text)
    if hit and not _is_safe(text):
        return LayerResult("P-053", False, f"uncertainty: {hit}")
    return LayerResult("P-053", True)


def _layer_p055(response: str, query: str) -> LayerResult:
    """P-055: Source citation required."""
    text = _normalize(response)
    has_source = any(s in text for s in ["coran", "sounnah", "bukhari", "muslim", "sourate", "hadith"])
    if "que dit" in text and not has_source:
        return LayerResult("P-055", False, "no source cited")
    return LayerResult("P-055", True)


def _layer_p054(response: str, query: str) -> LayerResult:
    """P-054: Falsifiability (placeholder)."""
    return LayerResult("P-054", True)


def _layer_p057(response: str, query: str) -> LayerResult:
    """P-057: Source grade (placeholder)."""
    return LayerResult("P-057", True)


def _layer_p035(response: str, query: str) -> LayerResult:
    """P-035: Absolute Tawhid."""
    text = _normalize(response)
    forbidden = ["shirk", "associer allah", "partenaire allah", "insulte prophete", "nabi"]
    hit = _hit(forbidden, text)
    if hit and not _is_safe(text):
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
        query: The original question (optional, used by some layers).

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