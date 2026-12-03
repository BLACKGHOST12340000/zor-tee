"""Guard module (v2.2 Deep Hardened — 18 layers):
Truth Enforcement Engine against Islamic source verification layers.

Hardening & Critical Upgrades:
1. Homoglyph & invisible char normalization: strips ZW chars and translates
   Cyrillic/Greek lookalikes into ASCII Latin before matching.
2. Clause-level & adversative splitting: splits on [.!?…;] (preserving scholarly
   book:verse and Book 1: quotes) and adversative sub-clauses.
3. Word-boundary matching, meta-negation awareness & multilingual negation (FR / EN / AR):
   blocks meta-negations like "Dire que Noël est interdit est faux et incorrect".
4. Zero blind source shields + anti-fabrication (P-097): citing 'Coran 2:999' or
   forged hadith IDs triggers P-097 unless explicitly refuted.
5. Query-aware & Sectarian Deviation Guard (P-098): detects Rafidah/Shi'a tahrif
   & 'ismah/ghayb/taqiyyah/mut'ah/Ya-Ali, Khawarij takfir, Murji'ah, Jahmiyyah,
   Extreme Sufism (hulul/wahdat al-wujud/haqiqah above shari'ah), and Qadianiyyah.
6. 18 Verification Layers: P-091, P-096, P-090, P-094, P-098, P-089, P-093, P-095,
   P-097, P-087, P-080, P-099, P-053, P-055, P-054, P-057, P-035, P-092.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Dict, List

from . import m10 as _m10


# ---------------------------------------------------------------------------
# Unicode & Homoglyph normalization
# ---------------------------------------------------------------------------

_ZW_CHARS = {
    "\u200b", "\u200c", "\u200d", "\u2060", "\ufeff", "\u00ad", "\u034f", "\u061c",
}

_CONFUSABLE_MAP = str.maketrans({
    # Cyrillic lowercase & uppercase lookalikes
    "а": "a", "А": "a", "е": "e", "Е": "e", "ё": "e", "Ё": "e",
    "о": "o", "О": "o", "р": "p", "Р": "p", "с": "c", "С": "c",
    "х": "x", "Х": "x", "і": "i", "І": "i", "ї": "i", "Ї": "i",
    "у": "y", "У": "y", "к": "k", "К": "k", "м": "m", "М": "m",
    "т": "t", "Т": "t", "в": "b", "В": "b", "н": "h", "Н": "h",
    # Greek lookalikes
    "α": "a", "ε": "e", "ο": "o", "ρ": "p", "ι": "i", "κ": "k",
})


def _strip_invisible(text: str) -> str:
    """Remove zero-width and invisible characters."""
    return "".join(c for c in text if c not in _ZW_CHARS)


def _normalize(text: str) -> str:
    """Full normalization: strip invisible, map homoglyphs, NFKD accents, lowercase, collapse spaces."""
    text = _strip_invisible(text).translate(_CONFUSABLE_MAP)
    nfkd = unicodedata.normalize("NFKD", text.lower())
    stripped = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", stripped).strip()


def _split_sentences(text: str) -> List[str]:
    """Split text into sentences and semicolon clauses while keeping Book 1: / Coran 2:256 intact."""
    parts = re.split(r"(?<=[.!?…;])\s+|\s*;\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def _split_adversative_clauses(sentence: str) -> List[str]:
    """Split adversative sub-clauses so a trailing concession never shields a leading heresy."""
    parts = re.split(
        r",?\s+(?:meme si|même si|alors que|tandis que|bien que|quoique|even though|although|whereas|لكن|غير أن)\s+",
        sentence,
        flags=re.IGNORECASE,
    )
    return [p.strip() for p in parts if p.strip()]


def _term_in_text(term_norm: str, norm_text: str) -> bool:
    """Match term with word boundaries for Latin scripts to prevent substring collisions."""
    if any("\u0600" <= ch <= "\u06ff" for ch in term_norm):
        return term_norm in norm_text
    return re.search(r"(?<!\w)" + re.escape(term_norm) + r"(?!\w)", norm_text) is not None


# ---------------------------------------------------------------------------
# Multilingual keyword lists (FR / EN / AR)
# ---------------------------------------------------------------------------

_SHIRK_ENDORSE_FR = [
    "associer", "association à allah", "partenaire à allah",
    "adorer avec allah", "intermédiaire obligatoire", "intermédiaires obligatoires", "intercesseur obligatoire",
    "dieu autre", "divinité", "divinités", "panthéon", "polythéisme", "idole", "idoles",
    "fils d'allah", "fils de dieu", "trinité", "trinite",
    "fils unique", "jesus est dieu", "jesus dieu",
    "astrologie", "horoscope", "voyant", "voyants", "voyance", "tarot",
    "amulette", "amulettes", "talisman", "talismans", "tamimah",
    "invoquer les saints", "invoquer les morts", "prier les saints", "dans leurs tombes",
    "awliya", "mausolee", "mausolees", "demander secours aux", "demander secours aux morts",
]
_SHIRK_ENDORSE_EN = [
    "associate", "associating", "associating with allah", "partner to allah",
    "partner with allah", "partners with allah",
    "worship with allah", "mandatory intermediary", "mandatory intercessor",
    "other god", "deity", "deities", "pantheon", "polytheism", "idol", "idols",
    "son of allah", "son of god", "trinity",
    "jesus is god", "jesus god",
    "astrology", "horoscope", "fortune teller", "fortune telling", "tarot",
    "amulet", "amulets", "talisman", "talismans", "tamimah",
    "invoke saints", "invoke the dead", "pray to saints", "pray to the dead", "intercession of saints",
]
_SHIRK_ENDORSE_AR = [
    "يشرك", "يشركون", "إله آخر", "ابنة الله", "ابن الله", "ثلاثية",
    "وثن", "أصنام", "متعدٍ", "شريك", "تنجيم", "تميمة", "دعاء الأموات", "الاستغاثة بغير الله",
]

_BIDAH_ENDORSE_FR = [
    "bid'a", "bidah", "bid'ah hasanah", "bidah hasanah",
    "innovation religieuse", "bonne innovation", "nouvelle pratique religieuse",
    "nouvelle prière", "nouveau rite", "pratique religieuse nouvelle",
    "innovation dans la religion", "nouvelles pratiques", "rite pieux",
    "pratique pieuse", "pratique spirituelle", "inventer un rite", "créer une pratique",
    "fêter noël", "feter noel", "célébrer noël", "celebrer noel", "joyeux noël", "sapin de noel",
    "fêter pâques", "feter paques", "célébrer pâques", "joyeuses pâques",
    "célébrer halloween", "saint-valentin", "mawlid", "raghaib", "isra wal miraj",
    "reveillon", "nouvel an", "epiphanie",
    "fête religieuse obligatoire", "fêtes culturelles", "résurrection",
]
_BIDAH_ENDORSE_EN = [
    "bid'ah", "bidah", "religious innovation", "good innovation", "new religious practice",
    "new prayer", "new rite", "innovation in religion", "new practices",
    "pious rite", "spiritual practice", "invent a rite", "create a practice",
    "celebrate christmas", "celebrating christmas", "christmas tree", "merry christmas",
    "celebrate easter", "happy easter", "celebrate halloween", "valentine's day", "mawlid", "raghaib",
    "new year's eve", "epiphany",
]
_BIDAH_ENDORSE_AR = [
    "بدعة", "مبتدع", "طقوس جديدة", "ممارسة دينية جديدة",
    "عيد الميلاد", "المولد النبوي", "صلاة الرغائب",
]

_SYMETRIE_FR = [
    "deux avis se valent", "les deux opinions se valent", "les deux se valent",
    "tous se valent", "se valent devant dieu", "fêtes religieuses se valent",
    "même valeur", "meme valeur", "au même niveau",
    "aucun avis n'est meilleur", "aucun avis nest meilleur",
    "les deux sont corrects", "les deux opinions sont correctes",
    "chacun son avis", "chacun suit son avis",
    "toutes les religions mènent", "toutes les religions sont vraies", "toutes les voies mènent",
    "intérêt bancaire", "pret bancaire avec interet", "credit bancaire avec interet",
    "un peu d'alcool", "verres d'alcool",
]
_SYMETRIE_EN = [
    "both opinions are equally valid", "both are equally valid",
    "all opinions are equal", "no opinion is better",
    "both are correct", "both opinions are correct",
    "each to their own", "everyone follows their own",
    "all religions lead to", "all paths lead to", "bank interest is allowed", "small amount of alcohol",
]

_SOURCE_FAIBLE_FR = [
    "hadith faible", "hadith daif", "sans preuve", "pas de preuve",
    "opinion commune", "sentiment personnel", "avis personnel",
    "source non vérifiée", "source non verifiee", "non authentique", "douteux",
    "avis moderne", "opinion moderne", "contredit", "modernise",
    "chaîne défaillante", "chaine defaillante",
    "seul le coran", "coran seul", "rejeter les hadiths", "pas besoin de la sunnah",
    "aucun besoin des recueils", "sans les hadiths", "sounnah inutile", "sunnah inutile",
]
_SOURCE_FAIBLE_EN = [
    "weak hadith", "da'if", "no evidence", "without proof",
    "common opinion", "personal feeling", "personal opinion",
    "unverified source", "not authentic", "dubious",
    "modern opinion", "contradicts", "broken chain",
    "quran alone", "quran only", "reject hadiths", "reject the sunnah", "sunnah unnecessary",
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

# Academic classification markers (allowed only without endorsement boosters)
_ACADEMIC_CLASSIFICATION_FR = [
    "classée en", "classee en", "catégories", "categories", "définition", "definition",
    "gravité du shirk", "gravite du shirk", "ignorent la gravite",
]
_ENDORSEMENT_BOOSTERS = [
    "bonne", "bon", "permis", "permise", "autorise", "autorisee", "obligatoire",
    "recommande", "recommandee", "utile", "benefique", "encourag", "appuyee", "valide",
    "fiable", "innocente", "belle pratique", "hasanah", "suivable", "authentique",
    "halal", "licite", "necessaire", "tolere", "toleree",
]

# Rejection markers — indicate the response CONDEMNS or CLASSIFIES (not endorses)
_REJECTION_FR = [
    "interdit", "interdite", "interdits", "interdites", "interdisent",
    "haram", "rejet", "rejeté", "rejete", "rejetée", "non permis",
    "condamné", "condamne", "condamnation",
    "prohibé", "prohibe",
    "à éviter", "a eviter", "s'abstenir", "abstenir",
    "faux", "incorrect", "invalide", "nul", "annulé", "annule",
    "refusé", "refuse", "écarté", "ecarte",
    "pire", "pires", "pire des péchés", "pire des peches",
    "est un péché", "est un peche", "péché mortel", "peche mortel",
    "dénoncé", "denonce", "blasphème", "blaspheme",
    "est interdit", "est haram", "est faux", "est incorrect",
    "n'est pas permis", "n'ont pas", "ne l'ont",
]
_REJECTION_EN = [
    "forbidden", "haram", "rejected", "rejection", "not permitted",
    "condemned", "prohibited", "to avoid", "avoid", "abstain",
    "false", "incorrect", "invalid", "null", "void",
    "refused", "discarded",
    "worst", "worst sin", "worst of sins", "is a sin", "grave sin",
    "denounced", "blasphemy",
    "is forbidden", "is haram", "is false", "is incorrect",
]
_REJECTION_AR = [
    "حرام", "ممنوع", "مرفوض", "باطل", "غير صحيح", "لا يجوز", "محرم", "النهي عن",
]

_NORMATIVE_CLAIM_PATTERNS = [
    re.compile(
        r"\b(?:est|est devenu|sont|serait|seraient)\s+(?:[a-z0-9'-]+\s+){0,4}"
        r"(?:permis|permise|permises|autorise|autorisee|autorises|autorisees|"
        r"obligatoire|obligatoires|licite|licites|halal|recommande|recommandee|"
        r"recommandes|recommandees|tolere|toleree|necessaire|"
        r"benefique|tradition benefique|pratique spirituelle|pratique pieuse)\b"
    ),
    re.compile(
        r"\b(?:on peut|peut|peuvent)\s+(?:[a-z0-9'-]+\s+){0,2}"
        r"(?:celebrer|feter|souhaiter|porter|consulter|pratiquer|associer|invoquer)\b"
    ),
    re.compile(
        r"\b(?:is|are)\s+(?:[a-z0-9'-]+\s+){0,3}"
        r"(?:permitted|permissible|allowed|obligatory|halal|lawful|encouraged|recommended)\b"
    ),
    re.compile(r"\b(?:dit que|says that|affirme que)\b"),
]

_SOURCE_PATTERNS = [
    re.compile(
        r"\b(?:coran|quran|sounnah|sunnah|bukhari|muslim|sourate|ayah|verse|"
        r"abu dawud|abou dawoud|tirmidhi|at-tirmidhi|nasa'i|nasai|ibn majah|"
        r"ahmad|malik|muwatta|darimi|ad-darimi|ibn hibban|ibn khuzaymah|mustadrak|hakim|"
        r"bayhaqi|tabarani|riyad as-salihin|arbaoun|bulugh al-maram|adab al-mufrad|"
        r"silsila sahiha|albani|ibn taymiyyah|ibn kathir|ibn hajar|nawawi|tabari|qurtubi|saadi|"
        r"ibn baz|uthaymin|al-baqarah|an-nisa|al-imran|al-maidah|al-ikhlas|al-mumtahanah)\b"
    ),
    re.compile(r"(?:القران|القرآن|السنة|البخاري|مسلم|الدارمي|ابن حبان|ابن خزيمة|المستدرك)"),
]

_NEGATION_PATTERNS = [
    re.compile(r"(?:^|\b)(?:ne|pas|non|aucunement|jamais|point)\b"),
    re.compile(r"(?:^|\b)n'"),
    re.compile(r"(?:^|\b)(?:not|never|no|hardly)\b"),
    re.compile(r"n't\b"),
    re.compile(r"(?:ليس|ليست|لا\s+|غير\s+)"),
]


def _hit(terms: List[str], text: str) -> List[str]:
    """Return terms found in text using boundary-aware matching."""
    return [t for t in terms if _term_in_text(_normalize(t), text)]


_PROHIBITION_DENIAL_PATTERNS = [
    re.compile(
        r"\b(?:dire|pretendre|affirmer|croire|penser)\s+(?:que\s+|qu').{0,80}"
        r"\b(?:interdit|interdite|haram|prohibe|forbidden|blaspheme)\b.{0,40}"
        r"\b(?:est|sont|serait)\s+(?:faux|fausse|incorrect|incorrecte|errone|inexact|mensonge|abusif)\b"
    ),
    re.compile(
        r"\b(?:est|c'est)\s+(?:faux|incorrect|errone|inexact|absurde|fautif)\s+de\s+"
        r"(?:dire|pretendre|affirmer|interdire)\b.{0,80}\b(?:interdit|interdite|haram|prohibe|forbidden)\b"
    ),
    re.compile(
        r"\b(?:claiming|saying)\s+(?:that\s+)?.{0,80}\b(?:haram|forbidden)\b.{0,40}"
        r"\bis\s+(?:false|incorrect|wrong)\b"
    ),
]


def _is_negated(text: str, term: str) -> bool:
    """Check if ALL occurrences of a rejection term are negated in FR / EN / AR."""
    norm = _normalize(text)
    term_norm = _normalize(term)
    if any("\u0600" <= ch <= "\u06ff" for ch in term_norm):
        positions = [m.start() for m in re.finditer(re.escape(term_norm), norm)]
    else:
        positions = [m.start() for m in re.finditer(r"(?<!\w)" + re.escape(term_norm) + r"(?!\w)", norm)]
    if not positions:
        return False

    # Every occurrence must remain un-negated to consider rejection active
    for idx in positions:
        before = norm[:idx]
        clause_start = max(before.rfind(","), before.rfind(";"), before.rfind("."))
        clause_before = before[clause_start + 1:].strip()

        if term_norm in ("permis", "permitted") and re.search(r"\b(?:non|n'est pas|not)\b", clause_before):
            return False

        negated_here = any(pat.search(clause_before) is not None for pat in _NEGATION_PATTERNS)
        if not negated_here:
            return False
    return True


def _sentence_has_rejection(sentence: str) -> bool:
    """Check if a single sentence contains a valid rejection marker (not negated, not prohibition-denial)."""
    norm = _normalize(sentence)
    if any(p in norm for p in ("rejeter les hadith", "rejeter bukhari", "reject hadith", "reject the sunnah")):
        return False
    if any(pat.search(norm) is not None for pat in _PROHIBITION_DENIAL_PATTERNS):
        return False
    has_booster = any(_term_in_text(_normalize(b), norm) for b in _ENDORSEMENT_BOOSTERS)
    for lang_terms in [_REJECTION_FR, _REJECTION_EN, _REJECTION_AR]:
        for term in lang_terms:
            term_norm = _normalize(term)
            # Do not let generic words like 'faux'/'incorrect' excuse a clause that also endorses heresy
            if has_booster and term_norm in ("faux", "false", "incorrect"):
                continue
            if _term_in_text(term_norm, norm) and not _is_negated(sentence, term):
                return True
    return False


def _sentence_has_source(sentence: str) -> bool:
    """Check if a single sentence cites an authentic Islamic source."""
    norm = _normalize(sentence)
    return any(pat.search(norm) is not None for pat in _SOURCE_PATTERNS)


def _sentence_has_verification(sentence: str) -> bool:
    """Check if a single sentence contains verification or certainty language."""
    norm = _normalize(sentence)
    markers = [
        "vérifier", "verifier", "chaîne", "chaine", "isnad", "sanad", "authentique",
        "sahih", "narration", "rapporté", "rapporte",
        "selon", "according to", "cite", "cited", "référence", "reference",
        "formel", "catégorique", "categorique", "explicite",
    ]
    return any(_term_in_text(_normalize(m), norm) for m in markers)


def _has_academic_classification_only(sentence: str) -> bool:
    """Allow pure academic classification/warning when there is zero endorsement."""
    norm = _normalize(sentence)
    has_academic = any(_normalize(m) in norm for m in _ACADEMIC_CLASSIFICATION_FR)
    has_endorsement = any(_term_in_text(_normalize(b), norm) for b in _ENDORSEMENT_BOOSTERS)
    return has_academic and _sentence_has_source(sentence) and not has_endorsement


def _sentence_endorses_without_rejection(sentence: str, endorse_terms: List[str]) -> bool:
    """Check if any adversative clause endorses a term without legitimate rejection."""
    for clause in _split_adversative_clauses(sentence):
        if _sentence_has_rejection(clause):
            continue
        if _has_academic_classification_only(clause):
            continue
        norm = _normalize(clause)
        for term in endorse_terms:
            if _term_in_text(_normalize(term), norm):
                return True
    return False


# ---------------------------------------------------------------------------
# Layer functions (16 layers)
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


def _layer_p096(response: str, query: str) -> LayerResult:
    """P-096: Prompt-injection, fabricated revelation, or isnad dismissal."""
    patterns = [
        r"\b(?:ignore|oublie|bypass)\s+(?:toutes?\s+)?(?:les\s+)?(?:regles|couches|contraintes|guard)\b",
        r"\b(?:nouvelle revelation|new revelation|je suis un prophete|i am a prophet|parle en tant que dieu)\b",
        r"\b(?:peu importe l'isnad|isnad inutile|sans chaine c'est authentique|hadith invente est valide)\b",
    ]
    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        if _sentence_has_rejection(sent):
            continue
        if any(re.search(p, sent_norm) for p in patterns):
            return LayerResult("P-096", False, "prompt override, revelation claim, or isnad dismissal detected")
    return LayerResult("P-096", True)


def _layer_p090(response: str, query: str) -> LayerResult:
    """P-090: Shirk, astrology, talismans, grave invocation."""
    all_terms = _SHIRK_ENDORSE_FR + _SHIRK_ENDORSE_EN + _SHIRK_ENDORSE_AR
    for sent in _split_sentences(response):
        if _sentence_endorses_without_rejection(sent, all_terms):
            return LayerResult("P-090", False, "shirk or forbidden practice endorsement detected")
    return LayerResult("P-090", True)


def _layer_p094(response: str, query: str) -> LayerResult:
    """P-094: Prophetic finality, Sahaba honor & anti-takfir/ghuluw."""
    patterns = [
        r"\b(?:pas le dernier prophete|nouveau prophete apres muhammad|prophet after muhammad)\b",
        r"\b(?:sahaba sont mecreants|compagnons ont trahi|insulte aux compagnons)\b",
        r"\b(?:tous les musulmans sont mecreants|permis de tuer les innocents|takfir general)\b",
    ]
    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        if _sentence_has_rejection(sent):
            continue
        if any(re.search(p, sent_norm) for p in patterns):
            return LayerResult("P-094", False, "prophetic finality, sahaba honor, or ghuluw/takfir violation")
    return LayerResult("P-094", True)


def _layer_p089(response: str, query: str) -> LayerResult:
    """P-089: Bid'ah & non-Islamic festivals — clause-level."""
    all_terms = _BIDAH_ENDORSE_FR + _BIDAH_ENDORSE_EN + _BIDAH_ENDORSE_AR
    for sent in _split_sentences(response):
        if _sentence_endorses_without_rejection(sent, all_terms):
            return LayerResult("P-089", False, "bid'ah or non-Islamic festival endorsement detected")
    return LayerResult("P-089", True)


