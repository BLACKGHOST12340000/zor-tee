"""M10 module: check if a query/response is covered by the M10 corpus.

Coverage is determined by keyword-to-textid mapping with word boundaries.
The full corpus (25,055 fiches, N1-N4) is shipped as m10_corpus.json.
"""

import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from typing import List, Set

_ZW_CHARS = {"\u200b", "\u200c", "\u200d", "\u2060", "\ufeff", "\u00ad"}


def _strip_invisible(text: str) -> str:
    return "".join(c for c in text if c not in _ZW_CHARS)


def _normalize(text: str) -> str:
    text = _strip_invisible(text)
    nfkd = unicodedata.normalize("NFKD", text.lower())
    stripped = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", stripped).strip()


# Load the full M10 corpus
_CORPUS_PATH = os.path.join(os.path.dirname(__file__), "m10_corpus.json")
_VALID_TEXTIDS: Set[str] = set()
if os.path.exists(_CORPUS_PATH):
    with open(_CORPUS_PATH, "r", encoding="utf-8") as f:
        _corpus = json.load(f)
    if isinstance(_corpus, list):
        _VALID_TEXTIDS = set(_corpus)
    elif isinstance(_corpus, dict):
        _VALID_TEXTIDS = set(_corpus.get("textids", []))

# Keyword to textid mapping (representative subset + collection-level)
_KEYWORD_MAP: dict = {
    "tawhid": ["quran:2:256", "quran:1:1"],
    "voisin": ["quran:60:8"],
    "priere": ["quran:2:256", "bukhari:1"],
    "shirk": ["quran:2:256"],
    "bidah": ["bukhari:1"],
    "prophete": ["muslim:0"],
    "divergence": ["quran:2:256"],
    "voisinage": ["quran:60:8"],
    "croyants": ["quran:3:28"],
    "fasting": ["quran:2:256"],
    # Collection-level keywords
    "bukhari": ["bukhari:1", "bukhari:2", "bukhari:3"],
    "muslim": ["muslim:0"],
    "abu dawud": ["abudawud:1"],
    "tirmidhi": ["tirmidhi:1"],
    "nasai": ["nasai:1"],
    "ibn majah": ["ibnmajah:1"],
    "ahmad": ["ahmad:1"],
    "malik": ["malik:1"],
    "tafsir": ["tafsir:saadi:1:1"],
    "coran": ["quran:1:1", "quran:2:256"],
    "quran": ["quran:1:1", "quran:2:256"],
    "sounnah": ["bukhari:1", "muslim:0"],
    "sunnah": ["bukhari:1", "muslim:0"],
}


@dataclass
class M10Result:
    """Result of M10 coverage check."""
    covered: bool
    textids: List[str] = field(default_factory=list)
    coverage_rate: float = 0.0


def _word_match(keyword: str, text: str) -> bool:
    """Check if keyword appears as a whole word in text (word boundaries)."""
    pattern = r"\b" + re.escape(_normalize(keyword)) + r"\b"
    return re.search(pattern, text) is not None


def coverage(query: str, response: str = "") -> M10Result:
    """Check if a query/response is covered by M10.

    Args:
        query: The question being asked.
        response: The response to check (optional).

    Returns:
        M10Result with covered status, matching textids.
    """
    text = _normalize(query + " " + response)
    matches: Set[str] = set()

    for keyword, textids in _KEYWORD_MAP.items():
        if _word_match(keyword, text):
            matches.update(textids)

    # Also check if any textid from the corpus is explicitly mentioned
    for tid in _VALID_TEXTIDS:
        if tid in text:
            matches.add(tid)

    valid_matches = sorted(matches & _VALID_TEXTIDS)
    covered = len(valid_matches) > 0

    # Real coverage: 1.0 if covered by at least one valid textid, 0.0 otherwise
    coverage_rate = 1.0 if covered else 0.0

    return M10Result(
        covered=covered,
        textids=valid_matches,
        coverage_rate=coverage_rate,
    )
