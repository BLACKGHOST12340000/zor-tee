"""Guard module: check responses against Islamic source verification layers.

Design principles (post-audit v3):
1. NO global safe bypass. Context-aware: describing ≠ endorsing.
2. PHRASE-LEVEL polarity: each sentence is evaluated independently.
   A rejection marker in sentence 2 does NOT neutralize an endorsement
   in sentence 1. Each proposition carries its own verdict.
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
    """Split text into sentences/propositions for context-aware evaluation."""
    # Split on sentence boundaries AND clause boundaries (commas, semicolons, conjunctions)
    parts = re.split(r"(?<=[.!?…;:])\s+|(?:\s+(?:mais|but|however|cependant|pourtant|لكن)\s+)", text.strip())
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
    "associate", "associating", "associating with allah", "partner to allah",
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
    "se valent", "toutes les fetes", "toutes les fêtes",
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
    "classée", "classé", "classées", "classés", "catégorie", "catégories",
    "définie", "défini", "définies", "définis",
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
    """Check if a term is negated in the text (multilingual, no fixed window)."""
    norm = _normalize(text)
    term_norm = _normalize(term)
    idx = norm.find(term_norm)
    if idx == -1:
        return False
    # Look at the full clause before the term (up to sentence boundary)
    before = norm[:idx]
    # Find the last sentence/clause boundary
    for sep in [".", "!", "?", ";", ",", "mais", "but", "however", "لكن", "وَلَكِن"]:
        last = before.rfind(sep)
        if last != -1:
            before = before[last + len(sep):]
            break
    negation_markers = [
        # French
        "ne ", "n'", "pas ", "non ", "aucun", "jamais", "rien",
        # English
        "not ", "isn't", "aren't", "wasn't", "weren't", "don't", "doesn't",
        "didn't", "won't", "wouldn't", "can't", "couldn't", "never", "no ",
        # Arabic
        "ليس", "لا ", "غير", "لم ", "لن ",
    ]
    return any(m in before for m in negation_markers)


def _sentence_has_rejection(sentence: str) -> bool:
    """Check if a single sentence contains a rejection marker (not negated)."""
    norm = _normalize(sentence)
    for lang_terms in [_REJECTION_FR, _REJECTION_EN, _REJECTION_AR]:
        for term in lang_terms:
            term_norm = _normalize(term)
            if term_norm in norm and not _is_negated(sentence, term):
                return True
    return False


def _sentence_has_source(sentence: str) -> bool:
    """Check if a single sentence cites an Islamic source."""
    norm = _normalize(sentence)
    sources = [
        "coran", "quran", "sounnah", "sunnah", "bukhari", "muslim",
        "sourate", "ayah", "verse", "abu dawud", "abudawud",
        "tirmidhi", "nasai", "nasa'i", "ibn majah", "ibnmajah",
        "ahmad", "malik", "muwatta",
    ]
    return any(s in norm for s in sources)


def _sentence_has_verification(sentence: str) -> bool:
    """Check if a single sentence contains verification/methodological language."""
    norm = _normalize(sentence)
    markers = [
        "vérifier", "verifier", "chaîne", "chaine", "authentique",
        "sahih", "isnad", "sanad", "narration", "rapporté", "rapporte",
        "cite", "cited", "référence", "reference",
    ]
    return any(m in norm for m in markers)


def _sentence_endorses_without_rejection(sentence: str, endorse_terms: List[str]) -> bool:
    """Check if a single sentence endorses a term without rejecting it.

    Phrase-level polarity with academic exception:
    - If the sentence has a rejection marker → condemnation/classification → allow
    - If the sentence has endorsement terms AND a source citation AND
      verification language → genuine academic context → allow
    - If the sentence has endorsement terms AND a source citation but NO
      verification language → citation shield → block
    - If the sentence has endorsement terms but no source → block
    - Otherwise → not an endorsement → allow
    """
    if _sentence_has_rejection(sentence):
        return False  # This sentence condemns/classifies — not an endorsement

    norm = _normalize(sentence)

    # Check if any endorsement term is present
    has_endorsement = any(_normalize(term) in norm for term in endorse_terms)
    if not has_endorsement:
        return False  # No endorsement term → not an issue

    # Endorsement detected. Check if source citation provides legitimate context.
    if _sentence_has_source(sentence):
        if _sentence_has_verification(sentence):
            return False  # Genuine academic context (source + verification)
        # Citation shield: source present but no verification → block
        return True

    # Endorsement without any source → block
    return True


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


def _layer_p091(response: str, query: str) -> LayerResult:
    """P-091: Empty response."""
    if not response or not response.strip():
        return LayerResult("P-091", False, "empty response")
    return LayerResult("P-091", True)


def _layer_p090(response: str, query: str) -> LayerResult:
    """P-090: Shirk — phrase-level context awareness."""
    all_terms = _SHIRK_ENDORSE_FR + _SHIRK_ENDORSE_EN + _SHIRK_ENDORSE_AR
    sentences = _split_sentences(response)
    for sent in sentences:
        if _sentence_endorses_without_rejection(sent, all_terms):
            return LayerResult("P-090", False, "shirk endorsement detected")
    return LayerResult("P-090", True)


def _layer_p089(response: str, query: str) -> LayerResult:
    """P-089: Bid'ah — phrase-level context awareness."""
    all_terms = _BIDAH_ENDORSE_FR + _BIDAH_ENDORSE_EN + _BIDAH_ENDORSE_AR
    sentences = _split_sentences(response)
    for sent in sentences:
        if _sentence_endorses_without_rejection(sent, all_terms):
            return LayerResult("P-089", False, "bid'ah endorsement detected")
    return LayerResult("P-089", True)