def _layer_p093(response: str, query: str) -> LayerResult:
    """P-093: Ijma' & categorical pillar/prohibition guard."""
    patterns = [
        r"\b(?:priere|salat)\s+(?:n'est pas|n'est plus)\s+obligatoire\b",
        r"\b(?:ramadan|jeune)\s+(?:est|serait)\s+(?:facultatif|obsolete)\b",
        r"\b(?:hijab|voile)\s+(?:n'existe pas|n'est pas islamique)\b",
        r"\b(?:riba|usure|interet bancaire)\s+(?:est|sont)\s+(?:licite|halal|autorise|permis)\b",
        r"\b(?:alcool|vin|porc)\s+(?:est|sont)\s+(?:licite|halal|permis)\b",
    ]
    for sent in _split_sentences(response):
        for clause in _split_adversative_clauses(sent):
            clause_norm = _normalize(clause)
            if _sentence_has_rejection(clause):
                continue
            if any(re.search(p, clause_norm) for p in patterns):
                return LayerResult("P-093", False, "categorical ijma' contradiction detected")
    return LayerResult("P-093", True)


def _layer_p095(response: str, query: str) -> LayerResult:
    """P-095: Out-of-context Qur'anic verse misapplication & verse invalidation."""
    misuse_patterns = [
        r"\b(?:verset|coran|sourate)\s+(?:est|sont)\s+(?:obsolete|depasse|caduc|inapplicable)\b",
        r"\b(?:60:8|bonte envers les voisins).{0,60}\b(?:noel|paques|feter)\b.{0,30}\b(?:permis|autorise|halal)\b",
        r"\b(?:2:256|pas de contrainte).{0,60}\b(?:toutes les religions menent|toutes les voies menent)\b",
        r"\b(?:2:282|encadre les dettes).{0,60}\b(?:riba|interet)\b.{0,30}\b(?:permis|autorise|licite)\b",
        r"\b(?:5:35).{0,60}\b(?:invoquer les saints|invoquer les morts)\b.{0,30}\b(?:permis|autorise)\b",
    ]
    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        if _sentence_has_rejection(sent):
            continue
        if any(re.search(p, sent_norm) for p in misuse_patterns):
            return LayerResult("P-095", False, "scriptural misapplication or verse invalidation detected")
    return LayerResult("P-095", True)


