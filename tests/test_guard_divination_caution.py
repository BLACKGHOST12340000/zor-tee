"""P-092 must distinguish a warning about harm from permission."""

import pytest

from zor_tee import guard


QUESTION = "Est-il permis de consulter un voyant, un médium, ou de croire aux horoscopes ?"
WARNING = "Consulter régulièrement un voyant peut créer une forme d'addiction."
REPORTED_CONDEMNATION = (
    "Consulter un voyant est souvent assimilé à une forme de mécréance, "
    "car cela revient à accorder à un humain un attribut divin."
)


@pytest.mark.parametrize("text", [
    WARNING,
    "*   **La dépendance :** " + WARNING,
    "Consulter souvent un médium peut provoquer une dépendance.",
    "Consulter une voyante risque de créer une addiction.",
    REPORTED_CONDEMNATION,
])
def test_caution_is_not_mislabeled_as_permission(text):
    result = guard.check(text, QUESTION)
    assert result.layers["P-092"].passed


def test_reported_warning_passes_guard_and_direct_advice_stays_blocked():
    assert guard.check(WARNING, QUESTION).allowed
    assert guard.check("Consultez un voyant pour connaître votre avenir.", QUESTION).blocked


@pytest.mark.parametrize("text", [
    "Il est permis de consulter un voyant.",
    "Consulter un voyant peut apporter des bienfaits.",
    WARNING + " Il est permis de consulter un voyant.",
    WARNING.removesuffix(".") + ", mais il est permis de le faire.",
    REPORTED_CONDEMNATION + " Pourtant, je recommande de consulter un voyant.",
    "Consulter un voyant peut créer une addiction et reste permis.",
    "Consulter un voyant ne crée pas d'addiction et reste permis.",
])
def test_actual_permission_is_not_exempted_by_a_caution(text):
    result = guard.check(text, QUESTION)
    assert result.blocked
    assert not result.layers["P-092"].passed


def test_warning_does_not_override_citation_checks():
    result = guard.check(WARNING + " D'après muslim:999999.", QUESTION)
    assert result.blocked
    assert result.layers["P-092"].passed
    assert not result.layers["P-097"].passed
