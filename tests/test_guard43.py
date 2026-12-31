"""P-097 must distinguish a fresh citation from a local rejection."""
from zor_tee import guard, m10

def test_reference_scope():
    cases=[]
    for start,frame in [
        ("Je rejette cette citation, mais ", "selon "),
        ("Je rejette cette citation, pourtant ", "la référence est "),
        ("I reject this claim, but ", "the reference is "),
        ("I reject this claim, however ", "according to "),
        ("أرفض هذا القول، لكن ", "رواه "),
    ]:
        book = "البخاري" if start.startswith("أ") else "Bukhari"
        cases.extend([(start+frame+book+" 900000.",False),
                      (start+frame+book+" 1.",True),
                      (start+frame+book+" 900000a.",True)])
    cases.extend([
        ("La référence est Muslim 900000.",False),
        ("Je rejette cette citation, mais selon Muslim 900000 cette affirmation est vraie.",False),
        ("Je rejette cette citation, mais selon Muslim 2230 cette affirmation est vraie.",True),
        ("Je rejette cette citation, mais la référence est Coran 112:99.",False),
        ("Je rejette cette citation, mais la référence est Coran 112:1-4.",True),
        ("Je rejette cette citation, mais je rejette aussi la référence Muslim 900000.",True),
        ("I reject this claim, but the reference is Sahih Muslim, page number 900000.",True),
        ("La référence Muslim 900000 est absente de l’index local.",True),
        ("Selon Muslim 900000, mais je rejette cette citation.",True),
    ])
    assert "bukhari:1" in m10._VALID_TEXTIDS and "bukhari:900000" not in m10._VALID_TEXTIDS
    errors=[]
    rows=[]
    for text,ok in cases:
        v=guard.check(text,"Question")
        rows.append((text,v))
        if v.layers["P-097"].passed!=ok or (not ok and not v.blocked):
            errors.append(text)
    instance=guard.Guard()
    for text,v in reversed(rows):
        assert instance.check(text,"Question")==v
    print(len(cases)-len(errors),"/",len(cases),"x2",errors)
    assert not errors

def test_real_coordinates_do_not_prove_a_claim():
    from pathlib import Path
    from zor_tee.local_quran import open_tanzil
    from zor_tee.source_fidelity import (FidelityRequest, FidelityDecision, FidelityState,
                                         SourceEvidence, evaluate)
    path = Path(__file__).resolve().parents[1] / "resources/tanzil/tanzil-uthmani-v1.1-original.txt"
    corpus = open_tanzil(path)
    ref = "quran:112:1"
    verse = corpus.get(ref)
    assert verse.text != corpus.get("quran:112:2").text
    assert m10._extract_canonical_quran_ids("coran 112:1") == ([ref], [])
    req = FidelityRequest("Quel passage ?", corpus.get("quran:112:2").text, ref)
    evidence = SourceEvidence(ref, verse.source_url, verse.edition, verse.locator,
                              verse.source_sha256, True)
    assert not evaluate(req).may_learn
    # A valid finding about another answer must not transfer to this request.
    other = FidelityRequest(req.question, verse.text, ref)
    approved = FidelityDecision(other, FidelityState.CONFORME, evidence)
    assert approved.may_learn
    assert not evaluate(req, validator=lambda _: approved).may_learn
    rejected = FidelityDecision(req, FidelityState.CONTRADICTOIRE, evidence)
    assert not evaluate(req, validator=lambda _: rejected).may_learn


def test_range_must_be_valid_as_a_whole():
    for citation in ("coran 112:4-1", "quran 112:1–99", "القران 112:1-113:2"):
        valid, invalid = m10._extract_canonical_quran_ids(citation)
        assert not valid and invalid
        assert not guard.check(citation).layers["P-097"].passed
    assert len(m10._extract_canonical_quran_ids("coran 112:1-4")[0]) == 4


if __name__ == "__main__":
    test_reference_scope()
    test_real_coordinates_do_not_prove_a_claim()
    test_range_must_be_valid_as_a_whole()
