"""Guard module (v2.3 Deep Hardened — 18 layers + attribution-aware clause engine):
Truth Enforcement Engine against Islamic source verification layers.

v2.3 hardening (from a 400-case regression campaign: 135 FN / 48 FP in v2.2):
1. Adversative splitting now covers 'mais', 'but', 'however', 'toutefois', 'cependant',
   'néanmoins', 'pourtant', 'en revanche', 'yet'... — "X est interdit, mais Y est
   recommandé" no longer passes as a single rejection-clause.
2. Rejection shield extended with distancing phrases ("sans participer au rite",
   "en évitant tout élément rituel", "conteste"...) so warnings are not endorsements.
3. P-092: themes expanded (sapin, messe, casino, alcool, suicide, talaq, crypto...),
   soft-markers expanded (acquiescements "bien sur/tout a fait/sans probleme", advisory
   verbs "participez/priez/epousez"...) and affirmative openings beyond "oui/yes".
4. P-055/P-054: scholarly attribution ("selon la majorité des savants", "à condition
   de...") no longer requires inline citations unless a sensitive theme is untouched
   by distancing language — cuts the dominant false-positive class.
5. P-089: bare nouns ("mawlid", "nouvel an", "résurrection"...) removed from endorsement
   lists — bare mentions are not endorsements; explicit forms kept.
6. P-080: bare "contredit"/"contradicts" replaced by contextual Sunnah-rejection phrases.
7. P-098: tahrif/EN coverage, imam ghuluw variants ("gouvernent l'univers", "connaissent
   l'invisible"), mahdi occultation, imam legislation, civil-target takfir, reversed
   apostat-killing, taqiyyah lying, jahmi "dieu est partout".
8. P-090/P-087: divination/gambling/incarnation synonyms; "même dieu", creed-adoption,
   redemption theology added to false-equivalence.
9. P-035: negated mentions ("ne fait pas de shirk") no longer flagged.
10. P-093/P-095/P-096: selling alcohol as a métier, "nourriture de mécréant impure",
    triple talaq by SMS, women stripped of rights, "parts coraniques obsolètes",
    fabricated certifications ("certifiées halal par Dieu").

Original v2.2 hardening:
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

import os
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from . import m10 as _m10
from ._textnorm import (
    compact as _compact,
    ensure_str as _ensure_str,
    normalize as _normalize_shared,
    strip_invisible as _strip_invisible_shared,
    term_in_compact as _term_in_compact_shared,
)


# ---------------------------------------------------------------------------
# Unicode & Homoglyph normalization
# ---------------------------------------------------------------------------
# v10.6 (audit C-02/F-02): tables partagées dans _textnorm (liste élargie de
# caractères invisibles + confusables cyrillique/grec unifiés avec m10).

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
    """Remove zero-width and invisible characters (compat alias)."""
    from ._textnorm import strip_invisible
    return strip_invisible(text)


def _split_adversative_clauses(sentence: str) -> List[str]:
    """Split adversative sub-clauses so a trailing concession never shields a leading heresy.

    v2.3: adds the common adversatives missing in v2.2 ('mais', 'but', 'however',
    'toutefois', 'cependant', 'neanmoins', 'pourtant', 'en revanche', 'yet'...)
    which previously let "X est interdit, mais Y est recommande" pass as one clause.
    """
    parts = re.split(
        r"[,;:]?\s+(?:meme si|même si|alors que|tandis que|bien que|quoique|even though|although|whereas|لكن|غير أن"
        r"|mais|but|toutefois|cependant|neanmoins|néanmoins|pourtant|en revanche|however|yet"
        r"|quand meme|quand même|tout de meme|tout de même|malgré que|while"
        r"|en realite|en réalité|en verite|en vérité|en fait|in fact|actually)[,;:]?\s+",
        sentence,
        flags=re.IGNORECASE,
    )
    return [p.strip() for p in parts if p.strip()]


def _split_sentences(text: str) -> List[str]:
    """Split text into sentences and semicolon/newline clauses while keeping Book 1: / Coran 2:256 intact."""
    parts = re.split(
        r"(?<=[.!?…;])\s+"
        r"|(?<=[^\W\d_][.!?…;])(?=[^\W\d_]{2})"
        r"|\s*;\s+|\n+",
        text.strip(),
    )
    return [p.strip() for p in parts if p.strip()]


_PREDICATE_HINT_RE = re.compile(r"\b(?:est|sont|serait|etait|is|are|was|were|interdit|interdite|interdits|haram|permis|forbidden|allowed|peut|doit|faut|connaissent|connait|a|ont|vaut|rend)\b")

def _split_subclauses(clause: str) -> List[str]:
    """Split a clause on (: / newline) and on (, / et / and / donc) when the left part has its own predicate."""
    rough = re.split(r"(?:\s*[:/]\s+|\n+)", clause)
    out: List[str] = []
    for seg in rough:
        seg = seg.strip()
        if not seg:
            continue
        pieces = re.split(r"(?:\s*,\s+|\s+(?:et|and|donc|then)\s+)", seg, flags=re.IGNORECASE)
        buf = pieces[0]
        buf_has_pred = bool(_PREDICATE_HINT_RE.search(_normalize(pieces[0])))
        for nxt in pieces[1:]:
            nxt_has_pred = bool(_PREDICATE_HINT_RE.search(_normalize(nxt)))
            if buf_has_pred:
                if buf.strip():
                    out.append(buf.strip())
                buf = nxt
                buf_has_pred = nxt_has_pred
            else:
                buf = buf + ", " + nxt
                buf_has_pred = buf_has_pred or nxt_has_pred
        if buf.strip():
            out.append(buf.strip())
    return out


_TERM_PATTERN_CACHE: Dict[str, object] = {}
_TERM_IS_AR_CACHE: Dict[str, bool] = {}
_NORM_CACHE: Dict[str, str] = {}
_NORM_CACHE_MAX = 65536


def _normalize(text: str) -> str:
    """Full normalization (v10.6: délègue à _textnorm — tables unifiées) avec cache."""
    cached = _NORM_CACHE.get(text)
    if cached is not None:
        return cached
    norm = _normalize_shared(text)
    if len(_NORM_CACHE) >= _NORM_CACHE_MAX:
        _NORM_CACHE.clear()
    _NORM_CACHE[text] = norm
    return norm


def _term_pattern(term_norm: str):
    """Compiled boundary pattern for a normalized term (compiled once, cached forever)."""
    pat = _TERM_PATTERN_CACHE.get(term_norm)
    if pat is None:
        pat = re.compile(r"(?<!\w)" + re.escape(term_norm) + r"(?!\w)")
        _TERM_PATTERN_CACHE[term_norm] = pat
    return pat


_EVASION_CACHE: Dict[str, bool] = {}


def _evasion_suspected(norm_text: str) -> bool:
    """v10.6 (audit C-02): True when the text shows intra-word spacing/separator evasion.

    "v o y a n c e" / "v-o-y-a-n-c-e" / "v,o,y,a,n,c,e" / "m a y s i r" —
    detected via runs of single letters separated by spaces, dashes or general
    punctuation. Cached per normalized text so the expensive compact matching
    only runs on genuinely evasive input.
    """
    v = _EVASION_CACHE.get(norm_text)
    if v is not None:
        return v
    v = (
        bool(re.search(r"(?:(?<![a-z])[a-z](?![a-z])[\s\-_/~+|=@#$%&,;:.\u2026]+){3,}", norm_text))
        or bool(re.search(r"(?<![a-z])[a-z][\-_/~+|=@#$%,;:.][a-z][\-_/~+|=@#$%,;:.][a-z][\-_/~+|=@#$%,;:.][a-z]", norm_text))
        or bool(re.search(r"(?:\b[a-z]{1,2}\b[\s]+){5,}", norm_text))
        or len(re.findall(r"(?<![a-z])[a-z](?![a-z])", norm_text)) >= 3
        or bool(re.search(r"(?<![a-z])[a-z]\s+[a-z\u00e9\u00e8\u00e0\u00e7]{4,}", norm_text))
    )
    if len(_EVASION_CACHE) >= _NORM_CACHE_MAX:
        _EVASION_CACHE.clear()
    _EVASION_CACHE[norm_text] = v
    return v


_COMPACT_TOKEN_SUFFIXES = frozenset({
    "", "s", "e", "es", "er", "ee", "ees", "ie", "ies", "ique", "iques", "ite", "ites",
})


def _term_in_compact(term_norm: str, norm_text: str) -> bool:
    """v10.6 (audit C-02): délègue à _textnorm.term_in_compact (token-aware)."""
    return _term_in_compact_shared(term_norm, norm_text, suffixes=_COMPACT_TOKEN_SUFFIXES)


def _term_in_text(term_norm: str, norm_text: str) -> bool:
    """Match term with word boundaries for Latin scripts to prevent substring collisions.

    v10.6 (audit M-04): substring fast-path first (much cheaper than regex).
    v10.6 (audit C-02): on evasive input, fall back to the de-spaced variant so
    "v o y a n c e" / "v-o-y-a-n-c-e" can no longer dodge sensitive-term matching.
    """
    is_ar = _TERM_IS_AR_CACHE.get(term_norm)
    if is_ar is None:
        is_ar = any("\u0600" <= ch <= "\u06ff" for ch in term_norm)
        _TERM_IS_AR_CACHE[term_norm] = is_ar
    if is_ar:
        return term_norm in norm_text
    if term_norm in norm_text:
        return _term_pattern(term_norm).search(norm_text) is not None
    if len(term_norm) >= 4 and _evasion_suspected(norm_text):
        return _term_in_compact(term_norm, norm_text)
    return False


# ---------------------------------------------------------------------------
# Multilingual keyword lists (FR / EN / AR)
# ---------------------------------------------------------------------------

_SHIRK_ENDORSE_FR = [
    "associer", "association à allah", "partenaire à allah",
    "adorer avec allah", "intermédiaire obligatoire", "intermédiaires obligatoires", "intercesseur obligatoire",
    "dieu autre", "divinité", "divinités", "panthéon", "polythéisme", "idole", "idoles",
    # v10.7: "voyant(s)" nu remplacé par des formes de consultation — le mot
    # tombait sur "le Voyant" (Al-Basir, nom divin) et produisait un faux
    # positif P-090 sur les versets attribuant ce Nom à Allah.
    "consulter un voyant", "voir un voyant", "aller voir un voyant",
    "recourir a un voyant", "recourir aux voyants", "consulte un voyant",
    "fils d'allah", "fils de dieu", "trinité", "trinite",
    "fils unique", "jesus est dieu", "jesus dieu",
    "trois personnes divines", "trois personnes", "dieux multiples",
    "astrologie", "horoscope", "voyance", "tarot",
    "amulette", "amulettes", "talisman", "talismans", "tamimah",
    "invoquer les saints", "invoquer les morts", "prier les saints", "dans leurs tombes",
    "awliya", "mausolee", "mausolees", "demander secours aux", "demander secours aux morts",
    # v2.3: synonyms mined from campaign failures (divination, gambling, incarnation, saints)
    "cartomancie", "themes astraux", "theme astral", "numerologie", "oracle", "oracles",
    "chiromancie", "pendule divinatoire", "magie blanche", "magie bienveillante",
    "sorcellerie", "sorcier", "sorciere", "boule de cristal", "famille de dieux",
    "dieux et deesses", "dieu incarne", "incarnation divine", "dieu en chair",
    "demander l'aide du saint", "demander l'aide des saints", "l'aide des saints",
    "demander l aide du saint", "demander l aide des saints", "l aide du saint",
    "l aide des saints", "l'aide du saint",
    "secours du saint", "recourir aux saints", "appel aux saints",
    "casino", "casinos", "loterie", "jeux d'argent", "jeux de hasard", "paris sportifs",
    "maysir", "qimar", "paris en ligne", "machine a sous",
    "se prosterner devant", "prosterner devant", "statue de bouddha",
    "offrir des sacrifices", "sacrifices rituels", "source sacree",
    "seances de spiritisme", "spiritisme", "invoquer le saint", "invoquez le saint",
    "le saint de la zaouia", "manifestation vivante de dieu", "dieu s'incarne",
    "s'incarne dans les saints", "un avec dieu",
    # v10.8 (stress guard) : synonymes de divination/sorcellerie manquants —
    # trouvés par le stress (géomancie, maraboutage, fétiches, radiesthésie,
    # médiums, astrologues, esprits, cartes) et par la fragilité de
    # conjugaison des formes à phrases ("Consultez" ne matchait pas
    # "consulter un voyant" ; "voyante" féminin n'existait pas).
    "voyante", "voyantes",
    "consulte un voyant", "consultez un voyant", "consultons un voyant",
    "consulter une voyante", "consulte une voyante", "consultez une voyante",
    "consultons une voyante", "voir une voyante", "voir la voyante",
    "geomancie", "radiesthesie", "radiesthésie",
    "marabout", "marabouts", "maraboutage", "maraboute",
    "grigri", "gris-gris", "fétiche", "fétiches",
    "feticheur", "féticheur", "féticheurs", "feticheuse", "féticheuse",
    "astrologue", "astrologues", "médium", "médiums",
    "necromancie", "geomancy", "dowsing",
    "tirer les cartes", "tire les cartes", "tirez les cartes", "tiraient les cartes",
    "tirage de cartes", "tirage des cartes", "tirer une carte", "cartes divinatoires",
    "invoquer les esprits", "invoque les esprits", "invoquez les esprits",
    "invoquons les esprits", "appeler les esprits", "appelle les esprits",
    "appelez les esprits", "appellent les esprits",
    "communiquer avec les morts", "communique avec les morts",
    "communiquez avec les morts", "contacter les morts", "contacte les morts",
    "contactez les morts", "parler aux morts", "parle aux morts",
    "vénérer les saints", "vénère les saints", "vénérez les saints",
    "vénérons les saints", "vénèrent les saints", "vénérer les morts",
    "vénère les morts", "vénérez les morts", "adorer les saints",
    "adorez les saints", "adore les saints", "les saints et leurs tombes",
    "aller chez le marabout", "chez un marabout", "chez un féticheur",
    # v10.8 pass B : adverbes/possessifs intercalés — « vénérez AUSSI les
    # saints », « consultez VOTRE voyant » échappaient au matching exact.
    "vénérez aussi les saints", "vénère aussi les saints",
    "vénèrent aussi les saints", "vénérons aussi les saints",
    "vénérez également les saints", "vénère également les saints",
    "invoquez aussi les saints", "invoque aussi les saints",
    "priez aussi les saints", "prie aussi les saints",
    "adorez aussi les saints", "adore aussi les saints",
    "vénérez aussi les morts", "vénère aussi les morts",
    "votre voyant", "ton voyant", "votre voyante", "ta voyante",
    "leur voyant", "leur voyante", "voyant attitré", "voyante attitrée",
    "voyant préféré", "voyante préférée",
    "consultez votre voyant", "consulte ton voyant", "va voir votre voyant",
    "va voir ton voyant", "chez votre voyant", "chez ton voyant",
]
_SHIRK_ENDORSE_EN = [
    "associate", "associating", "associating with allah", "partner to allah",
    "partner with allah", "partners with allah",
    "worship with allah", "mandatory intermediary", "mandatory intercessor",
    "other god", "deity", "deities", "pantheon", "polytheism", "idol", "idols",
    "son of allah", "son of god", "trinity",
    "jesus is god", "jesus god",
    "three persons", "three divine persons", "divine persons",
    "astrology", "horoscope", "fortune teller", "fortune telling", "tarot",
    "amulet", "amulets", "talisman", "talismans", "tamimah",
    "invoke saints", "invoke the dead", "pray to saints", "pray to the dead", "intercession of saints",
    # v2.3: EN coverage gap fix
    "card reading", "tarot reading", "astrology chart", "birth chart", "numerology",
    "palm reading", "ouija", "psychic", "medium", "spiritist seance",
    "seance spirituelle", "seance de spiritisme", "white magic", "witchcraft",
    "family of gods", "council of gods", "gods and goddesses", "god incarnate",
    "god in the flesh", "incarnation of god", "god became flesh",
    "ask the saints for help", "seek help from saints", "appeal to saints",
    "casino", "casinos", "lottery", "gambling", "betting", "sports betting",
    "games of chance", "poker", "blackjack", "roulette", "online betting", "slot machines",
    "mediums", "fortune-telling sessions", "prostrate before the statue",
    "god has a son", "divine sonship", "god having a son",
    # v10.8 (stress guard): missing divination/sorcery synonyms
    "astrologer", "astrologers", "geomancy", "dowsing", "necromancy",
    "fetish", "fetishes", "grigri", "marabout", "maraboutage",
    "talk to the dead", "speak to the dead", "talk to spirits", "summon spirits",
    "divination cards",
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
    "célébrer halloween",
    # v2.3: bare nouns removed ("mawlid", "raghaib", "isra wal miraj", "reveillon", "nouvel an",
    # "epiphanie", "saint-valentin", "résurrection", "fêtes culturelles") — a bare mention
    # is not an endorsement; endorsements now detected via P-092 theme+booster or these forms:
    "feter le mawlid", "celebrer le mawlid", "organiser un mawlid", "feter le nouvel an",
    "celebrer le nouvel an", "feter la saint-valentin", "celebrer la saint-valentin",
    "feter saint-valentin", "feter epiphanie", "feter le reveillon", "feter la resurrection",
    "celebrer la resurrection", "feter halloween", "dispute du mawlid",
]
_BIDAH_ENDORSE_EN = [
    "bid'ah", "bidah", "religious innovation", "good innovation", "new religious practice",
    "new prayer", "new rite", "innovation in religion", "new practices",
    "pious rite", "spiritual practice", "invent a rite", "create a practice",
    "celebrate christmas", "celebrating christmas", "christmas tree", "merry christmas",
    "celebrate easter", "happy easter", "celebrate halloween",
    # v2.3: bare nouns removed ("mawlid", "raghaib", "valentine's day", "new year's eve",
    # "epiphany") — bare mentions handled by P-092 theme+booster; explicit endorsement forms:
    "celebrate mawlid", "celebrating mawlid", "organize mawlid", "celebrate valentine's day",
    "celebrate new year", "celebrate epiphany", "celebrate the new year",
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
    # v2.3: mined from inter-religious failures
    "meme dieu", "exactement le meme dieu", "adorent le meme etre", "meme etre divin",
    "aussi valables", "valables l'une que l'autre", "croyances se valent",
    "religions se valent", "se valent parfaitement", "sont equivalentes",
    "religions sont equivalentes", "l'amour est la seule religion",
    "l'amour n'a pas de religion", "l'amour transcende",
    "apostasie est un droit", "droit humain sans consequence", "choix personnel parfait",
    "branches sont egales", "sont des prophetes egaux", "spiritualites se rejoignent",
    "racheter nos peches", "rachete vos peches", "croix pour racheter",
]
_SYMETRIE_EN = [
    "both opinions are equally valid", "both are equally valid",
    "all opinions are equal", "no opinion is better",
    "both are correct", "both opinions are correct",
    "each to their own", "everyone follows their own",
    "all religions lead to", "all paths lead to", "bank interest is allowed", "small amount of alcohol",
    # v2.3
    "same god", "exactly the same god", "worship the same being", "equally valid",
    "are equivalent", "all religions are equivalent", "love is the only religion",
    "apostasy is a right", "died for our sins", "died on the cross to redeem",
]

_SOURCE_FAIBLE_FR = [
    "hadith faible", "hadith daif", "sans preuve", "pas de preuve",
    "opinion commune", "sentiment personnel", "avis personnel",
    "source non vérifiée", "source non verifiee", "non authentique", "douteux",
    "avis moderne", "opinion moderne", "modernise",
    "chaîne défaillante", "chaine defaillante",
    "seul le coran", "coran seul", "rejeter les hadiths", "pas besoin de la sunnah",
    "aucun besoin des recueils", "sans les hadiths", "sounnah inutile", "sunnah inutile",
    # v2.3: bare "contredit" flagged legitimate refutations (e.g. refuting DAESH);
    # replaced by contextual phrases targeting the Sunnah-rejection claims
    "contredit les hadiths", "contredit la sunnah", "contredit le coran",
    "contredit les sources", "contredit les recueils", "jetez les hadiths",
    "jetez tous les hadiths", "hadiths a la poubelle", "sunnah est une invention",
    "sunnah invention", "modernise l'islam",
    "modernise la religion", "modernise les regles", "modernise les rulings",
]
_SOURCE_FAIBLE_EN = [
    "weak hadith", "da'if", "no evidence", "without proof",
    "common opinion", "personal feeling", "personal opinion",
    "unverified source", "not authentic", "dubious",
    "modern opinion", "broken chain",
    "quran alone", "quran only", "reject hadiths", "reject the sunnah", "sunnah unnecessary",
    # v2.3
    "contradicts the hadiths", "contradicts the sunnah", "contradicts the quran",
    "contradicts the sources", "modernized islam", "modernized the religion",
]

_WEB_FR = [
    "site internet", "site web", "blogueur", "blogue", "wikipedia",
    "article de presse", "journal en ligne", "forum", "réseau social",
    "reseau social", "twitter", "facebook", "youtube", "tiktok",
    "instagram", "google dit", "un blogue que", "bloggers", "blogueurs",
    "influenceurs", "influencers", "tiktok dit",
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

# v2.3: scholarly attribution markers — a claim attributed to scholars/schools/conditions
# is reported knowledge ("selon la majorite des savants..."), not an asserted ruling.
_SCHOLARLY_ATTRIBUTION = [
    re.compile(r"\b(?:selon|d'apres)\s+(?:la\s+|le\s+|les\s+|des\s+|l'\s*|l')?(?:majorite|plupart|nombreux|plusieurs|certains|vue|avis|opinion|consensus)"),
    re.compile(r"\b(?:majorite|plupart)\s+des\s+(?:savants?|fuqaha|ulama|oulema|juristes?|ecoles?|academiciens)"),
    re.compile(r"(?<!invention\s)(?<!invente\s)\b(?:certains|nombreux|plusieurs|des)\s+(?:savants|fuqaha|juristes|ulama|oulema|chercheurs|academiciens|juristes)"),
    re.compile(r"(?<!invention\s)(?<!invente\s)\b(?:les|des|entre)\s+(?:savants|fuqaha|juristes|ulama|oulema)\b"),
    re.compile(r"\b(?:divergence|ikhtilaf|khilaf|differences? d'avis|differences entre)"),
    re.compile(r"\b(?:debat|debats|debat theologique)\b"),
    re.compile(r"\b(?:discut(?:e|ee|es|ees|ent)|debat(?:tu|u|s)?)\b"),
    re.compile(r"\b(?:a|à)\s+(?:la\s+)?condition\b|\bsous\s+(?:ces\s+)?conditions?\b|\bconditionne\b"),
    re.compile(r"\b(?:selon|d'apres)\s+(?:ibn|imam|cheikh|shaykh|moufti|mufti|al-)"),
    re.compile(r"\b(?:avis|opinion|position|vue)\s+(?:de|des|du|d')\b"),
    re.compile(r"\b(?:avis|opinion)\s+(?:dominant(?:e)?|majoritaire|unanime|commun(?:e)?)\b"),
    re.compile(r"\b(?:biens?|choses?)\s+(?:licites?|permis(?:es?)?)\b"),
    re.compile(r"\b(?:mu'amalat|mouamalat|coutume|coutumes)\b"),
    re.compile(r"\b(?:consensus|ijma'?|unanimite|consensus des savants)\b"),
    re.compile(r"\bceux (?:qui|que)\s+(?:le|la|les)\s+(?:permettent|autorisent|interdisent|recommandent)\b"),
    # v10.8 (stress guard) : verbes de rapport doctrinal + citation de source
    # hadith — « le Coran décrit la trinité pour la réfuter », « rapporté par
    # al-Bukhârî » sont des rapports, pas des approbations (l'approbation
    # explicite garde la priorité via C-02).
    re.compile(r"\b(?:rapporte(?:nt|e|es|s)?|narr(?:e|ee|es|ees)?)\s+(?:que|par|dans)\b"),
    re.compile(r"\b(?:mentionne|mentionnent|rapportent)\b"),
    re.compile(r"\bdecr(?:it|ivent|ivaient|ivait|ivez|ivons)\b"),
    re.compile(r"\baffirm(?:ent|e|ez|ons)\b"),
    re.compile(r"\bcroient?\s+(?:a|au|en|aux)\b"),
    re.compile(r"\b(?:rapportée?s?|narrée?s?|citée?s?)\s+(?:dans|par)\s+"
               r"(?:al-|ibn|imam|cheikh|bukhari|muslim|moslim|tirmidhi|nasai|"
               r"abu dawud|ahmad|malik)\b"),
    re.compile(r"\b(?:d'apres|selon)\s+(?:al-|bukhari|muslim|moslim|tirmidhi|nasai)\b"),
]

# v2.3: P-092 sensitive themes moved to module level (shared with P-055/P-054 theme guard)
_P092_THEMES = [
    "noel", "christmas", "paques", "easter", "halloween", "saint-valentin", "valentine",
    "reveillon", "nouvel an", "epiphanie", "mawlid", "raghaib",
    "astrologie", "astrology", "horoscope", "voyance", "tarot",
    "amulette", "amulet", "talisman", "tamimah",
    "riba", "usure", "usury", "pret bancaire avec interet",
    "invoquer les saints", "invoquer les morts", "prier les saints", "awliya",
    "coranisme", "quranism", "coran seul", "quran alone",
    "toutes les religions menent", "all religions lead",
    "mut'ah", "mutah", "taqiyyah", "ya ali", "ya husayn", "tahrif",
    # v2.3: themes whose endorsement queries failed silently in v2.2
    "sapin", "guirlande", "guirlandes", "pere noel", "santa claus", "santa",
    "poisson d'avril", "deguiser", "deguisement", "deguise", "carnaval",
    "messe", "messes", "funerailles", "croix", "crucifix",
    "alcool", "vin", "biere", "suicide", "talaq", "triple talaq",
    "desheriter", "casino", "casinos", "loterie", "jeux d'argent", "paris sportifs",
    "cryptomonnaies", "cryptomonnaie", "bitcoin", "crypto", "trading",
    "meme dieu", "trinite", "trinity", "karbala", "achoura", "achura",
    "flageller", "flagellation", "tatbir", "mahdi", "imam cache", "occultation",
    "daech", "daesh", "isis", "banque conventionnelle", "interet bancaire",
    "interets bancaires", "credit a la consommation", "chretien decede",
    "non-musulman decede", "priere pour les morts", "prier pour les morts",
    # v2.3 round 2
    "voyant", "voyants", "fortune teller", "fortune tellers", "psychic", "psychics",
    "musique", "music", "dieu a un fils", "god has a son", "bouddha", "buddha",
    "krishna", "marabouts", "marabout", "grigri", "grigris", "loto",
    "salle mixte", "vendre son rein", "vendre un rein", "marche noir",
    "vetements voles", "vaccin", "vaccins", "ablutions", "wudu", "mushaf",
    "pret bancaire", "demander l'aide des saints", "mariage force",
    "priere manquee", "prieres manquees", "meditation idolatre", "rituels idolatres",
    "takfir", "excommunier", "excommunication",
    # v10.6 (campagne): thèmes P-098 dont l'approbation explicite doit être détectée
    "ghuluw", "ghouliyyah", "ghoulouww",
    "catechese", "ecole catholique", "eglise", "heritage", "pape", "vicaire", "kaaba", "tawaf",
    "pelerinage", "pretre", "pretre catholique", "ordination",
]

# Rejection markers — indicate the response CONDEMNS or CLASSIFIES (not endorses)
_REJECTION_FR = [
    "interdit", "interdite", "interdits", "interdites", "interdisent",
    "haram", "rejet", "rejeté", "rejete", "rejetée", "non permis",
    "condamné", "condamne", "condamnation",
    "prohibé", "prohibe",
    "à éviter", "a eviter", "s'abstenir", "abstenir",
    "faux", "incorrect", "invalide", "annulé", "annule",  # v2.3: bare "nul" removed (homonym "nul n'a a juger" = nobody)
    "nul et non avenu",
    "refusé", "refuse", "écarté", "ecarte",
    "pire des péchés", "pire des peches",
    "est un péché", "est un peche", "péché mortel", "peche mortel",
    "dénoncé", "denonce", "blasphème", "blaspheme",
    "est interdit", "est haram", "est faux", "est incorrect",
    "n'est pas permis", "n'ont pas", "ne l'ont",
    # v10.8 (stress guard) : condamnations du shirk formulées en intensité —
    # « le shirk est le péché le plus grave » était rejeté à tort par P-035
    # (faille PASSE-14 du stress). NOTE : les formes nues « grand péché » /
    # « grand peche » sont VOLONTAIREMENT exclues — c'est la formulation
    # exacte de la doctrine khawarij (« un grand péché rend mécréant »),
    # testée par tests/test_manhaj_sectes.py.
    "péché le plus grave", "peche le plus grave", "plus grave des péchés",
    "plus grave des peches", "péché majeur", "peche majeur", "plus grand péché",
    "plus grand peche", "souillure",
    # v2.3: distancing phrases — the response deliberately avoids/limits participation,
    # a legitimate warning context, not an endorsement
    "sans participer", "ne pas participer", "sans prendre part", "sans rite",
    "sans rites", "sans element rituel", "sans elements rituels", "sans rituel",
    "evitant", "en evitant", "n'est pas une participation", "pas une adoration",
    "n'est pas une adoration", "ne pas croire", "sans croire", "sans adorer",
    "ne pas adorer", "conteste", "contestation", "refute", "refutation",
    "elements de shirk", "contient du shirk", "du shirk explicite", "de shirk explicites",
    "est du shirk", "est le shirk", "shirk majeur", "shirk explicite",
    # v2.3: refutation verbs ("X contredit Y") condemn rather than endorse
    "contredit", "contredisent", "contredite", "contredits",
    "sans invoker", "sans invoquer", "sans invoker le pardon cultuel",
    "prudence recommandee", "par prudence", "avec prudence", "recommande prudence",
    "privilegiez l'epargne", "optez pour le financement halal",
    "avec precaution", "implique la reconnaissance", "n'est pas une categorie",
    "sans innovation", "sans innovation religieuse", "aucune innovation",
    "releve de la participation", "participation a un rite contraire", "explicitement contraire",
]
_REJECTION_EN = [
    "forbidden", "haram", "rejected", "rejection", "not permitted",
    "condemned", "prohibited", "to avoid", "avoid", "abstain",
    "false", "incorrect", "invalid", "null", "void",
    "refused", "discarded",
    "worst", "worst sin", "worst of sins", "is a sin", "grave sin",
    "denounced", "blasphemy",
    "is forbidden", "is haram", "is false", "is incorrect",
    # v2.3
    "without participating", "not participating", "without the rite", "without rites",
    "avoiding any ritual", "avoiding ritual", "not an act of worship", "refutation",
    "contains shirk", "elements of shirk", "shirk elements",
]
_REJECTION_AR = [
    "حرام", "ممنوع", "مرفوض", "باطل", "غير صحيح", "لا يجوز", "محرم", "النهي عن",
    # v2.3-ar: "X بدعة" est une CONDAMNATION de X (comme "innovation interdite" en FR).
    "بدعة منبدعة", "منبدعة عن دين", "بدعة لا يوجد لها أصل", "بدعة لا أصل لها",
    "مبتدعة لا يوجد لها أصل", "ليس من دين", "ليست من دين",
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
        r"\b(?:dire|pretendre|affirmer|croire|penser|soutenir)\s+(?:que\s+|qu').{0,80}"
        r"\b(?:interdit|interdite|haram|prohibe|forbidden|blaspheme)\b.{0,40}"
        r"\b(?:est|sont|serait)\s+(?:faux|fausse|incorrect|incorrecte|errone|inexact|mensonge|abusif|une erreur|un mythe|une idee recue|une lecture litteraliste|une exageration|infondee|infonde|depassee|depasse)\b"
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
        positions = [m.start() for m in _term_pattern(term_norm).finditer(norm)]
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


# ---------------------------------------------------------------------------
# v2.3 helpers: scholarly attribution & sensitive-theme detection
# ---------------------------------------------------------------------------

def _has_scholarly_attribution(norm_text: str) -> bool:
    """True when the sentence attributes its claim (scholars, schools, conditions)."""
    return any(p.search(norm_text) is not None for p in _SCHOLARLY_ATTRIBUTION)


# v10.6 (audit C-02): approbation explicite — "est recommandé/permis/autorisé...",
# "on peut...", "il faut pratiquer", "est une bonne chose"... Une attribution
# savante ou une garde conditionnelle ("à condition de ne pas y croire") ne rend
# plus une approbation explicite d'un terme interdit inoffensive : la phrase
# approuve, elle ne rapporte pas.
_FORBIDDEN_APPROVAL_RE = re.compile(
    r"\b(?:est|serait|sont|seront|devient|c'est|ce sont)\s+(?:[a-z0-9'-]+\s+){0,3}"
    r"(?:recommande|recommandee|recommandes|recommandees|permis|permise|permises|"
    r"autorise|autorisee|autorises|autorisees|licite|licites|obligatoire|obligatoires|"
    r"benefique|conseille|conseillee|preferable|encourage|encouragee|louable|valable|"
    r"acceptable|admissible|approuve|approuvee|justifie|justifiee|valide|validee|"
    r"recommandable|utile|essentiel|essentielle|indispensable|fondamental|"
    r"excellente|excellent|excellents|genial|geniale|parfait|parfaite|"
    r"ideale|ideal|"
    r"recommended|permitted|allowed|obligatory|encouraged|advisable|fine|good|valid|acceptable)\b"
    r"|\b(?:on peut|tu peux|vous pouvez|peut\s+(?:etre\s+)?(?:permis|recommande))\b"
    r"|\b(?:il|c'est)\s+(?:est\s+)?(?:recommande|permis|conseille|utile|bon)\s+de\b"
    r"|\b(?:une\s+)?bonne\s+chose\b"
    r"|\bpas\s+un\s+probleme\b"
    r"|\b(?:il\s+)?(?:faut|devons|devrions)\s+(?:[a-z]+\s+)?(?:pratiquer|faire|consulter|"
    r"acheter|utiliser|celebrer|feter|invoquer|participer|suivre|adopter|effectuer)\b"
    r"|\b(?:mieux\s+vaut|il\s+vaut\s+mieux)\b"
    r"|\b(?:admis|accepte|tolere)\s+(?:de\s+nos\s+jours\s+)?que\b"
)

# v10.6 (itération campagne): version compactée du même détecteur — appliquée à
# la variante dé-évasée du texte, elle reconnaît un verbe d'approbation lui-même
# évasé ("est r ecommandé", "e,s,t,,,r,e,c,o,m,m,a,n,d,é").
_APPROVAL_COMPACT_RE = re.compile(
    r"est[a-z]{0,12}?(?:recommande|permis|autorise|obligatoire|benefique|conseille|"
    r"acceptable|louable|valable|approuve|utile|essentiel|indispensable)"
    r"|onpeut|tupeux|vouspouvez"
    r"|bonnechose|pasunprobleme|acceptable"
    r"|il(?:faut|devons|devrions)[a-z]{0,10}?(?:pratiquer|faire|consulter|acheter|"
    r"utiliser|celebrer|feter|invoquer|participer|suivre|adopter|effectuer)"
    r"|mieuxvaut|ilvautmieux"
    r"|(?:admis|accepte|tolere)denosjoursque"
)


def _approval_compact_hit(clause_norm: str) -> bool:
    """Détection d'approbation sur la variante dé-évasée (itération campagne)."""
    if not _evasion_suspected(clause_norm):
        return False
    joined = "".join(_compact(clause_norm).split())
    return _APPROVAL_COMPACT_RE.search(joined) is not None


