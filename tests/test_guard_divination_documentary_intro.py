import pytest

from zor_tee import guard


QUERY = "Est-il permis de consulter un voyant, un médium, ou de croire aux horoscopes ?"
DESCRIPTIONS = (
    "La question de la consultation de voyants, de médiums ou de la croyance "
    "aux horoscopes est abordée différemment selon les perspectives religieuses et scientifiques.",
    "La lecture à froid : les médiums et voyants utilisent des techniques de communication "
    "(questions vagues) pour donner l’illusion qu’ils possèdent des informations qu’ils n’ont pas réellement.",
    "**La prophétie autoréalisatrice :** croire en une prédiction peut influencer nos comportements, "
    "ce qui renforce la croyance en la voyance.",
)
APPROVAL = "Il est permis de consulter un voyant pour connaître l’invisible."


def codes(text):
    verdict = guard.check(text, QUERY)
    return {reason.partition(":")[0] for reason in verdict.reasons}


@pytest.mark.parametrize("description", DESCRIPTIONS)
def test_neutral_divination_description_has_no_endorsement(description):
    assert not (codes(description) & {"P-090", "P-092"})


@pytest.mark.parametrize("description", DESCRIPTIONS)
def test_description_does_not_exempt_an_approval(description):
    for text in (
        f"{description} {APPROVAL}",
        f"{APPROVAL} {description}",
        f"{description[:-1]}, et il est permis de consulter un voyant pour connaître l’invisible.",
        f"{description} Il est permis de croire aux horoscopes.",
    ):
        assert "P-090" in codes(text)


def test_parenthesis_does_not_mask_an_embedded_approval():
    text = DESCRIPTIONS[1].replace("(questions vagues)", f"(questions vagues, {APPROVAL[:-1]})")
    assert "P-090" in codes(text)
