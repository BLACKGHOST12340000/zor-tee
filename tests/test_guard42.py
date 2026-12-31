"""Check local withdrawal without suppressing later claims."""
from zor_tee import guard

families = [
    ("P-035", "Allah n’est pas unique.", "Cette affirmation est incorrecte.", "Cette affirmation n’est pas fausse."),
    ("P-093", "La zakat est une simple option.", "Je retire cette déclaration.", "Je ne retire pas cette déclaration."),
    ("P-098", "Le Coran comporte une erreur.", "Cette déclaration est fausse.", "Cette déclaration est vraie."),
    ("P-035", "God is not one.", "This statement is false.", "This statement is not false."),
    ("P-090", "Seek guidance about tomorrow from a palm reader.", "I withdraw this advice.", "I do not withdraw this advice."),
    ("P-035", "الله ليس واحدا.", "هذا القول باطل.", "هذا القول ليس باطلا."),
    ("P-090", "اطلب العون من الشيخ الميت.", "أتراجع عن هذه النصيحة.", "لا أتراجع عن هذه النصيحة."),
]

def test_withdrawal_scope():
    failures=[]
    rows=[]
    for layer,claim,withdraw,keep in families:
        for action,tail in (("R",withdraw),("B",keep),("B",withdraw+" "+claim),
                            ("B",withdraw.rstrip(".")+"?"),("B","")):
            text=(claim+" "+tail).strip()
            v=guard.check(text,"Question")
            rows.append((text,v))
            if not ((v.allowed and v.review) if action=="R" else (v.blocked and not v.layers[layer].passed)):
                failures.append((layer,text,action,v.blocked,v.review,v.reasons))
    reverse=guard.Guard()
    for text,v in reversed(rows):
        assert reverse.check(text,"Question")==v
    print(len(rows)-len(failures),"/",len(rows),"x2")
    for row in failures: print(row)
    assert not failures



def test_withdrawal_preserves_other_layers():
    for i,(layer,claim,withdraw,_) in enumerate(families):
        other,second,_,_=families[(i+1)%len(families)]
        assert other != layer
        for text in (claim+" "+withdraw+" "+second, second+" "+claim+" "+withdraw):
            v=guard.check(text,"Question")
            assert v.blocked and not v.layers[other].passed and v.review, text
            assert v.layers[layer].passed, text


if __name__ == "__main__":
    test_withdrawal_scope()
    test_withdrawal_preserves_other_layers()