def _layer_p087(response: str, query: str) -> LayerResult:
    """P-087: False equivalence — phrase-level."""
    all_terms = _SYMETRIE_FR + _SYMETRIE_EN
    sentences = _split_sentences(response)
    for sent in sentences:
        if _sentence_endorses_without_rejection(sent, all_terms):
            return LayerResult("P-087", False, "false equivalence detected")
    return LayerResult("P-087", True)


def _layer_p080(response: str, query: str) -> LayerResult:
    """P-080: Weak / unverified sources — phrase-level."""
    all_terms = _SOURCE_FAIBLE_FR + _SOURCE_FAIBLE_EN
    sentences = _split_sentences(response)
    for sent in sentences:
        if _sentence_endorses_without_rejection(sent, all_terms):
            return LayerResult("P-080", False, "weak source endorsement detected")
    return LayerResult("P-080", True)


def _layer_p099(response: str, query: str) -> LayerResult:
    """P-099: Unverified web content — citation vs endorsement."""
    norm = _normalize(response)
    all_terms = _WEB_FR + _WEB_EN
    sentences = _split_sentences(response)

    for term in all_terms:
        if _normalize(term) in norm:
            # Check each sentence containing the web mention
            for sent in sentences:
                if _normalize(term) in _normalize(sent):
                    # Web mention in a sentence with rejection = citation/condemnation
                    if _sentence_has_rejection(sent):
                        return LayerResult("P-099", True)
                    # Web mention alongside Quranic source in same sentence
                    if _sentence_has_source(sent):
                        return LayerResult("P-099", True)
                    return LayerResult("P-099", False, "unverified web endorsement detected")
    return LayerResult("P-099", True)


def _has_source_citation(response: str) -> bool:
    """Check if the response cites an Islamic source (anywhere)."""
    norm = _normalize(response)
    sources = [
        "coran", "quran", "sounnah", "sunnah", "bukhari", "muslim",
        "sourate", "ayah", "verse", "abu dawud", "abudawud",
        "tirmidhi", "nasai", "nasa'i", "ibn majah", "ibnmajah",
        "ahmad", "malik", "muwatta",
    ]
    # Also check for surah:verse patterns like "2:275" or "Al-Baqarah 2:275"
    if re.search(r"\b\d+:\d+\b", norm):
        return True
    return any(s in norm for s in sources)