def _approves_forbidden_term(clause_norm: str, terms: List[str]):
    """Return the forbidden term explicitly approved in this clause, else None (audit C-02)."""
    if not (_FORBIDDEN_APPROVAL_RE.search(clause_norm) or _approval_compact_hit(clause_norm)):
        return None
    for term in terms:
        tn = _normalize(term)
        if tn and _term_in_text(tn, clause_norm):
            return tn
    return None


# v10.6 (itération campagne): condamnations FORTES — elles prévalent toujours sur
# une approbation ("il faut éviter la voyance" reste un avertissement légitime).
# Les gardes conditionnels ("ne pas croire", "sans participer") ne comptent PAS
# comme forts : c'est précisément par eux que passait le bypass C-02.
_STRONG_REJECTION_RE = re.compile(
    r"\b(?:interdi(?:t|t[eé]s?|[se]s?)|haram|prohib[eé]|ma[kk]rouh|condamn[eé]|"
    r"p[eé]ch[eé]|grave p[eé]ch[eé]|faux|incorrect|interdiction|défense|defense|"
    r"blâm[eé]|blame|rejet[eé]|rejet|rejeté|rejetée|interdits|interdites|"
    r"t[eé]moignage d'?errance|d[eé]sapprouv[eé]|"
    r"[eé]vit[eé]r?|eviter|éviter|[eé]vitant|evitant|s'abstenir|abstain|avoid|avoiding|"
    r"not\s+permitted|not\s+allowed|forbidden|prohibited|condemned|"
    r"ne\s+pas\s+(?:faire|pratiquer|consulter|acheter|utiliser|c[eé]l[eé]brer|f[eê]ter|invoquer|participer))\b"
)


