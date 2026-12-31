"""Read-only observation of common named hadith citations.

A mention does not establish an edition, authenticity, fidelity, or even
membership of M10. Only the named collections below are handled here.
"""
import re
from typing import Tuple

from ._textnorm import normalize

# Capture the entire numeric label. Never turn an edition house number,
# book/number coordinate, range or shorthand list into the first item.
_NAMED_HADITH = re.compile(
    r"\b(?P<book>bukhari|boukhari|muslim|البخاري|مسلم|abu[ -]?dawud|اب[وي] داود|tirmidhi|الترمذي)(?:\s*[:\-]\s*|\s+)"
    r"(?:رقم\s+(?:الحديث\s+)?)?"
    r"(?P<number>[0-9]+[a-z]*)\b"
    r"(?:(?:\s*\(\s*(?P<bracket>[a-z])\s*\))"
    r"|(?:\s+(?P<suffix>[a-z])(?=\s*(?:$|[.,;:?!،؛؟)–—/]|-))))?"
    r"(?P<compound>(?:[.:/][0-9]+[a-z]*\b"
    r"|\s*[-–—]\s*[0-9]+[a-z]*\b"
    r"|\s*[:,/]\s*[0-9]+[a-z]*\b(?=\s*(?:$|[,;.?!)]|\b(?:sur|about|regarding|on)\b))"
    r"|\s+(?:et|and)\s+[0-9]+[a-z]*\b(?=\s*(?:$|[,;.?!)]|\b(?:sur|about|regarding|on)\b)))+)?"
)
_RANGE_SEPARATORS = str.maketrans({"–": "-", "—": "-"})


def observe_hadith_labels(text: str) -> Tuple[Tuple[str, ...], Tuple[str, ...]]:
    """Return single labels and whole compound labels, each deduplicated.

    Compound labels are for diagnostics/index lookup as whole strings.
    No range is expanded and no locator is translated to a global number.
    """
    if not isinstance(text, str) or not text:
        return (), ()
    exact = set()
    compound = set()
    for match in _NAMED_HADITH.finditer(normalize(text)):
        book, number = match.group("book", "number")
        if book in ("boukhari", "البخاري"):
            book = "bukhari"
        elif book == "مسلم":
            book = "muslim"
        elif book in ("tirmidhi", "الترمذي"):
            book = "tirmidhi"
        elif book not in ("muslim", "bukhari"):
            book = "abudawud"
        number += match.group("suffix") or match.group("bracket") or ""
        tail = match.group("compound")
        if tail:
            tail = tail.translate(_RANGE_SEPARATORS)
            tail = re.sub(r"\s*([-.:/,])\s*", r"\1", tail)
            compound.add(f"{book}:{number}{tail}")
        else:
            exact.add(f"{book}:{number}")
    return tuple(sorted(exact)), tuple(sorted(compound))


def named_hadith_mentions(text: str) -> Tuple[str, ...]:
    """Return single named labels, not a truncated part of a compound label."""
    return observe_hadith_labels(text)[0]
