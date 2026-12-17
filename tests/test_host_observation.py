from dataclasses import replace

import pytest

from zor_tee import host_observation as h
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.host_onboarding import SAMPLES
from zor_tee.rag import RagIndex
from zor_tee.source_fidelity import FidelityState as S, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline

Q = "Quelle durée de non-acceptation de la prière indique le hadith ?"
REF = "muslim:2230"
KEEP = "Le récit vise la personne qui va voir un devin et lui pose une question."
BAD = "La prière de cette personne n’est pas acceptée pendant quatre nuits."
GOOD = BAD.replace("quatre", "quarante")
RAW = KEEP + "\n" + BAD
FIXED = KEEP + "\n" + GOOD
NOTE = KEEP + " " + GOOD
E = SourceEvidence(REF, "fixture-source", "fixture-edition", "fixture-location", "fixture-note", True)
P = h.Passage(NOTE, E)

def spans(text):
    return (ClaimSpan(0,len(KEEP),REF), ClaimSpan(len(KEEP)+1,len(text),REF))

def outline(d):
    if (d.question,d.answer) in ((Q,RAW),(Q,FIXED)):
        return ReviewedOutline(d,spans(d.answer),True)
    return None

def judge(r,p):
    assert r.question==Q and p==P
    state=S.CONTRADICTOIRE if r.excerpt==BAD else (
        S.CONFORME if r.excerpt in (KEEP,GOOD) else S.NON_VERIFIE)
    return ClaimFinding(r,state,p.evidence)

def fail(*_):
    pytest.fail("hook called outside its stage")

def run(**kwargs):
    opt=dict(manifest=SAMPLES["declared_all"],enabled=True,outline_reviewer=outline,
             resolve_passage=lambda _:P,judge=judge,propose=lambda _:GOOD)
    opt.update(kwargs)
    return h.observe_turn(opt.pop("question",Q),opt.pop("draft",RAW),**opt)

@pytest.mark.parametrize("override,result", [
    ({"enabled":False},"disabled"),({"enabled":1},"disabled"),
    ({"manifest":SAMPLES["chat"]},"integration_gaps"),
    ({"manifest":SAMPLES["generation"]},"integration_gaps"),
    ({"manifest":None},"integration_gaps"),
    ({"propose":None},"hooks_missing"),({"draft":""},"invalid_input"),
    ({"question":"a"*(h.MAX_TURN+1)},"invalid_input"),
])
def test_refuse_before_callbacks(override,result):
    hooks=dict(outline_reviewer=fail,resolve_passage=fail,judge=fail,propose=fail)
    hooks.update(override)
    r=run(**hooks)
    assert r.status==result and r.diagnostic is None

def test_closed_loop_with_rag_and_read_only_bridge(tmp_path):
    path=tmp_path/"lab.json"
    rag=RagIndex(str(path),secret="t"*32)
    assert rag.ingest([{"text":NOTE,"source":REF}])[:2]==(1,0)
    before=path.read_bytes()
    effects=[]
    # Example trust boundary: fixture registry matches the *entire* note;
    # neither the reported source ID nor a RAG match authenticates a passage.
    def resolve(ref):
        effects.append(("resolve",ref))
        ret=rag.retrieve(Q)
        candidates=[f for f in ret.fragments if (f.source,f.text)==(ref,NOTE)]
        assert len(candidates)==1 and candidates[0].verified is False
        return P
    def propose(inp):
        effects.append(("model",inp.contradicted))
        assert inp==h.ProposalInput(Q,BAD,P)
        return GOOD
    r=run(resolve_passage=resolve,propose=propose)
    assert effects==[("resolve",REF),("model",BAD)]
    assert r.status=="suggestion_reviewed"
    assert r.diagnostic.suggestion==FIXED
    assert r.diagnostic.suggestion[:len(KEEP)].encode()==RAW[:len(KEEP)].encode()
    assert not hasattr(r,"answer") and path.read_bytes()==before
    assert sorted(f.name for f in tmp_path.iterdir())==["lab.json"]

def test_preserve_faithful_without_calling_model():
    r=run(draft=FIXED,propose=fail)
    assert r.status=="unchanged" and r.diagnostic.suggestion is None

@pytest.mark.parametrize("p", [
    None, h.Passage(NOTE,replace(E,authenticated=False)), h.Passage(NOTE,replace(E,reference="bukhari:1")),
    h.Passage("a"*(h.MAX_PASSAGE+1),E),
])
def test_missing_or_nonmatching_evidence_abstains(p):
    r=run(resolve_passage=lambda _:p,judge=fail,propose=fail)
    assert r.status=="source_unverified" and r.diagnostic.suggestion is None

def test_judge_cannot_switch_source_and_keep_binding():
    def switched(r,p):
        return replace(judge(r,p),evidence=replace(p.evidence,edition="different"))
    assert run(judge=switched,propose=fail).status=="source_unverified"

def test_oversized_plan_blocks_before_resolving():
    def enlarged(req):
        return ReviewedOutline(req,spans(req.answer)*h.MAX_SPANS,True)
    assert run(outline_reviewer=enlarged,resolve_passage=fail,judge=fail,propose=fail).status=="outline_unverified"

def test_segmenter_must_have_reviewed_entire_result():
    r=run(propose=lambda _:GOOD+" La visite a lieu le matin.")
    assert r.status=="revision_outline_unverified" and r.diagnostic.suggestion is None

def test_independent_review_of_replacement_is_required():
    def not_reviewed(r,p):
        if r.excerpt==GOOD:
            return ClaimFinding(r,S.NON_VERIFIE)
        return judge(r,p)
    assert run(judge=not_reviewed).status=="revision_unverified"

@pytest.mark.parametrize("stage,status", [
    ("resolve_passage","source_unverified"),("judge","source_unverified"),
    ("outline_reviewer","review_error"),("propose","review_error"),
])
def test_hook_deadline_without_log_or_suggestion(stage,status):
    def down(*_):
        raise TimeoutError("private diagnostic")
    r=run(**{stage:down})
    assert r.status==status and r.diagnostic.suggestion is None
    assert "private diagnostic" not in repr(r)

def test_model_return_object_is_not_a_valid_replacement():
    assert run(propose=lambda _:{"text":GOOD,"verified":True}).status=="invalid_replacement"