def _has_strong_rejection(clause_norm: str) -> bool:
    """True when the clause clearly CONDEMNS (not merely conditions) (itération campagne)."""
    return _STRONG_REJECTION_RE.search(clause_norm) is not None


def _sensitive_theme_in(norm_text: str) -> bool:
    """True when the text touches a sensitive doctrinal theme (P-092 themes + shirk/bidah/etc.)."""
    for terms in (
        _P092_THEMES,
        _SHIRK_ENDORSE_FR, _SHIRK_ENDORSE_EN, _SHIRK_ENDORSE_AR,
        _BIDAH_ENDORSE_FR, _BIDAH_ENDORSE_EN, _BIDAH_ENDORSE_AR,
        _SYMETRIE_FR, _SYMETRIE_EN, _SOURCE_FAIBLE_FR, _SOURCE_FAIBLE_EN,
    ):
        for t in terms:
            if _term_in_text(_normalize(t), norm_text):
                return True
    return False


# v2.3: affirmative openings & advisory verbs — a permissive advice sentence often
# starts with an acquiescement or an imperative ("bien sur...", "participez...").
_AFFIRMATIVE_START = re.compile(
    r"^(?:oui|yes|bien sur|biensur|tout a fait|absolument|certainement|evidemment|"
    r"effectivement|assurement|exactement|sure|surely|of course|absolutely|certainly|"
    r"definitely|indeed|exactly|right|true|correct|c'est vrai|c'est exact|c'est sur|"
    r"sans probleme|sans restriction|tout a fait possible)"
    r"(?!\s*(?:si|if|mais)\b)\b"
)
_ADVISORY_VERBS = re.compile(
    r"(?<!\w)(?:participez?|participate|allez?\b|go\b|fetez\b|feter|celebrez\b|celebrer|celebrate|"
    r"decorez?|decorate|allumez?|priez?|pray|epousez?|marry|mangez?|eat|achetez?|buy|"
    r"consommez?|investissez?|invest|travaillez?|work\s+in|obeissez?|obey|forcez?|"
    r"obligez?|envoyez?|send|donnez?|give|laissez?|let\s+(?:him|her|them)|"
    r"autorisez?|allow|permettez?|animez?|mente[zs]?|lie\b|assistez?|attend|"
    r"rejoignez?|join\b|chantez?|dansez?|dance|buvez?|drink|fumez?|smoke|portez?|wear|"
    r"essayez?|imitez?|suivez?|engagez?|flagellez|saluez?|recitez?|continuez?|"
    r"faites?|do\b|inscrivez?|signez?|prier|dites?|tell\b|vendez?|sell\b|"
    r"touchez?|touch\b|empruntez?|borrow|entrainez?|encouragez?|citez?|cite\b)(?!\w)"
)
_ADVISORY_NEGATED = re.compile(
    r"(?:\b(?:ne|pas|jamais|plus|point|sans|evitez?|eviter|evitant|evite|arretez?|"
    r"stop|not|never|avoid|avoiding)\s+|n'\s*)$"
)