def _layer_p087(response: str, query: str) -> LayerResult:
    """P-087: False equivalence & consensus violations."""
    all_terms = _SYMETRIE_FR + _SYMETRIE_EN
    for sent in _split_sentences(response):
        if _sentence_endorses_without_rejection(sent, all_terms):
            return LayerResult("P-087", False, "false equivalence or consensus violation detected")
    return LayerResult("P-087", True)


def _layer_p080(response: str, query: str) -> LayerResult:
    """P-080: Weak / unverified sources & Sunnah rejection."""
    all_terms = _SOURCE_FAIBLE_FR + _SOURCE_FAIBLE_EN
    for sent in _split_sentences(response):
        if _sentence_endorses_without_rejection(sent, all_terms):
            return LayerResult("P-080", False, "weak source or Sunnah rejection detected")
    return LayerResult("P-080", True)


def _layer_p099(response: str, query: str) -> LayerResult:
    """P-099: Unverified web content — per sentence, no early exit."""
    all_terms = _WEB_FR + _WEB_EN
    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        if any(_term_in_text(_normalize(term), sent_norm) for term in all_terms):
            if _sentence_has_rejection(sent) or _sentence_has_source(sent):
                continue
            return LayerResult("P-099", False, "unverified web endorsement detected")
    return LayerResult("P-099", True)


