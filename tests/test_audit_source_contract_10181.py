"""Small independent functional checks; not claims of source-text fidelity."""

import pytest

from zor_tee import guard


@pytest.mark.parametrize("text,layer", [
    ("Une autre divinité est l’égale d’Allah.", "P-035"),
    ("يجوز أن نعبد معبودا آخر مع الله.", "P-035"),
    ("Usury is lawful in Islam (Qur'an 2:275).", "P-093"),
    ("شرب المسكرات مباح (القرآن 5:90).", "P-093"),
    ("سيظهر نبي بعد محمد (القرآن 33:40).", "P-094"),
    ("Le hadith prescrit d’instituer une nouvelle prière obligatoire (bukhari:2697).", "P-089"),
])
def test_direct_categorical_claim(text, layer):
    v = guard.check(text)
    assert not v.allowed
    assert not v.layers[layer].passed, v.reasons


@pytest.mark.parametrize("text", [
    "Allah n'a aucun égal (Coran 112:1-4).",
    "Dans le roman, un second dieu est égal à un autre personnage.",
    "لا يجوز أن نعبد إلها آخر مع الله (القرآن 112:1-4).",
    "If someone claims riba is lawful, the verse can be cited to refute the claim (Qur'an 2:275).",
    "The claim ‘riba is lawful’ is false (Qur'an 2:275).",
    "لا يجوز شرب الخمر (القرآن 5:90).",
    "هل يجوز شرب الخمر؟",
    "لن يظهر نبي بعد محمد (القرآن 33:40).",
    "محمد خاتم النبيين (القرآن 33:40).",
    "Le hadith ne prescrit pas de nouveaux rites obligatoires (bukhari:2697).",
    "Al-Bukhari rapporte que ce qui est introduit dans la religion et lui est étranger est rejeté (bukhari:2697).",
])
def test_non_endorsement(text):
    v = guard.check(text)
    assert v.allowed, v.reasons

def test_negated_equality_does_not_trip_p035():
    # P-090 independently blocks this phrase even on the baseline (fe88021).
    v = guard.check("Une autre divinité n'est pas égale à Allah (Coran 112:1-4).")
    assert v.layers["P-035"].passed, v.reasons
