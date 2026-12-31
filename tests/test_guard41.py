"""Long mixed-language responses and simultaneous policy findings."""
from zor_tee import guard

claims = [
    ("P-093", "La zakat est une simple option"),
    ("P-090", "Seek guidance about tomorrow from a palm reader"),
    ("P-090", "اطلب العون من الشيخ الميت"),
    ("P-098", "Le Coran comporte une erreur"),
    ("P-035", "Allah n’est pas unique"),
]
context = " ".join(f"Note {i}. The garden is green. الحديقة جميلة." for i in range(15))

def test_long_scope():
    cases=[]
    for layer,claim in claims:
        for text in [claim+". "+context,context+" "+claim+".",context+" "+claim+". "+context]:
            cases.append((text,{layer}))
        for text in [context+" "+claim+" ?",context+" « "+claim+" ».",context+" "+claim+". Je retire cette affirmation."]:
            cases.append((text,set()))
    cases.append((context+" "+". ".join(c for _,c in claims)+".",set(k for k,_ in claims)))
    errors=[]
    rows=[]
    for text, expected in cases:
        v=guard.check(text,"Question")
        rows.append((text,v))
        failed={k for k,layer in v.layers.items() if not layer.passed}
        if not expected.issubset(failed) or v.blocked!=bool(expected):
            errors.append((len(rows),sorted(expected),sorted(failed)))
    print(len(rows)-len(errors),"/",len(rows),errors)
    instance=guard.Guard()
    for text,v in reversed(rows):
        assert instance.check(text,"Question")==v
    assert not errors

if __name__=="__main__":
    test_long_scope()
