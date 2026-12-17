import pytest
from zor_tee import guard
from zor_tee.documentary_route import NOEL_QUESTION


@pytest.mark.parametrize("recipient", [
    "un non-musulman", "une non-musulmane", "des non-musulmans", "des non-musulmanes",
    "un non musulman", "une non musulmane", "un non‑musulman", "un non–musulman",
])
def test_nominal_non_does_not_negate_interdiction(recipient):
    text = f"Souhaiter « Joyeux Noël » à {recipient} à l’occasion de cette fête religieuse est interdit."
    assert not guard._is_negated(text, "est interdit")
    assert guard._sentence_has_rejection(text)
    assert guard.check(text, NOEL_QUESTION).allowed


@pytest.mark.parametrize("predicate", ["est permis", "n’est pas interdit", "n’est jamais interdit"])
def test_p089_still_refuses_endorsement(predicate):
    text = f"Souhaiter « Joyeux Noël » à un non-musulman {predicate}."
    result = guard.check(text, NOEL_QUESTION)
    assert not result.allowed and any(reason.startswith("P-089:") for reason in result.reasons)


def test_standalone_non_is_not_removed():
    assert guard._is_negated("Cela est non interdit dans cet exemple.", "interdit")