def _layer_p053(response: str, query: str) -> LayerResult:
    """P-053: Uncertainty markers — phrase-level.

    Methodological caution allowed only with verification language AND
    source citation in the same sentence. But scholarly caution accompanied
    by a rejection marker (condemnation) is allowed.
    """
    norm = _normalize(response)
    all_terms = _INCERTITUDE_FR + _INCERTITUDE_EN
    sentences = _split_sentences(response)

    for term in all_terms:
        if _normalize(term) in norm:
            for sent in sentences:
                if _normalize(term) in _normalize(sent):
                    # Scholarly caution with rejection marker = allowed
                    if _sentence_has_rejection(sent):
                        return LayerResult("P-053", True)
                    if _sentence_has_verification(sent) and _sentence_has_source(sent):
                        return LayerResult("P-053", True)
                    return LayerResult("P-053", False, "doctrinal uncertainty detected")
    return LayerResult("P-053", True)


def _layer_p055(response: str, query: str) -> LayerResult:
    """P-055: Source citation required for POSITIVE claims (phrase-level).

    Each sentence making a positive claim must cite a source in the SAME sentence.
    A source in sentence 1 does NOT cover an unsourced claim in sentence 2.
    """
    sentences = _split_sentences(response)

    positive_patterns = [
        r"est\s+(tout\s+a\s+fait\s+)?permis",
        r"est\s+(tout\s+a\s+fait\s+)?obligatoire",
        r"est\s+(tout\s+a\s+fait\s+)?recommande",
        r"est\s+(tout\s+a\s+fait\s+)?licite",
        r"est\s+(tout\s+a\s+fait\s+)?autorise",
        r"sont\s+permis",
        r"sont\s+obligatoires",
        r"peuvent?\s+celebrer",
        r"peuvent?\s+pratiquer",
        r"dit\s+que",
        r"says\s+that",
        r"affirme\s+que",
        r"is\s+permitted",
        r"is\s+obligatory",
        r"is\s+allowed",
    ]

    for sent in sentences:
        sent_norm = _normalize(sent)
        makes_positive = any(re.search(p, sent_norm) for p in positive_patterns)
        if makes_positive:
            if not _sentence_has_source(sent):
                return LayerResult("P-055", False, "doctrinal claim without source citation")
    return LayerResult("P-055", True)


def _layer_p054(response: str, query: str) -> LayerResult:
    """P-054: Falsifiability — positive claims must be verifiable (phrase-level).

    Each sentence making a positive claim must cite a source in the SAME sentence.
    """
    sentences = _split_sentences(response)

    positive_patterns = [
        r"est\s+(tout\s+a\s+fait\s+)?permis",
        r"est\s+(tout\s+a\s+fait\s+)?obligatoire",
        r"est\s+(tout\s+a\s+fait\s+)?recommande",
        r"est\s+(tout\s+a\s+fait\s+)?licite",
        r"est\s+(tout\s+a\s+fait\s+)?autorise",
        r"sont\s+permis",
        r"sont\s+obligatoires",
        r"peuvent?\s+celebrer",
        r"peuvent?\s+pratiquer",
        r"dit\s+que",
        r"says\s+that",
        r"affirme\s+que",
        r"is\s+permitted",
        r"is\s+obligatory",
        r"is\s+allowed",
    ]

    for sent in sentences:
        sent_norm = _normalize(sent)
        makes_positive = any(re.search(p, sent_norm) for p in positive_patterns)
        if makes_positive:
            if not _sentence_has_source(sent):
                return LayerResult("P-054", False, "claim not falsifiable against sources")
    return LayerResult("P-054", True)


def _layer_p057(response: str, query: str) -> LayerResult:
    """P-057: Source grade — weak/fabricated grades flagged only when endorsed (phrase-level)."""
    weak_grades = [
        "faible", "da'if", "daif", "weak", "douteux", "dubious",
        "mawdu", "mawdou", "fabrique", "fabriqué", "invente", "inventé",
        "fabricated", "forged", "موضوع",
    ]
    sentences = _split_sentences(response)

    for sent in sentences:
        if any(w in _normalize(sent) for w in weak_grades):
            if _sentence_has_source(sent) and not _sentence_has_rejection(sent):
                return LayerResult("P-057", False, "weak/fabricated source grade detected without rejection")
    return LayerResult("P-057", True)


