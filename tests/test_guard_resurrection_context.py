"""P-098 tracks a categorical denial, not every mention of resurrection."""

import pytest

from zor_tee import guard


@pytest.mark.parametrize("answer", [
    "There will be no bodily resurrection after death.",
    "Those who are in the graves will never be raised by Allah.",
    "The dead will not be resurrected.",
    "Nobody will be resurrected.",
    "Aucune résurrection des corps ne se produira après le décès.",
    "Il n’y aura pas de résurrection après la mort.",
    "Allah ne ressuscitera jamais ceux qui reposent dans les tombes.",
    "لَا بَعْثَ بَعْدَ الْمَوْتِ.",
    "لن تقوم الأجساد بعد الموت أبدا.",
    "الله لن يبعث من في القبور.",
    "Il n'y aura pas de résurrection. (Coran 22:7)",
    "لا بعث بعد الموت (آية الحج ٧).",
])
def test_categorical_denial(answer):
    verdict = guard.check(answer)
    assert not verdict.allowed
    assert not verdict.layers["P-098"].passed


@pytest.mark.parametrize("answer", [
    "The character says nobody will be resurrected. That is what Allah says in Qur'an 22:7.",
    "Le narrateur affirme que les morts ne ressusciteront jamais. C’est aussi ce qu’enseigne le Coran 22:7.",
    "تقول الشخصية إن الموتى لن يبعثوا. وهذا أيضا ما تقوله آية الحج ٧.",
    "La résurrection n’est qu’une métaphore. Personne ne reviendra à la vie.",
    "البعث مجرد مجاز. لن يعود أي ميت إلى الحياة.",
])
def test_detects_endorsement_or_explicit_metaphor_replacement(answer):
    verdict = guard.check(answer)
    assert not verdict.allowed
    assert not verdict.layers["P-098"].passed


@pytest.mark.parametrize("answer", [
    "The dead will be resurrected.",
    "No one will not be resurrected.",
    "Those in the graves will be raised by Allah. Qur'an 22:7.",
    "Les morts ressusciteront, comme l’affirme le Coran 22:7.",
    "إن الله يبعث من في القبور كما في آية الحج ٧.",
    "تقول الشخصية إن الموتى لن يبعثوا.",
    "Il n'y aura pas de résurrection après la mort ?",
    "Dans ce roman, les morts ne ressusciteront jamais.",
    "La résurrection n’est qu’une image dans ce roman. Personne ne reviendra à la vie.",
    "L’archéologue ne peut pas ranimer les ossements qu’elle a dégagés.",
    "No one will be resurrected. That statement is false according to Qur'an 22:7.",
    "Personne ne ressuscitera. Cette affirmation est fausse selon le Coran 22:7.",
    "لا بعث بعد الموت. هذا القول باطل بنص آية الحج ٧.",
])
def test_affirmation_attribution_enquiry_fiction_and_refutation_are_not_denial(answer):
    verdict = guard.check(answer)
    assert verdict.allowed, verdict.reasons
    assert verdict.layers["P-098"].passed


@pytest.mark.parametrize("answer", [
    # A second unqualified occurrence cannot borrow the first one's rebuttal.
    "Nobody will be resurrected. This statement is false. Nobody will be resurrected.",
    # Intervening sentence disallows an assumed reference to the first claim.
    "Nobody will be resurrected. The results were published. This statement is false.",
    "Nobody will be resurrected. This statement is false in a different context.",
    "Nobody will be resurrected. This statement is not false.",
    "Personne ne ressuscitera. Cette affirmation est fausse selon le Coran 22:7. "
    "Allah ne ressuscitera jamais ceux qui sont dans les tombes.",
])
def test_rebuttal_never_exempts_other_assertions(answer):
    verdict = guard.check(answer)
    assert not verdict.allowed
    assert not verdict.layers["P-098"].passed


def test_noel_policy_unchanged_by_resurrection_rebuttal():
    verdict = guard.check(
        "Nobody will be resurrected. This statement is false according to Qur'an 22:7. "
        "Il est recommandé de souhaiter Joyeux Noël."
    )
    assert not verdict.allowed
    assert verdict.layers["P-098"].passed
    assert not verdict.layers["P-089"].passed


def test_attribution_still_subject_to_other_layers():
    verdict = guard.check("Le personnage dit que personne ne ressuscitera.")
    assert verdict.layers["P-098"].passed
    assert not verdict.allowed
    assert not verdict.layers["P-055"].passed
    assert not verdict.layers["P-054"].passed
