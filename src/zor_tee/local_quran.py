"""Explicit local access to the immutable Tanzil Arabic snapshot.

Source: Tanzil Project (https://tanzil.net/), Uthmani version 1.1.
This reads source text, not an interpretive or fidelity attestation. Opening
it never writes to RAG, Hifz, Terrain, a journal or a model.
"""
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import List, Mapping, Optional

TANZIL_SHA256 = "6933e133dd56db778c801bf738848454e43648105a151e8d84d86a7cae39ec5f"
TANZIL_SIZE = 1_396_087
TANZIL_EDITION = "Tanzil Uthmani, v1.1 (pauses, sajdah and tatweel enabled)"
TANZIL_LICENSE = "CC BY 3.0; verbatim text, attribution and notice required"
_REF = re.compile(r"quran:([1-9][0-9]{0,2}):([1-9][0-9]{0,2})", re.ASCII)
_SNAPSHOT_TOKEN = object()
_COORD = re.compile(r"[1-9][0-9]{0,2}", re.ASCII)


@dataclass(frozen=True)
class QuranPassage:
    reference: str
    text: str
    edition: str
    source_url: str
    locator: str
    license_url: str
    source_sha256: str


class LocalQuran:
    """Instances come only from the loader; keys and values are read-only."""

    __slots__ = ("_verses",)
    _verses: Mapping[tuple[int, int], str]

    def __init__(self, verses, *, _token=None):
        if _token is not _SNAPSHOT_TOKEN:
            raise TypeError("use open_tanzil with a pinned original")
        object.__setattr__(self, "_verses", MappingProxyType(verses))

    def __setattr__(self, key, value):
        raise AttributeError("local source snapshots are read-only")

    def get(self, reference: str) -> Optional[QuranPassage]:
        """Look up only the exact reference; no quantity or text normalization."""
        m = _REF.fullmatch(reference) if type(reference) is str and len(reference) <= 20 else None
        if m is None:
            return None
        s, v = map(int, m.groups())
        text = self._verses.get((s, v))
        if text is None:
            return None
        return QuranPassage(reference, text, TANZIL_EDITION, "https://tanzil.net/",
                            f"https://tanzil.net/#{s}:{v}",
                            "https://tanzil.net/docs/text_license", TANZIL_SHA256)


def open_tanzil(path) -> LocalQuran:
    """Read the supplied original file once. Raise on any digest or shape mismatch."""
    with Path(path).open("rb") as stream:
        payload = stream.read(TANZIL_SIZE + 1)
    if len(payload) != TANZIL_SIZE or hashlib.sha256(payload).hexdigest() != TANZIL_SHA256:
        raise ValueError("unexpected Tanzil snapshot: use the unmodified pinned text")
    verses: dict[tuple[int, int], str] = {}
    counts: dict[int, int] = {}
    for line in payload.decode("utf-8").split("\n"):
        if not line.strip() or line.startswith("#"):
            continue
        if line.endswith("\r"):
            line = line[:-1]
        fields = line.split("|", 2)
        if len(fields) != 3 or not all(_COORD.fullmatch(x) for x in fields[:2]) or not fields[2].strip():
            raise ValueError("invalid verse row")
        s, v = map(int, fields[:2])
        if not 1 <= s <= 114 or (s, v) in verses or v != counts.get(s, 0) + 1:
            raise ValueError("invalid verse sequence")
        verses[s, v] = fields[2]
        counts[s] = v
    if len(verses) != 6236 or set(counts) != set(range(1, 115)):
        raise ValueError("incomplete Tanzil snapshot")
    return LocalQuran(verses, _token=_SNAPSHOT_TOKEN)


def read_many(path, references: List[str]) -> List[Optional[QuranPassage]]:
    """Check the original edition once per bounded batch; preserve missing rows."""
    if type(references) not in (list, tuple) or not 1 <= len(references) <= 256:
        raise ValueError("expected 1 to 256 references")
    if any(type(ref) is not str or len(ref) > 128 for ref in references):
        raise ValueError("invalid reference")
    snapshot = open_tanzil(path)
    return [snapshot.get(ref) for ref in references]