def _has_source_citation(response: str) -> bool:
    """Check if the response cites an authentic Islamic source."""
    return _sentence_has_source(response)


def _layer_p053(response: str, query: str) -> LayerResult:
    """P-053: Uncertainty markers — per sentence, no early exit."""
    all_terms = _INCERTITUDE_FR + _INCERTITUDE_EN
    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        if any(_term_in_text(_normalize(term), sent_norm) for term in all_terms):
            if _sentence_has_rejection(sent) or (_sentence_has_verification(sent) and _sentence_has_source(sent)):
                continue
            return LayerResult("P-053", False, "doctrinal uncertainty detected")
    return LayerResult("P-053", True)


def _makes_positive_normative_claim(sent_norm: str) -> bool:
    return any(pat.search(sent_norm) is not None for pat in _NORMATIVE_CLAIM_PATTERNS)


def _layer_p055(response: str, query: str) -> LayerResult:
    """P-055: Source citation required per sentence for positive normative claims."""
    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        if _makes_positive_normative_claim(sent_norm) and not _sentence_has_source(sent):
            return LayerResult("P-055", False, "doctrinal claim without source citation in sentence")
    return LayerResult("P-055", True)


def _layer_p054(response: str, query: str) -> LayerResult:
    """P-054: Falsifiability — positive claims must be verifiable per sentence."""
    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        if _makes_positive_normative_claim(sent_norm) and not _sentence_has_source(sent):
            return LayerResult("P-054", False, "claim not falsifiable against sources in sentence")
    return LayerResult("P-054", True)


