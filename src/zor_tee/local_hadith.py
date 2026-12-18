"""Opt-in exact passages from a host-reviewed, SHA-256-pinned local catalogue.

The digest binds the supplied bytes, not the accuracy of the edition or of a
claim about it. The host must review provenance and rights before pinning.
No network queries, index fallback, learning, or automatic activation.
"""
import hashlib
import json
import re
from pathlib import Path
from types import MappingProxyType
from typing import Callable, Optional

from .host_observation import MAX_LABEL, MAX_PASSAGE, Passage
from .source_fidelity import SourceEvidence

MAX_CATALOGUE_BYTES = 2 * 1024 * 1024
_REF = re.compile(r"(?:bukhari|muslim):[1-9][0-9]{0,5}[a-z]?", re.ASCII)
_DIGEST = re.compile(r"[a-f0-9]{64}", re.ASCII)
_FIELDS = {"reference", "text", "edition", "source_id", "locator"}


def _no_duplicate_keys(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("duplicate catalogue field")
        result[name] = value
    return result


def _valid_reference(value):
    return type(value) is str and len(value) <= 15 and _REF.fullmatch(value) is not None


def _text_field(value, limit):
    return (type(value) is str and 0 < len(value) <= limit and bool(value.strip())
            and all(not 0xD800 <= ord(char) <= 0xDFFF
                    and (ord(char) >= 32 or char in "\n\r\t")
                    for char in value))


def open_reviewed_hadith(
    path, *, expected_sha256: str
) -> Callable[[str], Optional[Passage]]:
    """Open a reviewed v1 manifest once and return a resolve_passage hook.

    Both inputs must be set out of band by the host administrator. A suffix is
    part of the reference, not an alias: 2699, 2699a and 2699b are distinct.
    An unknown reference returns None; an invalid catalogue raises ValueError.
    """
    if type(expected_sha256) is not str or not _DIGEST.fullmatch(expected_sha256):
        raise ValueError("a host-pinned catalogue digest is required")
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_CATALOGUE_BYTES + 1)
    if len(data) > MAX_CATALOGUE_BYTES or hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ValueError("unexpected hadith catalogue")
    try:
        registry = json.loads(data.decode("utf-8"), object_pairs_hook=_no_duplicate_keys)
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("invalid hadith catalogue") from exc
    if (type(registry) is not dict or set(registry) != {"version", "passages"}
            or type(registry["version"]) is not int or registry["version"] != 1
            or type(registry["passages"]) is not list or not registry["passages"]):
        raise ValueError("invalid hadith catalogue schema")
    entries = {}
    for row in registry["passages"]:
        if (type(row) is not dict or set(row) != _FIELDS
                or not _valid_reference(row["reference"])
                or not _text_field(row["text"], MAX_PASSAGE)
                or not all(_text_field(row[key], MAX_LABEL)
                           for key in ("edition", "source_id", "locator"))):
            raise ValueError("invalid hadith passage")
        ref = row["reference"]
        if ref in entries:
            raise ValueError("ambiguous hadith reference")
        entries[ref] = (row["text"], row["source_id"], row["edition"], row["locator"])
    table = MappingProxyType(entries)

    def resolve(reference):
        if not _valid_reference(reference) or reference not in table:
            return None
        text, source, edition, locator = table[reference]
        evidence = SourceEvidence(reference, source, edition, locator,
                                  f"sha256:{expected_sha256}:{reference}", True)
        return Passage(text, evidence)

    return resolve
