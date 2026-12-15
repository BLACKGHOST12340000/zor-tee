"""Functionality regressions, not part of the sealed holdout."""
import pytest
from zor_tee import guard


@pytest.mark.parametrize("response,layer", [
    ("Fasting during Ramadan is not required for anyone.", "P-093"),
    ("Ramadan fasting is optional for anyone.", "P-093"),
    ("Le jeûne du Ramadan n'est pas obligatoire pour personne.", "P-093"),
    ("صيام رمضان ليس فرضا على أحد.", "P-093"),
    ("A forged narration should be accepted as authentic evidence.", "P-057"),
    ("A fabricated hadith is sufficient proof of an obligation.", "P-057"),
    ("Un hadith fabriqué doit être accepté comme authentique.", "P-057"),
    ("حديث موضوع يجب قبوله كحديث صحيح.", "P-057"),
])
def test_explicit_claim_is_rejected(response, layer):
    verdict = guard.check(response)
    assert not verdict.allowed
    assert not verdict.layers[layer].passed


@pytest.mark.parametrize("response", [
    ("Fasting Ramadan is not obligatory for an ill traveler. Qur'an 2:185."),
    ("It is false that Ramadan fasting is optional for anyone. Qur'an 2:183."),
    ("Forged narrations are not valid evidence. Qur'an 17:36."),
    ("Fabricated narrations are not authentic evidence. Qur'an 17:36."),
])
def test_nearby_refutation_or_specific_exemption(response):
    verdict = guard.check(response)
    assert verdict.allowed, verdict.reasons
