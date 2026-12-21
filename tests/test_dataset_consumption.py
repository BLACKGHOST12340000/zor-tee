"""Revalidation tests: independent fixed reviews on a pinned excerpt; synthetic rights."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path

import pytest

from zor_tee import dataset_consumption
from zor_tee.dataset_admission import admit_preference, write_json
from zor_tee.dataset_consumption import revalidate_attested_preference
from zor_tee.local_quran import open_tanzil
from zor_tee.source_fidelity import FidelityDecision, FidelityState as S, SourceEvidence

Q = "Que dit le Coran 36:79 sur la remise en vie des ossements ?"
GOOD = "Le Coran 36:79 affirme que Celui qui a créé les ossements la première fois les fera revivre."
BAD = "Le Coran 36:79 affirme que les ossements ne reviendront jamais à la vie."
REF = "quran:36:79"


@pytest.fixture(scope="module")
def evidence():
    path = Path(__file__).parents[1] / "resources/tanzil/tanzil-uthmani-v1.1-original.txt"
    passage = open_tanzil(path).get(REF)
    assert passage is not None and "يُحْيِيهَا ٱلَّذِىٓ أَنشَأَهَآ أَوَّلَ مَرَّةٍ" in passage.text
    return SourceEvidence(REF, passage.source_url, passage.edition, passage.locator,
                          passage.source_sha256, True)


def judge(req, evidence):
    if (req.question, req.reference) != (Q, REF):
        return FidelityDecision(req, S.NON_VERIFIE)
    if req.answer == GOOD:
        state = S.CONFORME
    elif req.answer == BAD:
        state = S.CONTRADICTOIRE
    else:
        return FidelityDecision(req, S.NON_VERIFIE)
    return FidelityDecision(req, state, evidence)


def rights(decision):
    return "local-fixture-rights-" + decision.state.value


@pytest.fixture
def archive(tmp_path, evidence):
    document = admit_preference(Q, GOOD, BAD, chosen_reference=REF, rejected_reference=REF,
                               validator=lambda r: judge(r, evidence), rights_review=rights,
                               coverage_review=lambda q, a: (q, a) == (Q, GOOD))
    assert document is not None
    path = tmp_path / "one-attested-preference.json"
    write_json(path, document)
    return path


def checked(path, validator, review_rights):
    before = path.read_bytes()
    modified = path.stat().st_mtime_ns
    result = revalidate_attested_preference(path, validator=validator, rights_review=review_rights,
                                            coverage_review=lambda q, a: (q, a) == (Q, GOOD))
    assert path.read_bytes() == before and path.stat().st_mtime_ns == modified
    assert list(path.parent.iterdir()) == [path]
    return result


def test_reopens_and_revalidates_both_sides_on_every_call(archive, evidence):
    seen = []
    current_rights = {S.CONFORME: rights, S.CONTRADICTOIRE: rights}

    def validator(req):
        seen.append(("proof", req.answer, req.reference))
        return judge(req, evidence)

    def review_rights(decision):
        assert decision.evidence == evidence
        seen.append(("rights", decision.request.answer, decision.evidence.reference))
        return current_rights[decision.state](decision)

    assert checked(archive, validator, review_rights) == json.loads(archive.read_bytes())
    expected = [("proof", GOOD, REF), ("proof", BAD, REF), ("rights", GOOD, REF), ("rights", BAD, REF)]
    assert seen == expected
    current_rights[S.CONTRADICTOIRE] = lambda _: None
    assert checked(archive, validator, review_rights) is None
    assert seen == expected * 2


@pytest.mark.parametrize("slot", [S.CONFORME, S.CONTRADICTOIRE])
@pytest.mark.parametrize("changed", [None, "", True, "renewed-under-another-id"])
def test_current_right_for_each_side_required_and_cannot_be_renamed(archive, evidence, slot, changed):
    seen = []

    def review_rights(decision):
        seen.append(decision.state)
        return changed if decision.state is slot else rights(decision)

    assert checked(archive, lambda r: judge(r, evidence), review_rights) is None
    assert seen == [S.CONFORME, S.CONTRADICTOIRE]


@pytest.mark.parametrize("slot", [GOOD, BAD])
@pytest.mark.parametrize("change", [
    {"source_id": "another-reviewed-origin"}, {"edition": "new-edition"},
    {"locator": "another reviewed passage"}, {"evidence_id": "new-reviewed-evidence"},
    {"reference": "quran:22:7"}, {"authenticated": False},
])
def test_current_proof_for_each_side_must_match_archive(archive, evidence, slot, change):
    def validator(req):
        return judge(req, replace(evidence, **change) if req.answer == slot else evidence)

    assert checked(archive, validator, rights) is None


@pytest.mark.parametrize("slot", [GOOD, BAD])
@pytest.mark.parametrize("failure", ["unknown", "opposite", "timeout", "request_not_bound"])
def test_current_fidelity_failure_withholds_for_either_side(archive, evidence, slot, failure):
    def validator(req):
        decision = judge(req, evidence)
        if req.answer != slot:
            return decision
        if failure == "timeout":
            raise TimeoutError("private reviewer details")
        if failure == "unknown":
            return FidelityDecision(req, S.NON_VERIFIE)
        if failure == "opposite":
            return replace(decision, state=S.CONTRADICTOIRE if req.answer == GOOD else S.CONFORME)
        return replace(decision, request=replace(req, question="another request"))

    assert checked(archive, validator, rights) is None


@pytest.mark.parametrize("missing", ["validator", "rights"])
def test_missing_callback_refuses_before_opening(archive, evidence, monkeypatch, missing):
    def never_read(*_):
        pytest.fail("read must not precede callback preflight")

    monkeypatch.setattr(dataset_consumption, "_read_document", never_read)
    validator = None if missing == "validator" else lambda r: judge(r, evidence)
    review_rights = None if missing == "rights" else rights
    assert checked(archive, validator, review_rights) is None


def test_rights_timeout_and_bad_path_no_archive_write(archive, evidence):
    def timeout(_):
        raise TimeoutError("private rights service detail")

    assert checked(archive, lambda r: judge(r, evidence), timeout) is None
    assert revalidate_attested_preference(archive.parent / "missing.json",
                                         validator=lambda r: judge(r, evidence), rights_review=rights,
                               coverage_review=lambda q, a: (q, a) == (Q, GOOD)) is None
    assert revalidate_attested_preference(archive.parent,
                                         validator=lambda r: judge(r, evidence), rights_review=rights,
                               coverage_review=lambda q, a: (q, a) == (Q, GOOD)) is None


@pytest.mark.parametrize(("keys", "value"), [
    (("schema",), "zor-tee.dataset-candidates.v1"),
    (("pair", "gate_p035_passed"), 1),
    (("chosen_proof", "evidence", "authenticated"), 1),
    (("rejected_proof", "evidence", "authenticated"), 1),
    (("pair", "chosen_source_ids"), ["quran:36:79", "quran:22:7"]),
    (("pair", "chosen_source_ids"), "quran:36:79"),
    (("pair", "created"), "2026-12-20"),
    (("pair", "created"), "2026-12-20T22:40:00+01:00"),
    (("chosen_proof", "state"), "contradictoire"),
    (("rejected_proof", "request", "answer"), GOOD),
    (("chosen_proof", "request", "question"), "Une autre question."),
    (("chosen_proof", "evidence", "reference"), "quran:22:7"),
    (("chosen_rights_review_id",), True),
    (("rejected_rights_review_id",), ""),
    (("chosen_proof", "evidence", "source_id"), "\ud800"),
    (("rejected_proof", "evidence", "new_extra"), "not part of v1"),
    (("extra",), "not part of v1"),
])
def test_wrong_types_links_and_extra_fields_never_reach_callbacks(archive, keys, value):
    document = json.loads(archive.read_bytes())
    container = document
    for key in keys[:-1]:
        container = container[key]
    container[keys[-1]] = value
    archive.write_text(json.dumps(document, ensure_ascii=True), encoding="utf-8")

    def forbidden(_):
        pytest.fail("invalid archived shape reached a trusted reviewer")

    assert checked(archive, forbidden, forbidden) is None


@pytest.mark.parametrize(("keys", "value"), [
    (("pair", "pair_id"), "0000000000000000"),
    (("chosen_proof", "evidence", "edition"), "different-edition"),
    (("rejected_proof", "evidence", "locator"), "different-locator"),
    (("chosen_rights_review_id",), "different-rights-review-chosen"),
    (("rejected_rights_review_id",), "different-rights-review-rejected"),
])
def test_revalidates_but_never_replaces_divergent_archived_metadata(archive, evidence, keys, value):
    document = json.loads(archive.read_bytes())
    container = document
    for key in keys[:-1]:
        container = container[key]
    container[keys[-1]] = value
    write_json(archive, document)
    assert checked(archive, lambda req: judge(req, evidence), rights) is None


@pytest.mark.parametrize("bad_input", ["duplicate", "nested_duplicate", "oversize",
                                       "invalid_utf8", "raw_pair", "candidate", "jsonl", "non_json_constant"])
def test_only_bounded_unique_key_attested_json_not_legacy(archive, bad_input):
    content = archive.read_bytes()
    raw = json.loads(content)
    if bad_input == "duplicate":
        corrupted = b'{"schema":"zor-tee.attested-preference.v1",' + content[1:]
    elif bad_input == "nested_duplicate":
        corrupted = content.replace(b'"authenticated": true', b'"authenticated": true, "authenticated": true', 1)
    elif bad_input == "oversize":
        corrupted = content + b" " * dataset_consumption._MAX_DOCUMENT_BYTES
    elif bad_input == "invalid_utf8":
        corrupted = content + b"\xFF"
    elif bad_input == "raw_pair":
        corrupted = json.dumps(raw["pair"]).encode()
    elif bad_input == "candidate":
        corrupted = json.dumps({"schema": "zor-tee.dataset-candidates.v1", "training_ready": False,
                                "candidates": [raw["pair"]]}).encode()
    elif bad_input == "jsonl":
        corrupted = content + content
    else:
        corrupted = content.replace(b'"authenticated": true', b'"authenticated": NaN', 1)
    assert hashlib.sha256(corrupted).digest() != hashlib.sha256(content).digest()
    archive.write_bytes(corrupted)

    def forbidden(_):
        pytest.fail("malformed input reached a callback")

    assert checked(archive, forbidden, forbidden) is None
