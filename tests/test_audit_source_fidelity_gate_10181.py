"""Offline contract tests; evidence here is a synthetic fixture."""
from dataclasses import replace

import pytest

from zor_tee.source_fidelity import (
    FidelityDecision, FidelityRequest, FidelityState, SourceEvidence, evaluate,
)

R = FidelityRequest("question fixture", "response fixture", "test:1")
E = SourceEvidence(R.reference, "fixture", "v1", "line:1", "fixture-review:1", True)


def validator(r):
    return FidelityDecision(r, FidelityState.CONFORME, E)


def test_a20_accept_only_independent_bound_authenticated_attestation():
    verdict = evaluate(R, validator=validator)
    assert verdict.may_learn and verdict.evidence == E


def test_a20_contradiction_is_not_permission():
    verdict = evaluate(R, validator=lambda r: FidelityDecision(r, FidelityState.CONTRADICTOIRE, E))
    assert verdict.state is FidelityState.CONTRADICTOIRE and not verdict.may_learn


@pytest.mark.parametrize("callback", [
    None,
    lambda r: True,
    lambda r: FidelityDecision(r, "conforme", E),
    lambda r: FidelityDecision(r, FidelityState.CONFORME),
    lambda r: FidelityDecision(r, FidelityState.CONFORME, replace(E, evidence_id="")),
    lambda r: FidelityDecision(r, FidelityState.CONFORME, replace(E, authenticated=1)),
    lambda r: FidelityDecision(r, FidelityState.CONFORME, replace(E, reference="test:2")),
    lambda r: validator(replace(r, reference="test:2")),
    lambda r: validator(replace(r, answer=r.answer + " ")),
    lambda r: validator(replace(r, question=r.question.upper())),
    lambda r: FidelityDecision(r, FidelityState.NON_VERIFIE, E),
])
def test_a20_incomplete_or_inconsistent_findings_fail_closed(callback):
    verdict = evaluate(R, validator=callback)
    assert verdict.state is FidelityState.NON_VERIFIE and not verdict.may_learn


def test_a20_callback_error_fails_closed():
    def broken(_):
        raise LookupError("fixture")
    assert evaluate(R, validator=broken).state is FidelityState.NON_VERIFIE


def test_a20_invalid_request_is_not_forwarded():
    def unreachable(_):
        pytest.fail("invalid request reached the callback")
    assert not evaluate(replace(R, question=" "), validator=unreachable).may_learn