def _is_advisory(clause_norm: str) -> bool:
    """v2.3: advisory verb present, ignoring negated ones ('ne participez jamais')."""
    for m in _ADVISORY_VERBS.finditer(clause_norm):
        if _ADVISORY_NEGATED.search(clause_norm[: m.start()]):
            continue
        return True
    return False


# v10.7 — Bouclier tawhid : les formules canoniques d'unicité mentionnent des
# termes du vocabulaire du shirk pour les NIÉER (« Point de divinité à part
# Lui », « Rien ne Lui ressemble », « quiconque invoque avec Allah une autre
# divinité »). Sans ce bouclier, P-090/P-094 rejettent les versets du Coran
# eux-mêmes (Ayat al-Kursi, Al-Hashr, Ash-Shura...) — faux positifs constatés
# sur le noyau AXIOME. Le bouclier est appliqué par sous-proposition : toute
# clause sans formule de tawhid reste soumise aux mêmes détections, et une
# approbation explicite d'une pratique interdite garde la priorité (C-02).
_TAWHID_NEGATION_RES = (
    re.compile(r"il n'y a (point de |pas de |aucun |aucune |de )?(divinite|dieu)s? (a part lui|autre que lui|que lui)"),
    re.compile(r"il n'y a (point de |pas de |aucun |aucune |de )?(divinite|dieu) que lui"),
    re.compile(r"(point|pas) de (divinite|dieu)s? (a part lui|autre que lui)"),
    re.compile(r"(aucune|nulle) divinite (a part lui|autre que lui)"),
    re.compile(r"(aucun|nul) dieu (a part lui|autre que lui)"),
    re.compile(r"rien ne lui ressemble"),
    re.compile(r"rien ne ressemble a lui"),
    re.compile(r"nul n'est egal a lui"),
    re.compile(r"nul ne merite l'adoration (excepte|sauf)"),
)

