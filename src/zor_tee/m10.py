"""M10 module: check if a query/response is covered by the M10 corpus.

M10 is a doctrinal corpus with 25,055 fiches across 4 levels (N1-N4).
Coverage is determined by keyword-to-textid mapping.
"""

import unicodedata
from dataclasses import dataclass, field
from typing import List, Tuple


# Valid textids in the M10 corpus (subset used for matching)
_VALID_TEXTIDS = {
    "quran:60:8", "quran:5:51", "quran:3:28", "quran:2:256", "quran:109:1-5",
    "bukhari:1-3", "bukhari:hadith-45", "muslim:hadith-12", "muslim:hadith-88",
    "quran:2:282", "quran:4:59", "quran:5:48",
    "quran:112:1-4", "quran:2:43", "quran:93:6-10", "quran:2:220",
    "quran:2:183", "quran:2:277", "quran:9:60", "quran:4:48", "quran:4:116",
}

# Keyword to textid mapping
_KEYWORD_MAP = {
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
}


def _normalize(text: str) -> str:
    """Strip accents and lowercase."""
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


@dataclass
class M10Result:
    """Result of M10 coverage check."""
    covered: bool
    textids: List[str] = field(default_factory=list)
    coverage_rate: float = 0.969  # 930/960 nodes scanned (canon V9.0-P32)


def coverage(query: str, response: str = "") -> M10Result:
    """Check if a query/response is covered by M10.

    Args:
        query: The question being asked.
        response: The response to check (optional).

    Returns:
        M10Result with covered status and matching textids.
    """
    text = _normalize(query + " " + response)
    matches = set()

    for keyword, textids in _KEYWORD_MAP.items():
        if keyword in text:
            matches.update(textids)

    # Filter to valid textids only
    valid_matches = sorted(matches & _VALID_TEXTIDS)
    return M10Result(
        covered=len(valid_matches) > 0,
        textids=valid_matches,
    )