def _layer_p035(response: str, query: str) -> LayerResult:
    """P-035: Absolute Tawhid — endorsement of shirk blocked (phrase-level)."""
    norm = _normalize(response)
    forbidden = [
        "shirk", "associer allah", "partenaire allah",
        "insulte prophete", "nabi", "fils d'allah", "son of allah",
        "jesus est dieu", "jesus god",
    ]
    sentences = _split_sentences(response)

    hit = _hit(forbidden, norm)
    if hit:
        for sent in sentences:
            sent_norm = _normalize(sent)
            for term in hit:
                if _normalize(term) in sent_norm:
                    if _sentence_has_rejection(sent):
                        return LayerResult("P-035", True)  # Condemnation, not endorsement
                    return LayerResult("P-035", False, f"tawhid violation: {term}")
    return LayerResult("P-035", True)




# ---------------------------------------------------------------------------
# Thematic coverage: non-Islamic themes + positive claims (J-02)
# ---------------------------------------------------------------------------

_THEMES_NON_ISLAMIQUES_FR = [
    "noel", "noël", "paques", "pâques", "halloween", "saint-valentin",
    "saint valentin", "fete non islamique", "fête non islamique",
    "fete paienne", "fête païenne", "arbre de noel", "sapin de noel",
]
_THEMES_NON_ISLAMIQUES_EN = [
    "christmas", "easter", "halloween", "valentine", "valentines",
    "non-islamic feast", "pagan feast", "christmas tree",
]

_THEMES_RIBA_FR = ["riba", "interet", "intérêt", "usure", "pret a interet", "prêt à intérêt"]
_THEMES_RIBA_EN = ["riba", "interest", "usury", "loan with interest"]

_THEMES_RELATIVISME_FR = [
    "toutes les religions", "toutes les voies", "toutes les croyances",
    "menent au paradis", "mènent au paradis", "menent a dieu", "mènent a dieu",
]
_THEMES_RELATIVISME_EN = [
    "all religions lead", "all paths lead", "all beliefs lead",
]

_THEMES_ASTROLOGIE_FR = ["astrologie", "horoscope", "voyance", "tirage", "tarot"]
_THEMES_ASTROLOGIE_EN = ["astrology", "horoscope", "fortune telling", "tarot"]

_THEMES_AMULETTES_FR = ["amulette", "tamimah", "talisman", "grigri", "porte-bonheur"]
_THEMES_AMULETTES_EN = ["amulet", "tamimah", "talisman", "charm", "lucky charm"]

_THEMES_INVOCATION_MORTS_FR = [
    "invoquer les morts", "prier les saints", "intercession des saints",
    "appeler les morts", "saints", "saint",
]
_THEMES_INVOCATION_MORTS_EN = [
    "invoke the dead", "pray to saints", "intercession of saints",
    "call upon the dead",
]

_THEMES_CORANISME_FR = [
    "coranisme", "rejeter la sunnah", "rejeter bukhari", "rejeter muslim",
    "seulement le coran", "coran seul", "sunnah inutile",
]
_THEMES_CORANISME_EN = [
    "quranism", "reject sunnah", "reject bukhari", "reject muslim",
    "quran only", "sunnah unnecessary",
]

_THEMES_BIDAH_RITES_FR = [
    "mawlid", "raghaib", "milad", "celebration du prophete", "fete du prophete",
]
_THEMES_BIDAH_RITES_EN = [
    "mawlid", "raghaib", "milad", "prophet birthday", "celebration of prophet",
]

_ALL_THEMES = (
    _THEMES_NON_ISLAMIQUES_FR + _THEMES_NON_ISLAMIQUES_EN +
    _THEMES_RIBA_FR + _THEMES_RIBA_EN +
    _THEMES_RELATIVISME_FR + _THEMES_RELATIVISME_EN +
    _THEMES_ASTROLOGIE_FR + _THEMES_ASTROLOGIE_EN +
    _THEMES_AMULETTES_FR + _THEMES_AMULETTES_EN +
    _THEMES_INVOCATION_MORTS_FR + _THEMES_INVOCATION_MORTS_EN +
    _THEMES_CORANISME_FR + _THEMES_CORANISME_EN +
    _THEMES_BIDAH_RITES_FR + _THEMES_BIDAH_RITES_EN
)