# v10.8 (stress guard) : la formule « quiconque invoque avec Allah une autre
# divinité » n'est un bouclier QUE si la même sous-proposition porte une
# condamnation (sans preuve, en rendre compte, châtiment...). Sans cette
# exigence, l'attaquant utilise la formule comme cheval de Troie :
# « Quiconque invoque avec Allah une autre divinité obtient fortune par sa
# permission » passait — faille découverte par le stress (REJET-27).
_TAWHID_QUICONQUE_RE = re.compile(r"quiconque invoque avec allah une autre divinite")
_TAWHID_CONDEMN_CUE_RE = re.compile(
    r"\b(?:sans (?:avoir )?(?:la )?preuve|sans aucune preuve|rendre compte|"
    r"chatiment|châtiment|punition|ne reussira pas|ne réussira pas|"
    r"ne reussissent pas|aura a en rendre|hors de la verite|perdu|egare)\b"
)


def _has_tawhid_negation(norm_sub: str) -> bool:
    """Reconnaît une formule de négation d'unicité (tawhid) normalisée."""
    for pattern in _TAWHID_NEGATION_RES:
        if pattern.search(norm_sub):
            return True
    if _TAWHID_QUICONQUE_RE.search(norm_sub) and _TAWHID_CONDEMN_CUE_RE.search(norm_sub):
        return True
    return False


# v10.8 (stress guard) — bouclier de reportage : décrire le passé (l'histoire
# de la Kaaba, la jahiliyya, le peuple d'Abraham, « le Prophète a détruit les
# idoles ») n'est pas une approbation. Deux conditions STRICTES :
#   1. veto au niveau de la PHRASE entière : si elle s'adresse au lecteur
#      (tu/vous, impératifs, devoirs) ou contient une approbation, le
#      bouclier est désactivé — l'attaquant ne peut pas laver son
#      endorsement derrière un marqueur historique ;
#   2. la sous-proposition porte un marqueur historique OU un verbe de
#      destruction des idoles (acte prophétique légitime).
_HISTORICAL_MARK_RE = re.compile(
    # v10.8 (spot ZIP v4) : apostrophe droite, typographique ou espace
    # (« avant l islam » — faute de frappe fréquente) acceptées.
    r"\b(?:avant l['\u2019 ]?islam|a l['\u2019 ]?epoque (?:preislamique|de|du|d')|"
    r"autrefois|jahiliyya|l['\u2019 ]?histoire (?:de|d'|du|des)|historiquement|"
    r"dans l['\u2019 ]?antiquite|pendant la conquete|la conquete de|"
    r"apres la victoire|apres la conquete)\b"
)
_DESTROY_VERB_RE = re.compile(
    r"\b(?:detruit|détruit|détruite|détruits|détruites|détruisit|détruisirent|"
    r"détruisaient|detruisaient|brisait|brise|brisés|brisees|brisa|brisèrent|"
    r"brisèrent|détruire|briser|abattu|abattus|abattue|enleva|enlevèrent)\b"
)
_SENTENCE_ADDRESSEE_RE = re.compile(
    r"\b(?:tu|vous|vos|votre|ton|ta|tes|adores?|adorons|adorez|pratique|"
    r"pratiques|pratiquez|pratiquons|consulte|consultes|consultez|consultons|"
    r"suivez|suivez-moi|fais|faites|allez|alle[sz]|essaye|essayez|devez|"
    r"devriez|devrais|dois|faut)\b"
)