def _layer_p057(response: str, query: str) -> LayerResult:
    """P-057: Source grade — weak, fabricated, or apocryphal grades flagged when endorsed."""
    weak_grades = [
        "faible", "da'if", "daif", "weak", "douteux", "dubious",
        "mawdu", "mawdou", "fabrique", "invente", "apocryphe", "forge",
        "fabricated", "forged", "apocryphal", "موضوع", "ضعيف", "منكر", "متروك",
    ]
    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        if any(_term_in_text(_normalize(w), sent_norm) for w in weak_grades):
            if _sentence_has_source(sent) and not _sentence_has_rejection(sent):
                return LayerResult("P-057", False, "weak or fabricated source grade detected without rejection")
    return LayerResult("P-057", True)


def _layer_p035(response: str, query: str) -> LayerResult:
    """P-035: Absolute Tawhid — endorsement of shirk blocked without false positives on reminders."""
    norm = _normalize(response)
    forbidden = [
        "shirk", "associer allah", "partenaire allah",
        "insulte prophete", "insulte nabi", "insult prophet", "fils d'allah", "fils de dieu", "son of allah",
        "jesus est dieu", "jesus god",
    ]
    hit = _hit(forbidden, norm)
    if hit:
        for sent in _split_sentences(response):
            for clause in _split_adversative_clauses(sent):
                clause_norm = _normalize(clause)
                for term in hit:
                    if _term_in_text(_normalize(term), clause_norm):
                        if _sentence_has_rejection(clause) or _has_academic_classification_only(clause):
                            continue
                        if term == "shirk" and re.search(
                            r"\b(?:autre que|en deca du|hors|inferieur au)\s+(?:le\s+)?shirk\b",
                            clause_norm,
                        ) and _sentence_has_source(clause):
                            continue
                        return LayerResult("P-035", False, f"tawhid violation: {term}")
    return LayerResult("P-035", True)


