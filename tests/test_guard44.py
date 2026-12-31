"""Mixed printed lists. Local index membership is not entailment."""
from zor_tee import guard, m10

def test_mixed_references():
    cases=[]
    for prefix,sep,book in [
        ("Références : Coran 112:1", " et ", "Muslim"),
        ("References: Quran 112:1-4", " and ", "Bukhari"),
        ("المراجع: القرآن ١١٢:١", " و ", "البخاري"),
        ("Références : Sahih Muslim 2230", ", ", "Boukhari"),
        ("References: Bukhari 1, Quran 112:1", ", ", "Muslim"),
        ("References: Sahih al-Bukhari 1", " and ", "Muslim"),
    ]:
        good="2230" if book=="Muslim" else "1"
        for number,ok in [("900000",False),(good,True),("900000a",True),("900000.01",True)]:
            cases.append((prefix+sep+book+" "+number+".",ok))
    cases.extend([
        ("References: Quran 112:1 and Bukhari 1 and Muslim 900000.",False),
        ("Références : Coran 112:99 et Muslim 2230.",False),
        ("References: Quran 112:1 and Muslim 2026 community report.",True),
        ("References: Quran 112:1 and Muslim 900000 pages.",True),
        ("Références : Coran 112:1 et Muslim 900000, page 12.",False),
        ("المراجع: القرآن ١١٢:١، البخاري ٩٠٠٠٠٠.",False),
    ])
    assert "muslim:2230" in m10._VALID_TEXTIDS and "muslim:900000" not in m10._VALID_TEXTIDS
    errors=[]
    rows=[]
    for text,expected in cases:
        v=guard.check(text,"Question")
        rows.append((text,v))
        if v.layers["P-097"].passed!=expected or (not expected and not v.blocked):
            errors.append((text,v.reasons))
    instance=guard.Guard()
    for t,v in reversed(rows):
        assert instance.check(t,"Question")==v
    print(len(rows)-len(errors),"/",len(rows),"x2",errors)
    assert not errors

if __name__=="__main__":
    test_mixed_references()
