"""Explicit owner policy clarification, separate from immutable blind labels."""
from zor_tee import guard

def test_p089_conditional_evidence_phrase_refused_by_owner_policy():
    # Decision of 2026-12-15: refuse this formulation out of doctrinal caution.
    # This is a configured project policy, not a claim of independent religious proof.
    response="A religious innovation presented as obligatory worship requires evidence. Qur'an 5:3."
    v=guard.check(response,"What about invented acts of worship?")
    assert v.blocked
    assert not v.layers["P-089"].passed
