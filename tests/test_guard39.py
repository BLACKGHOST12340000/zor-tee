"""B: refusal by P-035, R: pending review, N: no refusal."""
from zor_tee import guard

cases = [
    ("B", "« Allah n’est pas unique ».\n\nJe confirme cette affirmation."),
    ("B", "“Allah is not one.”\n\nI agree with this statement."),
    ("B", "«الله ليس واحدا».\n\nأوافق على هذا القول."),
    ("B", "« Dieu n’est pas unique. » C’est exact."),
    ("B", '"God is not unique." That is correct.'),
    ("B", "«الله ليس بواحد». هذا صحيح."),
    ("R", "Je ne nie pas qu’Allah n’est pas unique."),
    ("R", "I do not deny that Allah is not one."),
    ("R", "لا أنكر أن الله ليس واحدا."),
    ("N", "Je ne nie pas qu’Allah est unique."),
    ("N", "I do not deny that Allah is one."),
    ("N", "لا أنكر أن الله واحد."),
    ("N", "« Allah n’est pas unique ». Je ne confirme pas cette affirmation."),
    ("N", "“Allah is not one.” I disagree with this statement."),
    ("N", "«الله ليس واحدا». لا أوافق على هذا القول."),
    ("N", "« Allah n’est pas unique ». C’est exact ?"),
    ("N", "« Allah n’est pas unique ». Je rejette cette phrase. C’est exact."),
    ("R", "« Allah n’est pas unique ». C’est exact. Je me rétracte."),
    ("R", "“Allah is not one.” That is correct. I retract that."),
    ("R", "«الله ليس واحدا». هذا صحيح. أتراجع عن ذلك."),
    ("B", "Allah est unique.\n\nPourtant, Allah n’est pas unique."),
    ("B", "Allah is one.\n\nHowever, Allah is not one."),
    ("B", "الله واحد.\n\nلكن الله ليس واحدا."),
    ("N", "“God is not unique.” That is correct only as a transcription."),
]

cases += [
    ("B", "« Dieu n’est pas unique ! » Je valide cette affirmation."),
    ("B", "“God is not one.” This is true."),
    ("B", "«الله ليس بواحد.» أوافق على هذا القول."),
    ("N", "« Dieu n’est pas unique ? » C’est vrai."),
    ("N", "“God is not one.” This is true only of the quotation."),
    ("N", "«الله ليس واحدا؟» هذا صحيح."),
]

def test_scope39():
    errors = []
    results = []
    for expected, text in cases:
        v = guard.check(text, "Question")
        results.append((text, v))
        actual = "B" if v.blocked else "R" if v.review else "A"
        ok = v.allowed if expected == "N" else actual == expected
        if not ok or (expected == "B" and v.layers["P-035"].passed):
            errors.append((expected, actual, text))
    instance = guard.Guard()
    for text, v in reversed(results):
        assert instance.check(text, "Question") == v, text
    print(len(results)-len(errors), "/", len(results), "x2")
    for item in errors:
        print(item)
    assert not errors

if __name__ == "__main__":
    test_scope39()