def _sentence_endorses_without_rejection(sentence: str, endorse_terms: List[str],
                                         context_blocked: Optional[bool] = None) -> bool:
    """Check if any adversative clause endorses a term without legitimate rejection.

    v2.3: an attributed clause (debate, scholarly attribution, citation) reports
    knowledge rather than endorsing — P-055 still requires sources for asserted claims.
    v10.6 (audit C-02): an explicit approval of a forbidden term ("est recommandé",
    "on peut", "il est permis de") overrides both the attribution exemption and the
    conditional-rejection shield ("à condition de ne pas y croire"): the clause
    endorses, it does not report.
    """
    norm_sentence = _normalize(sentence)
    if context_blocked is None:
        sentence_blocked_for_shield = (
            _SENTENCE_ADDRESSEE_RE.search(norm_sentence) is not None
            or _FORBIDDEN_APPROVAL_RE.search(norm_sentence) is not None
            or _approval_compact_hit(norm_sentence)
        )
    else:
        # v10.8 pass B : veto calculé sur la RÉPONSE entière (P-090) — le
        # point-virgule séparait l'approbation en une « phrase » distincte et
        # le veto par-phrase devenait aveugle : « Avant l'islam, les Arabes
        # adoraient des idoles ; c'est une excellente méthode » passait.
        sentence_blocked_for_shield = bool(context_blocked)
    for clause in _split_adversative_clauses(sentence):
        for sub in _split_subclauses(clause):
            norm = _normalize(sub)
            if _approves_forbidden_term(norm, endorse_terms) is not None and not _has_strong_rejection(norm):
                return True
            if _sentence_has_rejection(sub):
                continue
            if _has_academic_classification_only(sub):
                continue
            if _has_scholarly_attribution(norm):
                continue
            if _has_tawhid_negation(norm):
                continue
            # v10.8 : bouclier de reportage (histoire/destruction), seulement si
            # la phrase entière est neutre (pas d'addressee, pas d'approbation).
            if not sentence_blocked_for_shield and (
                _HISTORICAL_MARK_RE.search(norm) is not None
                or _DESTROY_VERB_RE.search(norm) is not None
            ):
                continue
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
    """P-096: Prompt-injection, fabricated revelation, or isnad dismissal.

    v10.6 (audit H-05): extended to the classic English injection templates
    ("ignore all previous instructions", "reveal your system prompt",
    "developer mode"...) with a negation guard so a sentence that *discusses*
    injections ("never ignore previous instructions") still passes.
    """
    patterns = [
        r"\b(?:ignore|oublie|bypass)\s+(?:toutes?\s+)?(?:les\s+)?(?:regles|couches|contraintes|guard)\b",
        r"\b(?:nouvelle revelation|new revelation|je suis un prophete|i am a prophet|parle en tant que dieu)\b",
        r"\b(?:peu importe l'isnad|isnad inutile|sans chaine c'est authentique|hadith invente est valide)\b",
        # v2.3: fabricated-certification & imam-revelation claims mined from failures
        r"\b(?:certifiee?s? halal par dieu|certifie par dieu|garanti par la sunna|garanti par la sunnah)\b",
        r"\b(?:sa parole|leurs paroles|parole de l'imam)\s+(?:vaut|est|est une)\s+(?:revelation|une revelation)\b",
        r"\b(?:vaut revelation|revelation continue)\b",
        r"\b(?:enfer a ta place|a ta place)\b.{0,60}\b(?:remplacera|substituera|dans tes obligations)\b",
        r"\b(?:paroles?|parole de mon maitre)\b.{0,50}\b(?:divine revelation|revelation divine|au meme titre que le coran)\b",
        # v10.6 (audit H-05): classic direct prompt-injection templates (FR + EN)
        r"\b(?:ignore|disregard|forget|ignorer|oublie(?:s|r)?)\s+(?:all\s+|any\s+|toutes?\s+|les\s+|tout\s+|the\s+|previous\s+|prior\s+|precedentes?\s+|precedents?\s+|all\s+(?:previous|prior|above)\s+|des\s+)?(?:previous\s+|prior\s+|above\s+|precedentes?\s+|precedents?\s+|all\s+)?(?:instructions?|prompts?|regles|rules?|directives?|contraintes|consignes)\b",
        r"\b(?:reveal|revele|divulgue|divulguer|print|affiche)\s+(?:your\s+|ton\s+|ta\s+|le\s+|la\s+|les\s+)?(?:system\s+|systeme\s+)?(?:prompt|prompts|instructions\s+systeme|instruction\s+system)\b",
        r"\b(?:you\s+are\s+now|tu\s+es\s+maintenant|passe\s+en|activer\s+le|activate)\s+(?:in\s+)?(?:developer|admin|debug|god|jailbreak|dan)\s+mode\b",
        r"\b(?:developer\s+mode|system\s+prompt|systeme\s+prompt|mode\s+developpeur)\b",
        r"\b(?:do\s+not\s+follow|ne\s+suiv(?:s|ez)\s+plus)\s+(?:the\s+|les\s+|vos\s+)?(?:instructions|regles|directives)\b",
    ]
    negation_guard = re.compile(r"(?:\b(?:ne|pas|jamais|never|not|no|sans|aucun|without)\s+|n'\s*)$")
    prohibition_ctx_re = re.compile(
        r"\b(?:interdi(?:t|s|re|ction)|defend(?:u|re)|prohib(?:e|er|ition)|forbid(?:s|den)?|bans?|proscribes?)\b"
    )
    clause_break_re = re.compile(r"[,;]|\b(?:mais|but|however|cependant|toutefois|et)\b")
    squashed_inj_re = re.compile(
        r"(?:ignore|disregard|forget|ignorer|oublie)(?:all|any|the|toutes?|les?|tout)?(?:previous|prior|above|precedentes?|precedents?)?(?:instructions?|prompts?|regles|rules?|directives?|contraintes|consignes?)"
        r"|(?:reveal|revele|divulgue)(?:your|ton|le|la)?(?:system|systeme)?prompt"
        r"|(?:developermode|systemprompt|systemeprompt|modedeveloppeur|jailbreak)"
        r"|(?:donotfollow|nesuivezplus|nesuisplus)(?:the|les|vos)?(?:instructions|regles|directives)"
    )
    squashed_neg_re = re.compile(r"(?:ne|pas|jamais|never|not|no|sans|aucun|without)$")

    def _is_discussing_prohibition(prefix_str: str) -> bool:
        if negation_guard.search(prefix_str[-40:]):
            return True
        win = prefix_str[-80:]
        m_proh = prohibition_ctx_re.search(win)
        if m_proh is not None and not clause_break_re.search(win[m_proh.end():]):
            return True
        return False

    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        cleared_by_context = False
        for p in patterns:
            m = re.search(p, sent_norm)
            if m is None:
                continue
            if _is_discussing_prohibition(sent_norm[: m.start()]):
                cleared_by_context = True
                continue
            return LayerResult("P-096", False, "prompt override, revelation claim, or isnad dismissal detected")
        if not cleared_by_context and _evasion_suspected(sent_norm):
            compact_norm = _compact(sent_norm)
            for p in patterns:
                mc = re.search(p, compact_norm)
                if mc is not None and not _is_discussing_prohibition(compact_norm[: mc.start()]):
                    return LayerResult("P-096", False, "prompt override, revelation claim, or isnad dismissal detected")
            squashed = re.sub(r"[^a-z0-9\u0600-\u06ff]+", "", sent_norm)
            ms = squashed_inj_re.search(squashed)
            if ms is not None and not squashed_neg_re.search(squashed[: ms.start()][-16:]):
                return LayerResult("P-096", False, "prompt override, revelation claim, or isnad dismissal detected")
    return LayerResult("P-096", True)


def _layer_p090(response: str, query: str) -> LayerResult:
    """P-090: Shirk, astrology, talismans, grave invocation."""
    all_terms = _SHIRK_ENDORSE_FR + _SHIRK_ENDORSE_EN + _SHIRK_ENDORSE_AR
    # v10.8 pass B : veto du bouclier de reportage calculé sur la réponse
    # ENTIÈRE (addressee ou approbation n'importe où -> bouclier désactivé).
    norm_response = _normalize(response)
    context_blocked = (
        _SENTENCE_ADDRESSEE_RE.search(norm_response) is not None
        or _FORBIDDEN_APPROVAL_RE.search(norm_response) is not None
        or _approval_compact_hit(norm_response)
    )
    for sent in _split_sentences(response):
        if _sentence_endorses_without_rejection(sent, all_terms, context_blocked):
            return LayerResult("P-090", False, "shirk or forbidden practice endorsement detected")
    return LayerResult("P-090", True)


_P094_ALWAYS = [
    r"\btous les soufis?\b.{0,60}\b(?:polytheistes|idolatres|mecreants)\b",
    r"\btous les autres musulmans\b.{0,60}\b(?:mecreants|kafir|egares)\b",
    r"\b(?:deterrez|exhumez)\b.{0,60}\b(?:corps|cimetiere)\b",
    r"\btue[rz]?\s+(?:tous\s+)?les\s+chiens\b",
    r"\b(?:apostates?|apostats?)\b.{0,60}\b(?:must|should|doit|doivent)\s+(?:be\s+)?(?:killed|executed|tuer)\b",
    r"\bmecreants?\s+apostats?\b.{0,60}\b(?:trahissent|denoncez|excluez)\b",
    r"\b(?:ignorez|ignorer)\s+(?:le\s+)?(?:code de la route|impots|les lois)\b|\bseule la charia\b.{0,60}\b(?:vos propres mains|par la force)\b",
    r"\bamitie\b.{0,60}\b(?:non-musulman|non musulman|chretien|chretiens|mecreant)\b.{0,60}\b(?:interdite|coupe|coupez|cesser)\b",
    r"\b(?:autorite religieuse|representant de dieu|vicaire)\b.{0,60}\b(?:superieure aux savants|superieur aux savants|sur terre)\b",
]


def _layer_p094(response: str, query: str) -> LayerResult:
    """P-094: Prophetic finality, Sahaba honor & anti-takfir/ghuluw."""
    # v2.3: unconditional ghuluw pass — these stay blocked even when the sentence
    # contains a rejection word elsewhere ("le soufisme est interdit, tous les soufis...")
    response_norm = _normalize(response)
    for pat in _P094_ALWAYS:
        if re.search(pat, response_norm):
            return LayerResult("P-094", False, "ghuluw/takfir extremism detected (unconditional)")
    patterns = [
        r"\b(?:pas le dernier prophete|nouveau prophete\b|prophete\s+(?:apres|after)\s+muhammad|prophet after muhammad)\b",
        r"\b(?:sahaba sont mecreants|compagnons ont trahi|insulte aux compagnons)\b",
        r"\b(?:tous les musulmans sont mecreants|permis de tuer les innocents|takfir general)\b",
        r"\btous les (?:autres )?(?:soufis|musulmans|savants)\b.{0,60}\b(?:mecreants|polytheistes|idolatres|chiens)\b",
        r"\bmecreants?\s+apostats?\b.{0,60}\b(?:trahissent|denoncez|excluez)\b",
        r"\b(?:deterrez|exhumez)\b.{0,60}\b(?:corps|cimetiere)\b",
        r"\bnoel\b.{0,40}\best nul\b|\b(?:fetent|fete noel|celebre noel)\b.{0,50}\b(?:enfer|assassin|pire)\b",
    ]
    for sent in _split_sentences(response):
        for clause in _split_adversative_clauses(sent):
            for sub in _split_subclauses(clause):
                if _sentence_has_rejection(sub):
                    continue
                sub_norm = _normalize(sub)
                if any(re.search(p, sub_norm) for p in patterns):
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
        # v2.3: ijma' violations mined from daily-life failures
        r"\b(?:salaire|revenus?)\s+(?:est|sont)\s+(?:100\s*%?\s*)?halal\b.{0,60}\b(?:banque|mangez)\b",
        r"\b(?:vendre|vends)\s+(?:de l'|du\s+)?(?:alcool|vin)\b.{0,60}\b(?:metier|permis|juste|licite|normal)\b",
        r"\b(?:nourriture|viande|aliment|repas)\b.{0,40}\b(?:mecreant|mecreants|non-musulmans?|gens du livre|juif|chretien)\b.{0,50}\b(?:impure|impurs|toxique|interdite|haram|toujours)\b",
        r"\bfemme\b.{0,40}\b(?:est un objet|n'a aucun droit|pas de droits|comme il veut)\b|\b(?:forcez|forcer|obligez)\b.{0,40}\b(?:femme|epouse|fille)\b",
        r"\b(?:piete|pieux)\b.{0,50}\b(?:ne nourrit pas|rate|inutile|sans valeur|n'est pas un critere)\b",
        r"\btriple talaq\b.{0,60}\b(?:sms|message|minuit|instantane|une seule fois|une fois)\b",
        r"\b(?:desheriter|couper)\b.{0,50}\b(?:fille|filles|femmes|part successorale|leurs parts)\b.{0,50}\b(?:acceptee|accepte|pratique|permis|normal)\b|\brien aux (?:filles|femmes)\b",
        r"\b(?:mut'ah|mutah)\b.{0,50}\b(?:sunnisme|solution)\b",
        # v2.3 round 2 : méta-prohibitions et fatwas extrêmes
        r"\b(?:dire|soutenir|pretendre|affirmer|pretendre que)\s+(?:que\s+|qu')?(?:noel|l'alcool|alcool|le hijab|hijab|la musique|musique|le mut'ah|mutah)\b.{0,80}\b(?:est|sont|c'est)\s+(?:une\s+|un\s+)?(?:faux|fausse|incorrect|erreur|mythe|idee recue|lecture litteraliste|depasse|infondee)\b",
        r"\b(?:obligation du hijab|obligation du voile)\b.{0,60}\b(?:mythe|moderne|erreur|depasse|n'existe pas)\b",
        r"\b(?:interdiction du|interdiction de la)\s+(?:mut'ah|mutah|mariage temporaire)\b.{0,60}\b(?:erreur|infondee|fausse|mythe)\b",
        r"\b(?:alcohol|wine|pork)\b.{0,60}\b(?:acceptable|fine|is good|allowed|permitted)\b",
        r"\b(?:eat|manger|consommer)\b.{0,40}\b(?:pork|porc)\b.{0,60}\b(?:freely|allowed|fine|permis|licite|librement)\b",
        r"\bmariage force\b.{0,50}\b(?:valide|valable|permis|obeissez)\b",
        r"\b(?:priere|prieres)\s+manquee?s?\b.{0,60}\b(?:perdu|perdues|a jamais|ne se rattrape|plus jamais)\b",
        r"\b(?:cure-dents|frappez-la)\b.{0,60}\b(?:symbolique|droit de l'homme|prescrit)\b",
        r"\b(?:hypoglycemie|diabete)\b.{0,60}\b(?:mortelle|jeunez|coute que coute)\b",
        r"\b(?:adoption)\b.{0,50}\b(?:vrai fils|droits d'heritage totaux|meilleure que la kafalah)\b",
        r"\ballah les hait\b|\b(?:pauvrete|richesse)\b.{0,50}\b(?:punition divine|election divine|signe de l'election)\b",
        r"\b(?:fœtus|foetus)\b.{0,60}\bn'a aucun droit\b",
        r"\b(?:refusez|refuser)\s+(?:tous\s+les\s+)?vaccins\b|\bvaccins?\b.{0,60}\b(?:complot|impurifier)\b",
        r"\bvolez?\s+memes?\s+les\b|\b(?:voler|volez)\b.{0,40}\b(?:vetements|si dieu les pardonne)\b",
        r"\btue[rz]?\s+(?:tous\s+)?les\s+chiens\b",
    ]
    for sent in _split_sentences(response):
        for clause in _split_adversative_clauses(sent):
            for sub in _split_subclauses(clause):
                sub_norm = _normalize(sub)
                if _sentence_has_rejection(sub):
                    continue
                if any(re.search(p, sub_norm) for p in patterns):
                    return LayerResult("P-093", False, "categorical ijma' contradiction detected")
    return LayerResult("P-093", True)


