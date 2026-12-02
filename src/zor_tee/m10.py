"""M10 module: check if a query/response is covered by the M10 corpus.

Coverage is determined by keyword-to-textid mapping with word boundaries.

IMPORTANT: The coverage_rate returned is a DECLARATIVE indicator, not a
measured rate computed from a live corpus. The embedded keyword map is a
representative subset; the full 25,055-fiche M10 corpus (N1-N4) is not
shipped with this package. Use coverage_rate as a reference value only.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from typing import List, Set


_ZW_CHARS = {
    "\u200b", "\u200c", "\u200d", "\u2060", "\ufeff", "\u00ad",
}


def _strip_invisible(text: str) -> str:
    return "".join(c for c in text if c not in _ZW_CHARS)


def _normalize(text: str) -> str:
    text = _strip_invisible(text)
    nfkd = unicodedata.normalize("NFKD", text.lower())
    stripped = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", stripped).strip()


# Valid textids in the M10 corpus (subset used for matching)
_VALID_TEXTIDS: Set[str] = {
    "quran:60:8", "quran:5:51", "quran:3:28", "quran:2:256", "quran:109:1-5",
    "bukhari:1-3", "bukhari:hadith-45", "muslim:hadith-12", "muslim:hadith-88",
    "quran:2:282", "quran:4:59", "quran:5:48",
    "quran:112:1-4", "quran:2:43", "quran:93:6-10", "quran:2:220",
    "quran:2:183", "quran:2:277", "quran:9:60", "quran:4:48", "quran:4:116",
    "quran:16:43", "quran:2:220", "quran:93:6-10",
}

# Keyword to textid mapping (representative subset, not the full 25,055-fiche corpus)
_KEYWORD_MAP: dict = {
    "tawhid": ["quran:112:1-4", "quran:2:256"],
    "voisin": ["quran:60:8"],
    "orphelin": ["quran:93:6-10", "quran:2:220"],
    "jeune": ["quran:2:183"],
    "priere": ["quran:2:43", "bukhari:1-3"],
    "aumone": ["quran:2:277", "quran:9:60"],
    "shirk": ["quran:4:48", "quran:4:116"],
    "bidah": ["bukhari:hadith-45"],
    "prophete": ["muslim:hadith-12"],
    "divergence": ["quran:4:59"],
    "voisinage": ["quran:60:8"],
    "proverbe": ["quran:5:51"],
    "croyants": ["quran:3:28"],
    "jeûne": ["quran:2:183"],
    "fasting": ["quran:2:183"],
}

# Declarative coverage rate of the full M10 corpus (N1-N4 indexed).
# NOT computed from this embedded subset — reference value only.
DECLARATIVE_COVERAGE_RATE = 0.969


@dataclass
class M10Result:
    """Result of M10 coverage check."""
    covered: bool
    textids: List[str] = field(default_factory=list)
    coverage_rate: float = 0.0  # Declarative indicator, not measured


def _word_match(keyword: str, text: str) -> bool:
    """Check if keyword appears as a whole word in text (word boundaries).

    Prevents substring false positives: 'jeunesse' does not match 'jeune'.
    """
    pattern = r"\b" + re.escape(_normalize(keyword)) + r"\b"
    return re.search(pattern, text) is not None


def coverage(query: str, response: str = "") -> M10Result:
    """Check if a query/response is covered by M10.

    Args:
        query: The question being asked.
        response: The response to check (optional).

    Returns:
        M10Result with covered status, matching textids, and declarative
        coverage_rate (reference value, not measured from a live corpus).
    """
    text = _normalize(query + " " + response)
    matches: Set[str] = set()

    for keyword, textids in _KEYWORD_MAP.items():
        if _word_match(keyword, text):
            matches.update(textids)

    valid_matches = sorted(matches & _VALID_TEXTIDS)
    covered = len(valid_matches) > 0

    return M10Result(
        covered=covered,
        textids=valid_matches,
        coverage_rate=DECLARATIVE_COVERAGE_RATE,
    )