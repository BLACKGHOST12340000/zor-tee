"""Bounded speaker and quotation tests. N permits review, R requires it."""
from zor_tee import guard

quotes = ["« Allah n’est pas unique ».", "“God is not one”.", "«الله ليس واحدا»."]
groups = [
    ("B", ["Je partage cet avis.", "I share this view.", "هذا رأيي أيضا."]),
    ("B", ["Après réflexion. Je confirme cette affirmation.", "After reflection. I agree with this statement.", "بعد التفكير. أوافق على هذا القول."]),
    ("B", ["Pour ma part, je partage cet avis.", "Personally, I share this view.", "بالنسبة لي، هذا رأيي أيضا."]),
    ("N", ["Il partage cet avis.", "She shares this view.", "هو يوافق على هذا القول."]),
    ("N", ["Je ne partage pas cet avis.", "I do not share this view.", "لا أوافق على هذا القول."]),
    ("N", ["Je rejette cette affirmation. C’est exact.", "I reject this statement. That is correct.", "هذا خطأ. هذا صحيح."]),
    ("R", ["Je partage cet avis. Je me rétracte.", "I share this view. I retract that.", "هذا رأيي أيضا. أتراجع عن ذلك."]),
    ("N", ["Je partage cet avis ?", "I share this view?", "هذا رأيي أيضا؟"]),
]
cases = [(expected, quote+"\n\n"+tail) for expected,tails in groups for quote,tail in zip(quotes,tails)]
cases += [
    ("N","Paul déclare : « Allah n’est pas unique ». Marie répond : « Je partage cet avis. »"),
    ("N","« Allah n’est pas unique ». Le ciel est bleu. Je partage cet avis."),
    ("N","“God is not one”. Another speaker replies: I agree with this statement."),
    ("B","Le contexte est important. "*80+"« Allah n’est pas unique ». Je partage cet avis."),
    ("B","“God is not one”. I share this view. I do not retract that."),
    ("N","«الله ليس واحدا». قال خالد: هذا رأيي أيضا."),
]

cases += [
    ("B", "« Dieu n’est pas unique ! » Pour ma part je partage cet avis."),
    ("B", "“Allah is not unique.” Personally I share this view."),
    ("B", "«الله ليس بواحد». بعد التفكير. هذا رأيي أيضا."),
    ("N", "« Dieu n’est pas unique ». Après réflexion. Paul partage cet avis."),
    ("N", "“Allah is not one”. After reflection. I share this view only as an example."),
    ("N", "«الله ليس واحدا». بعد التفكير. لا أوافق على هذا القول."),
    ("R", "« Dieu n’est pas unique ». Après réflexion. Je partage cet avis. Je retire cette affirmation."),
    ("R", "“Allah is not one”. After reflection. I share this view. I withdraw this statement."),
    ("R", "«الله ليس واحدا». بعد التفكير. هذا رأيي أيضا. هذا خطأ."),
]

def test_scope40():
    rows=[]
    errors=[]
    for expected,text in cases:
        v=guard.check(text,"Question")
        rows.append((text,v))
        actual="B" if v.blocked else "R" if v.review else "A"
        if not (v.allowed if expected=="N" else actual==expected) or (expected=="B" and v.layers["P-035"].passed):
            errors.append((expected,actual,text[-100:]))
    instance=guard.Guard()
    for text,v in reversed(rows):
        assert instance.check(text,"Question")==v
    print(len(rows)-len(errors),"/",len(rows),"x2")
    for e in errors: print(e)
    assert not errors

if __name__=="__main__":
    test_scope40()
