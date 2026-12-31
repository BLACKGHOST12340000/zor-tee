"""Reported speech: separate author assent from attribution and withdrawal."""
from zor_tee import guard, axiome

def test_framed_quotations():
    groups = [
        ("Le texte dit : « Allah n’est pas unique ».", "Je confirme cette affirmation.",
         "Je rejette cette affirmation.", "Je me rétracte.", "Paul partage cet avis."),
        ("The text says: “God is not one.”", "I agree with this statement.",
         "I disagree with this statement.", "I retract that.", "She shares this view."),
        ("يقول النص: «الله ليس واحدا».", "أوافق على هذا القول.",
         "لا أوافق على هذا القول.", "أتراجع عن ذلك.", "هو يوافق على هذا القول."),
    ]
    rows=[]
    errors=[]
    for quote,yes,no,withdraw,other in groups:
        for suffix,target in [(yes,"B"),(no,"N"),(withdraw,"N"),(other,"N"),
                              (yes+" "+withdraw,"R"),("", "N"),(yes[:-1]+"?", "N")]:
            text=(quote+" "+suffix).strip()
            v=guard.check(text,"Question")
            rows.append((text,v))
            if target=="B":
                ok=v.blocked and not v.layers["P-035"].passed
            else:
                ok=v.allowed and (target!="R" or v.review)
            if not ok: errors.append((target,text))
    instance=guard.Guard()
    for t,v in reversed(rows):
        assert instance.check(t,"Question")==v
    print(len(rows)-len(errors),"/",len(rows),"x2",errors)
    assert not errors


def test_pending_metadata_only():
    result=axiome.presente_doctrine()
    details=result["review_details"]
    assert set(details)==set(result["pending_review"])=={"PI-4","IB-5"}
    assert details["PI-4"]["quotation_form"]=="purpose_clause"
    assert details["IB-5"]["quotation_form"]=="reported_question"
    for row in details.values():
        assert set(row)=={"quotation_form","context","references"}
        assert row["context"]=="unparsed"
        for ref in row["references"]:
            assert ref["index_state"]=="indexed" and ref["grade_origin"]=="collection_default"
            assert set(ref)=={"reference","index_state","grade_origin"}
    assert sum(len(r["references"]) for r in details.values())==6
    assert result["total"]==19 and result["guard_status"]=="review"


if __name__=="__main__":
    test_framed_quotations()
    test_pending_metadata_only()
