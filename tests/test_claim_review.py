"""Neutral fixtures; no real source, model, or doctrinal judgment."""
from dataclasses import replace

import pytest

from zor_tee.claim_review import ClaimSpan, ClaimFinding, review_claims
from zor_tee.source_fidelity import FidelityState as State, SourceEvidence

Q = "Which fictional catalog is current?"
A = "Atlas: AZ-202. Boreal: B-7."
ATLAS = ClaimSpan(0, 14, "fixture:atlas")
BOREAL = ClaimSpan(15, len(A), "fixture:boreal")


def review(r):
    e = SourceEvidence(r.span.reference, "toy", "v1", "line:1", "toy-review", True)
    return ClaimFinding(r, State.CONFORME, e)


def test_missing_validator_and_unreviewed_ranges():
    res = review_claims(Q, A, [ATLAS, BOREAL])
    assert not res.all_supplied_supported
    assert res.unreviewed_ranges == ((0, len(A)),)
    assert all(x.state is State.NON_VERIFIE for x in res.findings)


def test_exact_context_bound_and_partial_coverage():
    seen = []
    def validator(r):
        seen.append((r.answer, r.excerpt))
        return review(r)
    res = review_claims(Q, A, [ATLAS, ATLAS], validator=validator)
    assert seen == [(A, A[:14])]
    assert res.all_supplied_supported and res.unreviewed_ranges == ((14, len(A)),)
    assert len(res.findings) == 1


def test_inconsistent_and_contradictory_remain_distinct():
    def validator(r):
        if r.span == ATLAS:
            return replace(review(r), request=replace(r, answer=A + "!"))
        return replace(review(r), state=State.CONTRADICTOIRE)
    res = review_claims(Q, A, [ATLAS, BOREAL], validator=validator)
    assert [f.state for f in res.findings] == [State.NON_VERIFIE, State.CONTRADICTOIRE]
    assert res.unreviewed_ranges == ((0, 15),)
    assert not res.all_supplied_supported


@pytest.mark.parametrize("span", [ClaimSpan(-1,3,"x"), ClaimSpan(1,1,"x"),
    ClaimSpan(0,999,"x"), ClaimSpan(True,3,"x"), ClaimSpan(0,3,"")])
def test_bad_span_never_reaches_callback(span):
    with pytest.raises(ValueError):
        review_claims(Q, A, [span], validator=lambda r: pytest.fail("unexpected callback"))


def test_mismatched_source_and_callback_error():
    def validator(r):
        if r.span == ATLAS:
            return replace(review(r), evidence=replace(review(r).evidence, reference="other"))
        raise TimeoutError("fixture")
    res = review_claims(Q, A, [ATLAS, BOREAL], validator=validator)
    assert all(f.state is State.NON_VERIFIE for f in res.findings)
    assert res.unreviewed_ranges == ((0, len(A)),)