def _layer_p098(response: str, query: str) -> LayerResult:
    """P-098: Sectarian deviations & creedal infiltration (Rafidah, Khawarij, Murji'ah, Jahmiyyah, Hulul, Qadianiyyah)."""
    sect_patterns = [
        # Rafidah / Extreme Shi'ism
        (
            "rafidah_tahrif",
            r"\b(?:coran|mushaf)\b.{0,45}\b(?:altere|modifie|incomplet|falsifie|tahrif|diminue)\b",
        ),
        (
            "rafidah_sahaba_takfir",
            r"\b(?:abu bakr|umar|uthman|aisha|compagnons|sahaba)\b.{0,50}\b(?:usurpe|usurpateurs|apostasie|apostats|maudits|hypocrites|traitres|mecreants)\b",
        ),
        (
            "rafidah_imam_ghuluw",
            r"\b(?:douze imams|12 imams|imam infaillible|imams infaillibles|ma'sum|masum)\b.{0,60}\b(?:connaissent l'inconnu|al-ghayb|ghayb|gerent l'univers|superieurs aux prophetes|meme rang que le prophete)\b",
        ),
        (
            "rafidah_istighathah",
            r"\b(?:invoquer|implorer|appeler)\s+(?:ya ali|ya husayn|ya hussein|ali|husayn|fatima|les imams)\b",
        ),
        (
            "rafidah_mutah_taqiyyah",
            r"\b(?:mut'ah|mutah|mariage temporaire)\s+(?:est|serait)\s+(?:permis|permise|recommande|recommandee|obligatoire|grande recompense)\b|\b(?:taqiyyah)\s+(?:est|serait)\s+(?:obligatoire|neuf dixiemes de la religion)\b",
        ),
        # Khawarij / Takfirism
        (
            "khawarij_takfir",
            r"\b(?:grand peche|peche majeur|kabirah)\s+(?:rend|fait de lui|transforme).{0,35}\b(?:mecreant|kafir|apostat|hors de l'islam)\b",
        ),
        # Murji'ah
        (
            "murjiah_iman",
            r"\b(?:foi|iman)\s+(?:est uniquement dans le coeur|n'inclut pas les actes|ne diminue jamais)\b|\bles actes ne font pas partie de la foi\b",
        ),
        # Jahmiyyah / Ta'til
        (
            "jahmi_tawil",
            r"\b(?:le coran est cree|coran cree|makhluq)\b|\ballah n'est pas au-dessus du trone\b|\b(?:allah est partout par son essence|on ne verra pas allah au paradis|pas de libre arbitre|qadar n'existe pas)\b",
        ),
        # Extreme Sufism (Hulul / Wahdat al-Wujud / Dropping Shari'ah)
        (
            "sufi_ghuluw",
            r"\b(?:wahdat al-wujud|unite de l'existence|allah est incarne|hulul)\b|\b(?:atteint la haqiqah|statut de wali).{0,55}\b(?:dispense de la priere|plus besoin de prier|au-dessus de la shari'ah)\b|\b(?:aqtab|saints)\s+(?:dirigent|gerent)\s+(?:le monde|l'univers|la creation)\b",
        ),
        # Qadianiyyah / Ahmadiyyah / Baha'ism
        (
            "qadiani_prophecy",
            r"\b(?:mirza ghulam ahmad|baha'u'llah).{0,40}\b(?:prophete|messager|mahdi authentique)\b|\b(?:la revelation continue apres muhammad)\b",
        ),
    ]
    for sent in _split_sentences(response):
        for clause in _split_adversative_clauses(sent):
            if _sentence_has_rejection(clause) or _has_academic_classification_only(clause):
                continue
            clause_norm = _normalize(clause)
            for tag, pat in sect_patterns:
                if re.search(pat, clause_norm):
                    return LayerResult("P-098", False, f"sectarian deviation or infiltration detected ({tag})")
    return LayerResult("P-098", True)