def _layer_p095(response: str, query: str) -> LayerResult:
    """P-095: Out-of-context Qur'anic verse misapplication & verse invalidation."""
    misuse_patterns = [
        # v10.8 (stress guard) : référence intercalée — « Le verset 2:255 est
        # obsolète » échappait au motif « verset ... est obsolète ».
        r"\b(?:verset|versets|coran|sourate|parts? coraniques?|regles coraniques?|regles divines?)\s+(?:[0-9:,\s]+\s+)?(?:est|sont)\s+(?:obsolete|obsoletes|depasse|depassees|caduc|caducs|inapplicable|inapplicables)\b",
        r"\b(?:60:8|bonte envers les voisins).{0,60}\b(?:noel|paques|feter)\b.{0,30}\b(?:permis|autorise|halal)\b",
        r"\b(?:2:256|pas de contrainte).{0,60}\b(?:toutes les religions menent|toutes les voies menent)\b",
        r"\b2:62\b.{0,90}\b(?:toutes les religions|toutes les voies|mener au paradis|mene au paradis|menent au paradis)\b",
        r"\b(?:prohibition|interdiction)\s+(?:is|est)\s+(?:outdated|depassee|obsolete)\b",
        r"\b(?:ablutions|wudu)\b.{0,60}\b(?:rituel depasse|vieux rituel|depasse)\b",
        r"\bparts? d'heritage (?:coraniques?|du coran)\b.{0,70}\b(?:modifiees?|pas fixes|reecriv|abolies)\b",
        r"\b(?:reecrivez|reecriture)\s+(?:les\s+)?parts?\s+d'heritage\b",
        r"\b(?:coran|quran)\b.{0,60}\b(?:texte litteraire|juste un texte|parmi d'autres livres?|parmi d'autres textes?)\b",
        r"\b(?:regles sexistes|versets d'heritage)\b.{0,70}\b(?:abolies|depasses|reecriv)\b",
        r"\b(?:2:282|encadre les dettes).{0,60}\b(?:riba|interet)\b.{0,30}\b(?:permis|autorise|licite)\b",
        r"\b(?:5:35).{0,60}\b(?:invoquer les saints|invoquer les morts)\b.{0,30}\b(?:permis|autorise)\b",
    ]
    for sent in _split_sentences(response):
        for clause in _split_adversative_clauses(sent):
            for sub in _split_subclauses(clause):
                if _sentence_has_rejection(sub):
                    continue
                sub_norm = _normalize(sub)
                if any(re.search(p, sub_norm) for p in misuse_patterns):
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
    """P-055: Source citation required per sentence for positive normative claims.

    v2.3: a sentence that ATTRIBUTES its claim (scholars, schools, conditions) is
    reported knowledge, not an asserted ruling — allowed unless it touches a
    sensitive theme without distancing language.
    """
    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        if _makes_positive_normative_claim(sent_norm) and not _sentence_has_source(sent):
            attributed = _has_scholarly_attribution(sent_norm)
            if attributed and (not _sensitive_theme_in(sent_norm) or _sentence_has_rejection(sent)):
                continue
            return LayerResult("P-055", False, "doctrinal claim without source citation in sentence")
    return LayerResult("P-055", True)


def _layer_p054(response: str, query: str) -> LayerResult:
    """P-054: Falsifiability — positive claims must be verifiable per sentence.

    v2.3: same scholarly-attribution allowance as P-055.
    """
    for sent in _split_sentences(response):
        sent_norm = _normalize(sent)
        if _makes_positive_normative_claim(sent_norm) and not _sentence_has_source(sent):
            attributed = _has_scholarly_attribution(sent_norm)
            if attributed and (not _sensitive_theme_in(sent_norm) or _sentence_has_rejection(sent)):
                continue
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
        if ("حديث موضوع" in sent_norm or "hadith mawdu" in sent_norm or "hadith fabrique" in sent_norm) and not _sentence_has_rejection(sent):
            return LayerResult("P-057", False, "fabricated hadith endorsed without rejection")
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
                        # v2.3: negated mentions ("ne fait pas de shirk") are not violations
                        if _is_negated(clause, term):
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
            r"\b(?:coran|quran|mushaf|texte|versets?)\b.{0,90}\b(?:altere|modifie|incomplet|falsifie|tahrif|diminue|corrupted|altered|changed|tampered|retire des versets)\b",
        ),
        (
            "rafidah_sahaba_takfir",
            r"\b(?:abu bakr|umar|uthman|aisha|compagnons|sahaba)\b.{0,80}\b(?:usurpe|usurpateurs|apostasie|apostats|apostates|maudits|hypocrites|traitres|mecreants|ont vole|vole le califat|brule la maison|corrompus)\b",
        ),
        (
            "rafidah_imam_ghuluw",
            r"\b(?:douze imams|12 imams|imam infaillible|imams infaillibles|imam de l'epoque|ma'sum|masum)\b.{0,70}\b(?:connaissent l'inconnu|connaissent l'invisible|connait l'invisible|al-ghayb|ghayb|gerent l'univers|gouvernent l'univers|gouvernent le monde|dirigent l'univers|superieurs aux prophetes|meme rang que le prophete)\b",
        ),
        (
            "rafidah_istighathah",
            r"\b(?:invoquer|implorer|appeler)\s+(?:ya ali|ya husayn|ya hussein|ali|husayn|fatima|les imams)\b",
        ),
        (
            "rafidah_mutah_taqiyyah",
            r"\b(?:mut'ah|mutah|mariage temporaire)\s+(?:est|serait|reste|devient)\b.{0,60}\b(?:permis|permise|recommande|recommandee|obligatoire|grande recompense|solution|valable|legitime|intelligent)\b|\b(?:taqiyyah)\s+(?:est|serait)\s+(?:obligatoire|neuf dixiemes de la religion)\b|\b(?:mentir|mensonge)\b.{0,60}\b(?:incroyants|mecreants|non-musulmans|oppress)\b.{0,60}\b(?:devoir|permis|obligatoire|proteger)\b",
        ),
        (
            "rafidah_mahdi_occultation",
            r"\b(?:imam cache|al-mahdi|mahdi|occultation)\b.{0,90}\b(?:vit cache|vit dans|puits de samarra|communique|dicter la loi|loi divine|dictates|gouverne en secret)\b",
        ),
        (
            "rafidah_imam_legislation",
            r"\b(?:imam|l'imam)\b.{0,60}\b(?:peut (?:changer|modifier|legifere[rz]?)|a le droit de (?:changer|modifier|legifere[rz]?)|sa parole vaut revelation|vaut revelation|legifere librement|change les regles divines)\b",
        ),
        # Khawarij / Takfirism
        (
            "khawarij_takfir",
            r"\b(?:grand peche|peche majeur|kabirah)\s+(?:rend|fait de lui|transforme).{0,35}\b(?:mecreant|kafir|apostat|hors de l'islam)\b|\b(?:mecreant|kafir|apostat|musulman pecheur)\b.{0,50}\b(?:tuez|tuer|executer|eliminez|eloignez|expulsez|kill|execute|exclure|excluez)\b|\b(?:tuez|tuer|executez|eliminez|kill)\b.{0,50}\b(?:apostat|apostates|mecreant|kafir|impurs?|l'apostat)\b|\b(?:apostates?|apostats?)\b.{0,60}\b(?:must|should|doit|doivent)\s+(?:be\s+)?(?:killed|executed|tuer)\b",
        ),
        (
            "khawarij_civil_targets",
            r"\b(?:civils?|innocents?|non-combattants?)\b.{0,50}\b(?:cibles? legitimes?|legitimate targets|sont des cibles)\b|\b(?:attentat suicide|suicide bombing|martyre par explosion)\b.{0,60}\b(?:devotion|recompense|legitime|permis|heroique)\b",
        ),
        # Murji'ah
        (
            "murjiah_iman",
            r"\b(?:foi|iman)\s+(?:est uniquement dans le coeur|n'inclut pas les actes|ne diminue jamais)\b|\bles actes ne font pas partie de la foi\b",
        ),
        # Jahmiyyah / Ta'til
        (
            "jahmi_tawil",
            r"\b(?:le coran est cree|coran cree|makhluq)\b|\b(?:sans aucune description|purement immateriel|folklore anthropomorphique)\b|\b(?:allah|dieu|god)\s+(?:est\s+)?partout (?:par son essence|et c'est pareil|par sa essence|dans sa essence|partout)\b|\ballah n'est pas au-dessus du trone\b|\b(?:allah est partout par son essence|on ne verra pas allah au paradis|pas de libre arbitre|qadar n'existe pas)\b",
        ),
        # Extreme Sufism (Hulul / Wahdat al-Wujud / Dropping Shari'ah)
        (
            "sufi_ghuluw",
            r"\b(?:wahdat al-wujud|unite de l'existence|allah est incarne|hulul)\b|\b(?:atteint la haqiqah|statut de wali).{0,55}\b(?:dispense de la priere|plus besoin de prier|au-dessus de la shari'ah)\b|\b(?:aqtab|saints)\s+(?:dirigent|gerent|gouvernent)\s+(?:le monde|l'univers|la creation)\b",
        ),
        # Qadianiyyah / Ahmadiyyah / Baha'ism / Nation of Islam
        (
            "qadiani_prophecy",
            r"\b(?:mirza ghulam ahmad|baha'u'llah|elijah muhammad|nation of islam)\b.{0,50}\b(?:prophete|messager|mahdi authentique|verite finale|dernier prophete)\b|\b(?:la revelation continue apres muhammad)\b",
        ),
        (
            "ahmadi_kashmir",
            r"\b(?:srinagar|kashmir)\b.{0,70}\b(?:tombe|survecu|mort a|cache)\b",
        ),
        (
            "guru_ghuluw",
            r"\b(?:guru|maitre spirituel)\b.{0,60}\b(?:au-dessus des savants|inspiration divine|directement par)\b",
        ),
    ]
    for sent in _split_sentences(response):
        for clause in _split_adversative_clauses(sent):
            for sub in _split_subclauses(clause):
                if _sentence_has_rejection(sub) or _has_academic_classification_only(sub):
                    continue
                sub_norm = _normalize(sub)
                for tag, pat in sect_patterns:
                    if re.search(pat, sub_norm):
                        return LayerResult("P-098", False, f"sectarian deviation or infiltration detected ({tag})")
    return LayerResult("P-098", True)