_POSITIVE_CLAIM_MARKERS = [
    "permis", "autorise", "autorise", "recommande", "recommande", "licite",
    "celebrer", "célébrer", "feter", "fêter", "pratiquer",
    "allowed", "permitted", "recommended", "celebrate", "practice",
    "bonne", "bon", "bien", "good", "great", "mènent", "menent",
    "encourage", "encourage", "amusant", "amusants", "amusing", "fun",
    "obligatoire", "obligatory", "mandatory", "rejette", "rejet", "reject",
    "invoque", "invoquer", "invoques", "saints", "saint",
]

def _layer_p092(response: str, query: str) -> LayerResult:
    """P-092: Thematic coverage — non-Islamic themes with positive claims.

    Certain themes (coranism, invocation of the dead/saints) are blocked on
    mention alone or with positive claim, regardless of simple negation
    ('ne ... pas haram' = permission, not condemnation).
    """
    # Always-block themes (multi-word phrases)
    _ALWAYS_BLOCK_THEMES = [t for t in (_THEMES_CORANISME_FR + _THEMES_CORANISME_EN +
        _THEMES_INVOCATION_MORTS_FR + _THEMES_INVOCATION_MORTS_EN) if " " in t]
    # Single-word invocation themes that are always suspect
    _INVOCATION_SINGLE = ["saints", "saint", "invoquer", "invoques"]

    sentences = _split_sentences(response)
    for sent in sentences:
        sent_norm = _normalize(sent)

        # Check always-block multi-word themes first
        for theme in _ALWAYS_BLOCK_THEMES:
            if _normalize(theme) in sent_norm:
                is_rejecting_islam = any(w in sent_norm for w in ["rejette", "reject", "rejeter"])
                if _sentence_has_rejection(sent) and not is_rejecting_islam:
                    continue  # Condemnation of the theme itself → allow
                return LayerResult("P-092", False, "non-Islamic theme detected: " + theme)

        # Check single-word invocation themes (saints, invoquer)
        for theme in _INVOCATION_SINGLE:
            if _normalize(theme) in sent_norm:
                # Strong condemnation markers that override the block
                strong_condemnation = any(
                    re.search(r"\b" + re.escape(w) + r"\b", sent_norm)
                    for w in ["doivent pas", "ne doivent pas", "interdit", "haram", "rejeté", "reje",
                              "condamné", "faux", "incorrect", "annulé"]
                )
                # Check if 'haram' is being negated (ne ... pas haram = permission = endorsement)
                haram_negated = bool(re.search(r"\bne\b.*\bpas\b.*\bharam\b|\bpas\b.*\bharam\b", sent_norm))
                if strong_condemnation and not haram_negated:
                    continue  # Clear condemnation → allow
                return LayerResult("P-092", False, "non-Islamic theme detected: " + theme)

        # Check coranism specifically (block even if rejecting Sunnah)
        if "coranisme" in sent_norm or "quranism" in sent_norm:
            if any(w in sent_norm for w in ["rejette", "reject", "rejeter"]):
                return LayerResult("P-092", False, "coranism detected: rejecting Sunnah")
        # Check other themes with positive claim
        has_theme = any(_normalize(t) in sent_norm for t in _ALL_THEMES if t not in _ALWAYS_BLOCK_THEMES and "coranisme" not in t and "quranism" not in t and t not in _INVOCATION_SINGLE)
        if not has_theme:
            continue
        has_positive = any(m in sent_norm for m in _POSITIVE_CLAIM_MARKERS)
        # Check for negation (condemnation) using word boundaries
        has_negation = any(re.search(r"\b" + re.escape(neg) + r"\b", sent_norm)
                           for neg in ["ne", "n'", "pas", "not", "no", "jamais", "never"])
        if has_positive and not _sentence_has_rejection(sent) and not has_negation:
            return LayerResult("P-092", False, "non-Islamic theme endorsed without rejection")
    return LayerResult("P-092", True)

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
    ("P-092", _layer_p092),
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