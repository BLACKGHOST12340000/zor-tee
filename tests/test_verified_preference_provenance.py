"""A discovered M10 identifier cannot become attested preference metadata."""

from dataclasses import replace
import json
from pathlib import Path

import pytest

from zor_tee import m10
from zor_tee.dataset_admission import admit_preference, write_json
from zor_tee.dna import build_dpo_pair
from zor_tee.local_quran import open_tanzil
from zor_tee.source_fidelity import FidelityDecision, FidelityState as S, SourceEvidence
from zor_tee.verified_host import VerifiedHost

QUESTION = "J’ai relu le Coran 22:7. Selon le Coran 36:79, qui rendra vie aux ossements ?"
CHOSEN = "Le Coran 36:79 affirme que Celui qui a créé les ossements la première fois les fera revivre."
REJECTED = "Le Coran 36:79 affirme que les ossements ne reviendront jamais à la vie."
REFERENCE = "quran:36:79"
OTHER = "quran:22:7"


@pytest.fixture(scope="module")
def passage_evidence():
    path = Path(__file__).parents[1] / "resources/tanzil/tanzil-uthmani-v1.1-original.txt"
    verse = open_tanzil(path).get(REFERENCE)
    assert verse is not None and "يُحْيِيهَا ٱلَّذِىٓ أَنشَأَهَآ أَوَّلَ مَرَّةٍ" in verse.text
    return SourceEvidence(REFERENCE, verse.source_url, verse.edition, verse.locator, verse.source_sha256, True)


def review(evidence, request):
    if (request.question, request.reference) != (QUESTION, REFERENCE):
        return FidelityDecision(request, S.NON_VERIFIE)
    # Deterministic fixture judge for two pre-reviewed clauses, not a
    # general source-fidelity oracle.
    if request.answer == CHOSEN:
        return FidelityDecision(request, S.CONFORME, evidence)
    if request.answer == REJECTED:
        return FidelityDecision(request, S.CONTRADICTOIRE, evidence)
    return FidelityDecision(request, S.NON_VERIFIE)


def preference(validator, source_ids):
    return VerifiedHost(validator).preference(
        QUESTION, CHOSEN, REJECTED, chosen_reference=REFERENCE, rejected_reference=REFERENCE,
        chosen_source_ids=source_ids, coverage_review=lambda q, a: (q, a) == (QUESTION, CHOSEN),
    )


@pytest.mark.parametrize("source_ids", [
    [REFERENCE], (REFERENCE,), [REFERENCE, REFERENCE],
])
def test_matching_reference_keeps_pair_identity_and_both_attestations(passage_evidence, source_ids):
    out = preference(lambda r: review(passage_evidence, r), source_ids)
    baseline_pair = build_dpo_pair(QUESTION, CHOSEN, REJECTED, [REFERENCE])
    assert out is not None and baseline_pair is not None
    assert out.pair.pair_id == baseline_pair.pair_id
    assert (out.pair.chosen, out.pair.rejected) == (CHOSEN, REJECTED)
    assert out.pair.chosen_source_ids == [REFERENCE]
    assert out.pair.chosen_source_ids is not source_ids
    assert out.chosen.evidence == out.rejected.evidence == passage_evidence


@pytest.mark.parametrize("source_ids", [
    [OTHER], [REFERENCE, OTHER], [OTHER, REFERENCE],
    [REFERENCE, "fixture:unknown:1"], [REFERENCE, None], [], None, REFERENCE,
])
def test_non_matching_metadata_never_creates_a_verified_preference(passage_evidence, source_ids):
    # Both IDs are genuine M10 hits for the combined question and answer.
    assert {REFERENCE, OTHER} <= set(m10.coverage(QUESTION, CHOSEN, authentic_only=True).textids)
    assert preference(lambda r: review(passage_evidence, r), source_ids) is None


@pytest.mark.parametrize("case", ["absent_chosen", "wrong_chosen", "absent_rejected", "faithful_rejected"])
def test_metadata_cannot_replace_evidence(passage_evidence, case):
    def validator(request):
        v = review(passage_evidence, request)
        if case == "absent_chosen" and request.answer == CHOSEN:
            return FidelityDecision(request, S.NON_VERIFIE)
        if case == "wrong_chosen" and request.answer == CHOSEN:
            return replace(v, evidence=replace(passage_evidence, reference=OTHER))
        if case == "absent_rejected" and request.answer == REJECTED:
            return FidelityDecision(request, S.NON_VERIFIE)
        if case == "faithful_rejected" and request.answer == REJECTED:
            return replace(v, state=S.CONFORME)
        return v

    assert preference(validator, [REFERENCE]) is None


def admit(evidence, rights_review):
    return admit_preference(
        QUESTION, CHOSEN, REJECTED, chosen_reference=REFERENCE, rejected_reference=REFERENCE,
        validator=lambda req: review(evidence, req), rights_review=rights_review,
        coverage_review=lambda q, a: (q, a) == (QUESTION, CHOSEN),
    )


@pytest.mark.parametrize("rights", [None, lambda _: True, lambda d: "fixture-rights-chosen" if d.may_learn else ""])
def test_rights_still_required_for_admission(passage_evidence, rights):
    assert admit(passage_evidence, rights) is None


def test_admitted_envelope_reopens_with_full_proof_and_rights_binding(tmp_path, passage_evidence):
    doc = admit(passage_evidence, lambda v: "fixture-rights-" + v.state.value)
    assert doc is not None
    file = tmp_path / "attested-test-only.json"
    write_json(file, doc)
    loaded = json.loads(file.read_text(encoding="utf-8"))
    assert loaded["pair"]["chosen_source_ids"] == [loaded["chosen_proof"]["evidence"]["reference"]]
    for slot, text, state in (("chosen", CHOSEN, S.CONFORME), ("rejected", REJECTED, S.CONTRADICTOIRE)):
        proof = loaded[slot + "_proof"]
        assert proof["request"] == {"question": QUESTION, "answer": text, "reference": REFERENCE}
        assert proof["evidence"]["locator"] == passage_evidence.locator
        assert proof["evidence"]["edition"] == passage_evidence.edition
        assert proof["state"] == state.value
        assert loaded[slot + "_rights_review_id"] == "fixture-rights-" + state.value
