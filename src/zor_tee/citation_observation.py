"""Read-only observation of common named hadith citations.

A mention is not an accepted M10 reference, does not establish an edition
or authenticity, and may not authorize an answer or any learning. This
small diagnostic deliberately supports only the named collections below.
"""
import re
from typing import Tuple

_NAMED_HADITH = re.compile(
    r"\b(bukhari|boukhari|muslim)(?:\s*[:\-]\s*|\s+)([0-9]{1,6}[a-z]?)"
    r"(?![a-z0-9]|\s*[-–]\s*[0-9])\b",
    re.IGNORECASE,
)


def named_hadith_mentions(text: str) -> Tuple[str, ...]:
    """Return literal collection/number mentions; do not expand ranges."""
    if not isinstance(text, str) or not text:
        return ()
    found = set()
    for match in _NAMED_HADITH.finditer(text):
        collection, number = match.group(1).lower(), match.group(2).lower()
        if collection == "boukhari":
            collection = "bukhari"
        found.add(f"{collection}:{number}")
    return tuple(sorted(found))