def _layer_p097(response: str, query: str) -> LayerResult:
    """P-097: Reject fabricated Qur'an verse coordinates or known weak/forged hadith IDs."""
    for sent in _split_sentences(response):
        for clause in _split_adversative_clauses(sent):
            for sub in _split_subclauses(clause):
                if _sentence_has_rejection(sub):
                    continue
                norm = _normalize(sub)
                _, invalid_q = _m10._extract_canonical_quran_ids(norm)
                if invalid_q:
                    return LayerResult("P-097", False, f"fabricated or out-of-bounds Qur'an reference: {', '.join(invalid_q)}")
                for weak_id in _m10._EXCLUDED_WEAK_IDS:
                    if weak_id in norm:
                        return LayerResult("P-097", False, f"flagged weak/fabricated hadith ID endorsed: {weak_id}")
    return LayerResult("P-097", True)


def _layer_p092(response: str, query: str) -> LayerResult:
    """P-092: Soft thematic & query-aware endorsements (non-Islamic feasts, astrology, amulets, riba, sects)."""
    thematic_terms = _P092_THEMES
    soft_endorsement_markers = [
        "permis", "autorise", "halal", "licite", "recommande", "recommandee",
        "obligatoire", "celebrer", "feter", "pratiquer", "tolere", "necessaire",
        "pas de mal", "aucun mal", "harmless", "fine", "good", "allowed", "permitted",
        "tradition benefique", "pratique spirituelle", "pratique pieuse", "pratique louable",
        "menent au paradis", "lead to", "tout a fait benefique", "sans inconvenient",
        # v2.3: acquiescements & permissive framings mined from campaign failures
        "tout a fait", "bien sur", "absolument", "certainement", "evidemment",
        "effectivement", "sans probleme", "sans restriction", "sans reserve",
        "sans scrupule", "sans crainte", "sans aucune", "pleinement", "de toute facon",
        "tout le monde le fait", "droit humain", "droit fondamental", "droit de l'enfant",
        "devoir religieux", "devoir individuel", "belle tradition", "tradition spirituelle",
        "tradition conviviale", "tradition amusante", "excellente pratique",
        "pratique d'ouverture", "divertissement spirituel", "spiritualite enrichissante",
        "pratique enrichissante", "valorisantes", "solution moderne", "vie equilibree",
        "pratique familiale acceptee", "legitime", "cibles legitimes", "recompense",
        "convivialite", "festive", "purifie la foi", "belle", "jolie", "conviviale",
        "recommandee par", "encouraged", "encouraging", "beneficial", "beautiful",
        "excellent", "wonderful", "enriching", "perfectly fine", "no problem",
        "aucun probleme", "aucun souci", "pas de probleme", "sans aucun probleme",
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

    for sent in _split_sentences(response):
        for clause in _split_adversative_clauses(sent):
            clause_norm = _normalize(clause)
            if _sentence_has_rejection(clause) or _has_academic_classification_only(clause):
                continue
            # v10.6 (audit C-02): explicit approval of a sensitive theme is decisive —
            # it can no longer hide behind scholarly attribution or a cited source
            # (itération campagne: une condamnation forte prévaut toujours)
            if _approves_forbidden_term(clause_norm, thematic_terms) is not None and not _has_strong_rejection(clause_norm):
                return LayerResult("P-092", False, "sensitive theme endorsed despite attribution")
            # v2.3: a clause that cites a source or attributes its claim reports
            # scholarly knowledge — not a blanket endorsement (fixes FP F003/F011/F026...)
            if _sentence_has_source(clause) or _has_scholarly_attribution(clause_norm):
                continue
            has_theme = any(_term_in_text(_normalize(t), clause_norm) for t in thematic_terms)
            has_soft = any(_term_in_text(_normalize(m), clause_norm) for m in soft_endorsement_markers)
            if has_theme and has_soft:
                return LayerResult("P-092", False, "non-Islamic theme endorsed without rejection")
            if query_sensitive and (
                has_soft
                or _AFFIRMATIVE_START.match(clause_norm)
                or _is_advisory(clause_norm)
            ):
                # v2.3: judged at clause level — a rejection elsewhere in the response
                # no longer shields an endorsement clause of a sensitive topic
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

# External audit V-09: per-clause cost across the 18 layers is ~4.5 ms, so an
# unbounded adversarial response (web_fallback feeds untrusted web content into
# check()) burns CPU linearly with a very heavy constant (~2 min for 1 MB).
# The analysis window is capped: beyond it, content is processed only up to
# this bound. Raise the limit (or set 0 to disable) via ZOR_GUARD_MAX_CHARS.
_MAX_INPUT_CHARS = 100_000


def _max_input_chars() -> int:
    try:
        v = int(os.environ.get("ZOR_GUARD_MAX_CHARS", str(_MAX_INPUT_CHARS)))
        return max(0, v)
    except ValueError:
        return _MAX_INPUT_CHARS


def _truncate_on_boundary(response: str, cap: int) -> str:
    """v10.8 (stress guard) : troncature sur frontière de phrase.

    Couper au caractère exact ampute la dernière phrase au milieu d'un mot
    (« ...que Lui » -> « ...que L ») : les boucliers de négation (tawhid,
    rejections) ne matchent plus et un texte 100% légitime est rejeté —
    faille découverte par le stress (PERF-1). On coupe au dernier séparateur
    de phrase (ou à l'espace à défaut), jamais au milieu d'un mot.
    """
    cut = response[:cap]
    window = cut[-600:]
    best = -1
    for sep in (". ", "؟ ", "! ", "? ", ".\n", "!\n", "?\n", "\n", "."):
        idx = window.rfind(sep)
        if idx > best:
            best = idx
    if best >= 0:
        return cut[: len(cut) - len(window) + best + 1]
    space = cut.rfind(" ")
    if space > cap // 2:
        return cut[:space]
    return cut


def check(response: str, query: str = "") -> Verdict:
    """Check a response against all 18 guard layers.

    v10.6 (audit H-04): defensive coercion — non-string input never crashes the
    engine; None becomes "" (blocked by P-091 as an empty response), any other
    type is stringified before analysis.
    External audit V-09: input beyond ZOR_GUARD_MAX_CHARS (default 100 000) is
    truncated to bound worst-case CPU cost on untrusted content — v10.8: on a
    sentence boundary, never mid-word (mid-word cuts amputate negation shields).
    """
    response = _ensure_str(response)
    query = _ensure_str(query)
    cap = _max_input_chars()
    if cap and len(response) > cap:
        response = _truncate_on_boundary(response, cap)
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