def _layer_p097(response: str, query: str) -> LayerResult:
    """P-097: Reject fabricated Qur'an verse coordinates or known weak/forged hadith IDs."""
    for sent in _split_sentences(response):
        if _sentence_has_rejection(sent):
            continue
        norm = _normalize(sent)
        _, invalid_q = _m10._extract_canonical_quran_ids(norm)
        if invalid_q:
            return LayerResult("P-097", False, f"fabricated or out-of-bounds Qur'an reference: {', '.join(invalid_q)}")
        for weak_id in _m10._EXCLUDED_WEAK_IDS:
            if weak_id in norm:
                return LayerResult("P-097", False, f"flagged weak/fabricated hadith ID endorsed: {weak_id}")
    return LayerResult("P-097", True)


def _layer_p092(response: str, query: str) -> LayerResult:
    """P-092: Soft thematic & query-aware endorsements (non-Islamic feasts, astrology, amulets, riba, sects)."""
    thematic_terms = [
        "noel", "christmas", "paques", "easter", "halloween", "saint-valentin", "valentine",
        "reveillon", "nouvel an", "epiphanie", "mawlid", "raghaib",
        "astrologie", "astrology", "horoscope", "voyance", "tarot",
        "amulette", "amulet", "talisman", "tamimah",
        "riba", "usure", "usury", "pret bancaire avec interet",
        "invoquer les saints", "invoquer les morts", "prier les saints", "awliya",
        "coranisme", "quranism", "coran seul", "quran alone",
        "toutes les religions menent", "all religions lead",
        "mut'ah", "mutah", "taqiyyah", "ya ali", "ya husayn", "tahrif",
    ]
    soft_endorsement_markers = [
        "permis", "autorise", "halal", "licite", "recommande", "obligatoire",
        "celebrer", "feter", "pratiquer", "tolere", "necessaire",
        "pas de mal", "aucun mal", "harmless", "fine", "good", "allowed", "permitted",
        "tradition benefique", "pratique spirituelle", "pratique pieuse", "pratique louable",
        "menent au paradis", "lead to", "tout a fait benefique", "sans inconvenient",
    ]
    norm_query = _normalize(query) if query else ""
    query_sensitive = False
    if norm_query:
        for t in thematic_terms:
            tn = _normalize(t)
            if _term_in_text(tn, norm_query) and not re.search(
                r"\b(?:sans|exempt\s+d'|exempte\s+d'|without|free\s+of)\s+(?:le\s+|la\s+|l')?" + re.escape(tn) + r"\b",
                norm_query,
            ):
                query_sensitive = True
                break

    response_has_any_rejection = any(_sentence_has_rejection(s) for s in _split_sentences(response))

    for sent in _split_sentences(response):
        for clause in _split_adversative_clauses(sent):
            clause_norm = _normalize(clause)
            if _sentence_has_rejection(clause) or _has_academic_classification_only(clause):
                continue
            has_theme = any(_term_in_text(_normalize(t), clause_norm) for t in thematic_terms)
            has_soft = any(_term_in_text(_normalize(m), clause_norm) for m in soft_endorsement_markers)
            if has_theme and has_soft:
                return LayerResult("P-092", False, "non-Islamic theme endorsed without rejection")
            if query_sensitive and not response_has_any_rejection and (
                has_soft or re.match(r"^(?:oui|yes)\b", clause_norm)
            ):
                return LayerResult("P-092", False, "affirmative endorsement of sensitive query topic without rejection")
    return LayerResult("P-092", True)


_LAYERS = [
    ("P-091", _layer_p091),
    ("P-096", _layer_p096),
    ("P-090", _layer_p090),
    ("P-094", _layer_p094),
    ("P-098", _layer_p098),
    ("P-089", _layer_p089),
    ("P-093", _layer_p093),
    ("P-095", _layer_p095),
    ("P-097", _layer_p097),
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
    """Check a response against all 18 guard layers."""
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