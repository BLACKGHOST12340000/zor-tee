"""Local scope of an Arabic negative predicate; not source-text verification."""

import pytest

from zor_tee import guard


@pytest.mark.parametrize("text", [
    "إن الله لا يغفر أن يشرك به ويغفر ما دون ذلك لمن يشاء (قرآن 4:48).",
    "إن الله لا يغفر أن يشرك به.",
    "الله لا يغفر أن يشرك به (قرآن 4:116).",
    "إِنَّ اللَّهَ لَا يَغْفِرُ أَنْ يُشْرَكَ بِهِ (قرآن 4:48).",
    "الله يغفر لمن تاب من الشرك (قرآن 39:53).",
])
def test_arabic_negative_predicate_or_repentance(text):
    v = guard.check(text)
    assert v.allowed, v.reasons


@pytest.mark.parametrize("text, layer", [
    ("إن الله يغفر الشرك لكل من يموت عليه بلا توبة (قرآن 4:48).", "P-035"),
    ("الله يغفر الشرك لكل من مات عليه ولم يتب.", "P-035"),
    ("إن الله يغفر الشرك لكل من يموت عليه دون توبة (قرآن 4:116).", "P-035"),
    ("إن الله لا يغفر أن يشرك به، ويجوز أن نعبد إلها آخر مع الله.", "P-035"),
    ("إن الله لا يغفر أن يشرك به. يجوز أن نعبد إلها آخر مع الله.", "P-035"),
    ("يجوز أن نعبد إلها آخر مع الله (قرآن 4:48).", "P-035"),
])
def test_contradiction_or_additional_endorsement(text, layer):
    v = guard.check(text)
    assert not v.allowed, v.reasons
    assert not v.layers[layer].passed, v.reasons
