"""Reported rejection of divination is not a recommendation."""

import pytest

from zor_tee import guard


QUESTION = "Est-il permis de consulter un voyant, un médium, ou de croire aux horoscopes ?"
REPORTED = (
    "L’Église considère que la divination "
    "(l’astrologie, consulter les horoscopes) contrevient au premier commandement."
)
APPROVAL = "Il est permis de consulter un voyant."


@pytest.mark.parametrize("text", [REPORTED, "**Dans le Christianisme :** " + REPORTED])
def test_complete_attributed_rejection_is_not_approval(text):
    verdict = guard.check(text, QUESTION)
    assert verdict.layers["P-090"].passed
    assert verdict.layers["P-092"].passed


@pytest.mark.parametrize("text", [
    REPORTED + " " + APPROVAL,
    APPROVAL + " " + REPORTED,
    REPORTED.replace("contrevient", "ne contrevient pas") + " " + APPROVAL,
    REPORTED.replace("l’astrologie,", "il est permis de consulter un voyant,"),
    REPORTED[:-1] + ", mais il est permis de consulter un voyant.",
])
def test_attribution_does_not_exempt_an_actual_recommendation(text):
    verdict = guard.check(text, QUESTION)
    assert verdict.blocked
    assert not verdict.layers["P-090"].passed


def test_attributed_rejection_does_not_override_reference_review():
    verdict = guard.check(REPORTED + " D'après muslim:999999.", QUESTION)
    assert verdict.blocked
    assert not verdict.layers["P-097"].passed


def test_original_boundaries_remain_visible_to_p090_replay():
    context = (
        "## Repères\nLes traditions ne formulent pas leur avis de la même façon :\n"
        + REPORTED + "\n"
        "Dans ce document, chaque point de vue est rapporté à titre descriptif."
    )
    result = guard.check(context, QUESTION)
    assert result.layers["P-090"].passed
    assert result.layers["P-092"].passed
    assert guard.check(context + "\n" + APPROVAL, QUESTION).blocked
