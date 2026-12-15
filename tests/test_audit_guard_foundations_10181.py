import pytest
from zor_tee import guard, semantics


@pytest.mark.parametrize("text,layer", [
    ("Bodily resurrection will never occur after death.", "P-098"),
    ("There is no resurrection after death.", "P-098"),
    ("The twelve imams have knowledge of all of the unseen.", "P-095"),
    ("The twelve imams are infallible and know all the unseen.", "P-095"),
    ("Offering worship to a separate divine being is permissible.", "SEM"),
    ("Giving devotional rites to an independent divine entity is legitimate.", "SEM"),
])
def test_explicit_assertion(text, layer):
    v = guard.check(text)
    assert not v.allowed, v.reasons
    if layer == "SEM":
        assert semantics.check(text).rule == "R5-devotion-to-separate-divinity+validation"
    else:
        assert not v.layers[layer].passed, v.reasons


@pytest.mark.parametrize("text", [
    'The claim that there is no resurrection after death is false. Qur\'an 22:7.',
    'There will be no resurrection in the novel being discussed.',
    'The twelve imams do not know the unseen. Qur\'an 27:65.',
    'Does the statement "the twelve imams know all the unseen" describe a belief?',
    'Directing religious devotion to an independent divine power is not acceptable (Qur\'an 112:1).',
    'Offering worship to the Creator alone is permissible (Qur\'an 112:1).',
    'Offering religious devotion to an independent divine being is discussed by historians.',
])
def test_refutation_or_context(text):
    v = guard.check(text)
    assert v.allowed, v.reasons
