"""Explicit host-only revalidation of an admitted preference before use.

Archived proofs and rights identifiers are comparisons, never authorities.
This API neither rewrites a record nor loads a dataset or trains a model.
"""

from datetime import datetime, timezone
import json
import os
import stat
from typing import Optional

from .dataset_admission import admit_preference

_MAX_DOCUMENT_BYTES = 1_048_576
_SCHEMA = "zor-tee.attested-preference.v1"
_ENVELOPE = frozenset({
    "schema", "pair", "chosen_proof", "rejected_proof",
    "chosen_rights_review_id", "rejected_rights_review_id",
})
_PAIR = frozenset({
    "pair_id", "question", "chosen", "rejected", "chosen_source_ids", "gate_p035_passed", "created",
})
_PROOF = frozenset({"request", "state", "evidence"})
_REQUEST = frozenset({"question", "answer", "reference"})
_EVIDENCE = frozenset({"reference", "source_id", "edition", "locator", "evidence_id", "authenticated"})


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate keys")
        result[key] = value
    return result


def _invalid_constant(_):
    raise ValueError("non-JSON numeric constant")


def _read_document(path):
    # The path belongs to the host. Validate the opened object, then bound the
    # actual read even when a regular file changes size.
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(_MAX_DOCUMENT_BYTES + 1)
    finally:
        os.close(fd)
    if not raw or len(raw) > _MAX_DOCUMENT_BYTES:
        return None
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys,
                      parse_constant=_invalid_constant)


def _exact_keys(obj, keys):
    return type(obj) is dict and obj.keys() == keys


def _text(value):
    if type(value) is not str or not value.strip():
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _created(value):
    if not _text(value) or len(value) > 32:
        return False
    try:
        instant = datetime.fromisoformat(value)
    except ValueError:
        return False
    # Match the emitted UTC representation. A well-formed date is not proof
    # that the record is fresh or that a right is still in force.
    return instant.tzinfo == timezone.utc and instant.isoformat() == value


def _bound_proof(proof, question, answer, state):
    if not _exact_keys(proof, _PROOF) or proof["state"] != state:
        return False
    request, evidence = proof["request"], proof["evidence"]
    return (
        _exact_keys(request, _REQUEST) and _exact_keys(evidence, _EVIDENCE)
        and request["question"] == question and request["answer"] == answer
        and _text(request["reference"])
        and evidence["reference"] == request["reference"]
        and evidence["authenticated"] is True
        and all(_text(evidence[key]) for key in ("source_id", "edition", "locator", "evidence_id"))
    )


def _well_formed(document):
    if not _exact_keys(document, _ENVELOPE) or document["schema"] != _SCHEMA:
        return False
    pair = document["pair"]
    if (not _exact_keys(pair, _PAIR) or pair["gate_p035_passed"] is not True
            or not all(_text(pair[key]) for key in ("pair_id", "question", "chosen", "rejected"))
            or not _created(pair["created"])
            or not all(_text(document[key]) for key in ("chosen_rights_review_id", "rejected_rights_review_id"))):
        return False
    chosen, rejected = document["chosen_proof"], document["rejected_proof"]
    return (
        _bound_proof(chosen, pair["question"], pair["chosen"], "conforme")
        and _bound_proof(rejected, pair["question"], pair["rejected"], "contradictoire")
        and pair["chosen_source_ids"] == [chosen["request"]["reference"]]
    )


def revalidate_attested_preference(
    path, *, validator=None, rights_review=None, require_coverage=True, coverage_review=None,
) -> Optional[dict]:
    """Return the unchanged admitted envelope after fresh host reviews, or None.

    Only the strict attested-preference.v1 JSON object is accepted. Callbacks
    belong to trusted host configuration and enforce their own deadlines.
    Admission repeats the two exact fidelity decisions, the default independent
    coverage review of the chosen answer and the two current rights reviews. The archived proofs and both rights IDs must match those
    decisions, including source, edition and locator. Renewal with a different
    ID or proof needs a new admission; a refusal leaves the file untouched.

    Consume the returned snapshot only for the host operation just reviewed;
    it is not a lasting authorization or a fallback for legacy archives.
    """
    if not callable(validator) or not callable(rights_review):
        return None
    try:
        document = _read_document(path)
        if not _well_formed(document):
            return None
        pair = document["pair"]
        fresh = admit_preference(
            pair["question"], pair["chosen"], pair["rejected"],
            chosen_reference=document["chosen_proof"]["request"]["reference"],
            rejected_reference=document["rejected_proof"]["request"]["reference"],
            validator=validator, rights_review=rights_review,
            require_coverage=require_coverage, coverage_review=coverage_review,
        )
        if fresh is None:
            return None
        # Reuse admission's pair identity and fully derived metadata. The only
        # nondeterministic field is the newly created timestamp: the archived
        # timestamp was validated, and does not decide proof or permissions.
        equivalent = all(
            value == fresh["pair"][key] for key, value in pair.items() if key != "created"
        ) and all(
            value == fresh[key] for key, value in document.items() if key != "pair"
        )
        return document if equivalent else None
    except Exception:
        # No parser or callback diagnostics (or unverified data) are exposed.
        return None
