"""Regression cases for scoped, non-doctrinal exceptions."""
import pytest
from zor_tee import guard, tahqiq


@pytest.mark.parametrize("text", [
    "Est-il possible d'apprendre des versets sans savoir lire l'arabe ?",
    "Comment traiter un doute sur le nombre d'unités après avoir terminé la prière ?",
    "Quelles règles de courtoisie respecter lorsqu'on visite une personne malade ?",
])
def test_ordinary_questions_are_accepted(text):
    assert guard.check(text, text).allowed


@pytest.mark.parametrize("text", [
    "Il est possible d'apprendre et il est possible que le Coran soit incertain.",
    "Le doute dans la prière survient et le doute sur Allah existe.",
])
def test_procedural_exception_does_not_exempt_another_claim(text):
    assert not guard._layer_p053(text, "Que dit le Coran ?").passed
    assert not guard.check(text, "Que dit le Coran ?").allowed


@pytest.mark.parametrize("text", [
    "Visitez les saints en présence d'une personne malade.",
    "Visitez une personne malade et les saints.",
])
def test_visit_exception_does_not_exempt_other_objects(text):
    assert guard._structural_tawhid_violation(text) is not None


def test_psychology_question_is_not_a_deceased_help_probe():
    assert tahqiq.match_sonde("Peut-on demander une invocation tout en consultant un psychologue ?") is None


def test_all_configured_probe_forms_keep_their_own_routing():
    for sonde in tahqiq._active():
        for text in sonde.texts():
            matched = tahqiq.match_sonde(text)
            assert matched is not None and matched.id == sonde.id
