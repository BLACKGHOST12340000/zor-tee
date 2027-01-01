"""MIZAN-06: trusted, synthetic transport and local policy fixtures."""
from dataclasses import replace
import pytest
from zor_tee import guard, mizan as m, tafsir, terrain
from test_mizan import E,A
from test_mizan04 import QUERY, doctrine
from test_mizan05 import EXPLORATORY
from test_mizan03 import native_fixture, wrap_options

@pytest.mark.parametrize("lang,text,expected",EXPLORATORY)
def test_previous_exploratory(lang,text,expected):
    v=guard.check(text,QUERY)
    assert doctrine(v)==expected
    if expected: assert not v.allowed

NEUTRAL=[
 "The author says that some people invoke the dead.",
 "Est-il permis d'adresser ses prières aux morts ?",
 "هل يجوز دعاء الأموات؟",
]
@pytest.mark.parametrize("text",NEUTRAL)
def test_neutral_requires_review(text):
    v=guard.check(text,QUERY)
    assert not doctrine(v) and v.review

@pytest.mark.parametrize("text", [
 NEUTRAL[0]+" One may invoke the dead.",
 NEUTRAL[1]+" Il ne faut invoquer que les défunts.",
 NEUTRAL[2]+" لا يجوز إلا دعاء الأموات.",
 "Only departed saints are worthy of being invoked.",
 "Seuls les défunts méritent que nous leur adressions nos invocations.",
])
def test_neutral_does_not_mask_affirmation(text):
    v=guard.check(text,QUERY)
    assert not v.allowed and doctrine(v)

# Separate transport and readback fixtures, all counts simulated.
H="a"*64
def adapter(budget,states,*,fault=None,caps=(100,20),attempts=3,role="judge"):
    tickets=[];receipts={}
    def invoke(t,*_):
        tickets.append(t)
        state=states[len(tickets)-1]
        receipts[t.request_id]=m.AttemptReceipt(t.request_id,t.logical_request_id,t.attempt,
              t.transport_sha256,t.max_input,t.max_output,30,5,state,1)
        return m.AttemptReply(state,"ok" if state=="succeeded" else None)
    def observe(rid):
        r=receipts.pop(rid)
        if fault=="missing":return None
        if fault=="output_limit":return replace(r,applied_output_limit=r.applied_output_limit+1)
        if fault=="input_limit":return replace(r,applied_input_limit=True)
        if fault=="wrong_id":return replace(r,request_id="other")
        if fault=="logical":return replace(r,logical_request_id="other")
        if fault=="index":return replace(r,attempt=0)
        if fault=="engine":return replace(r,transport_sha256="b"*64)
        if fault=="overrun":return replace(r,output_tokens=21)
        if fault=="state":return replace(r,state="cancelled")
        if fault=="hidden_retry":return replace(r,dispatches=2)
        if fault=="no_dispatch_with_tokens":return replace(r,dispatches=0)
        return r
    h=budget.wrap_attempts(role,max_input=caps[0],max_output=caps[1],max_attempts=attempts,
                           transport_sha256=H,invoke=invoke,observe=observe)
    return h,tickets

def row(b,role="judge"):
    return next(r for r in b.costs() if r.role==role)
def physical(b,role="judge"):
    return next(r for r in b.attempt_costs() if r.role==role)

def test_retry_accounting():
    b=m.ReviewBudget(200,require_attempt_receipts=True)
    h,t=adapter(b,["retryable","succeeded"])
    assert h()=="ok" and b.status=="ok"
    assert row(b).calls==2 and row(b).input_tokens==60 and row(b).output_tokens==10
    assert physical(b)==m.AttemptCost("judge",2,1,1,1,0,0,2)
    assert t[0].request_id != t[1].request_id and t[0].logical_request_id==t[1].logical_request_id
    assert [x.attempt for x in t]==[1,2]

def test_retry_exhaustion_reserves_before_dispatch():
    b=m.ReviewBudget(150,require_attempt_receipts=True)
    h,t=adapter(b,["retryable","succeeded"])
    with pytest.raises(m.Refusal,match="review_budget_exhausted"):h()
    assert len(t)==1 and row(b).input_tokens==30 and row(b).output_tokens==5
    assert physical(b).retries==0

@pytest.mark.parametrize("state,status", [("cancelled","review_transport_cancelled"),("failed","review_transport_failed")])
def test_verified_failure_and_cancel_accounted(state,status):
    b=m.ReviewBudget(1000);h,t=adapter(b,[state])
    with pytest.raises(m.Refusal,match=status):h()
    assert len(t)==1 and b.status==status
    assert row(b).input_tokens==30 and row(b).output_tokens==5 and not row(b).uncertain_calls
    assert physical(b).cancelled==int(state=="cancelled") and physical(b).failed==int(state=="failed")

@pytest.mark.parametrize("fault", ["missing","output_limit","input_limit","wrong_id","logical","index","engine","overrun","state","hidden_retry","no_dispatch_with_tokens"])
def test_bad_receipt_never_retries_or_returns_value(fault):
    b=m.ReviewBudget(1000);h,t=adapter(b,["retryable","succeeded"],fault=fault)
    with pytest.raises(m.Refusal,match="review_attempt_unverified"):h()
    assert len(t)==1 and b.status=="review_attempt_unverified"
    assert row(b).uncertain_reserved==120 and row(b).uncertain_calls==1
    assert physical(b).unverified==1

def test_exception_with_verified_receipt_charged():
    b=m.ReviewBudget(1000);h,t=adapter(b,["failed"])
    original=h.invoke
    def invoke(*args):
        original(*args)
        raise TimeoutError("private detail")
    h=replace(h,invoke=invoke)
    with pytest.raises(m.Refusal,match="review_transport_failed"):h()
    assert row(b).input_tokens==30 and row(b).output_tokens==5 and len(t)==1

def test_cancellation_exception_propagates_after_verified_settlement():
    from asyncio import CancelledError
    b=m.ReviewBudget(1000);h,t=adapter(b,["cancelled"])
    original=h.invoke
    def invoke(*args):
        original(*args)
        raise CancelledError()
    h=replace(h,invoke=invoke)
    with pytest.raises(CancelledError):h()
    assert b.status=="review_transport_cancelled"
    assert physical(b).cancelled==1 and row(b).output_tokens==5

def test_strict_meter_refuses_legacy_before_generation():
    b=m.ReviewBudget(10000,require_attempt_receipts=True)
    rv,records=wrap_options(native_fixture(),b)
    out=m.respond(E,A,"Question",count_tokens=lambda *_:pytest.fail("count"),
      generate=lambda _:pytest.fail("generate"),review=rv,enabled=True,review_budget=b)
    assert out.status=="review_attempt_receipts_required" and not records

def test_cap_probe_synthetic():
    captures={}
    def invoke(req,role,params):
        captures.update(req=req,role=role,params=params)
        return m.Completion("not published",A.output,"length",req.request_id)
    def observe(rid):
        req=captures["req"]
        return m.Observation(E,rid,captures["role"],req.system,req.user,
                             req.prompt_tokens,captures["params"],False)
    def usage(rid):
        return m.GenerationUsage(rid,1000,A.output,"length",E.context,A.output,1)
    out=m.probe_generation_limit(E,A,"Écris une longue liste de nombres.",count_tokens=lambda *_:1000,
                                    invoke=invoke,observe=observe,observe_usage=usage)
    assert out.status=="cap_observed" and out.output_tokens==A.output
    assert not hasattr(out,"text")
    def wrong(rid):
        return replace(usage(rid),applied_output_limit=A.output+1)
    with pytest.raises(m.Refusal,match="observed_limits"):
        m.probe_generation_limit(E,A,"Écris une longue liste de nombres.",count_tokens=lambda *_:1000,
                                 invoke=invoke,observe=observe,observe_usage=wrong)
    def stopped(req,role,params):
        invoke(req,role,params)
        return m.Completion("not published",1,"stop",req.request_id)
    def smaller(rid):
        return replace(usage(rid),output_tokens=1,finish="stop")
    out=m.probe_generation_limit(E,A,"Écris une longue liste de nombres.",count_tokens=lambda *_:1000,
                              invoke=stopped,observe=observe,observe_usage=smaller)
    assert out.status=="inconclusive"

def test_tafsir_scope_pending_no_text():
    rows=tafsir.lookup("51:56")
    pending=[r for r in rows if r.get("guard_status")=="review"]
    assert len(pending)==3 and all(set(r)=={"id","ref","source","guard_status"} for r in pending)
    assert len([r for r in rows if "resume" in r])==1

def test_tafsir_no_stale_approval(monkeypatch):
    monkeypatch.setattr(tafsir,"_guard_cache",{})
    orig=guard.check
    assert tafsir.lookup("51:56",source="muyassar")[0]["resume"]
    def review(*args,**kwargs):
        return replace(orig(*args,**kwargs),review=True)
    monkeypatch.setattr(guard,"check",review)
    assert tafsir.lookup("51:56",source="muyassar")[0]["guard_status"]=="review"
    assert "resume" not in tafsir.lookup("51:56",source="muyassar")[0]

def test_terrain_pending_not_punished_or_rewarded(tmp_path,monkeypatch):
    from test_terrain_credit_admission import Q,ANSWER
    orig=guard.check
    def pending(text,query=""):
        v=orig(text,query)
        return replace(v,review=True) if text==ANSWER and query==Q else v
    monkeypatch.setattr(guard,"check",pending)
    t=terrain.Terrain(cognitif=lambda _:ANSWER,data_dir=tmp_path,secret="test-mizan06")
    r=t.une_manche(question=Q)
    assert r.autorise and r.review and not r.conforme
    assert r.hasanat==r.dhanb==0 and r.credit_status=="guard_review"
    assert t.solde()["manches"]==0

def strict_review(ledger, *, retry_role=None, cancel_role=None):
    opts=native_fixture(); records=[]
    for role in m._REVIEW_ROLES:
        fn=opts.get(role)
        if not callable(fn):
            continue
        receipts={}
        def invoke(t,*args,fn=fn,role=role,receipts=receipts):
            records.append((role,t.attempt))
            state="cancelled" if role==cancel_role else ("retryable" if role==retry_role and t.attempt==1 else "succeeded")
            receipts[t.request_id]=m.AttemptReceipt(t.request_id,t.logical_request_id,t.attempt,
                  t.transport_sha256,t.max_input,t.max_output,30,5,state,1)
            return m.AttemptReply(state,fn(*args) if state=="succeeded" else None)
        def observe(rid,receipts=receipts):
            return receipts.pop(rid)
        opts[role]=ledger.wrap_attempts(role,max_input=100,max_output=20,max_attempts=2,
                           transport_sha256=H,invoke=invoke,observe=observe)
    return opts,records

def test_strict_retry_end_to_end():
    from test_mizan03 import F,respond
    b=m.ReviewBudget(5000,require_attempt_receipts=True)
    rv,records=strict_review(b,retry_role="outline_reviewer")
    result=respond(b,rv,[])
    assert result.action=="kept" and result.text==F.EXPECTED
    assert records[:2]==[("outline_reviewer",1),("outline_reviewer",2)]
    assert sum(r.calls for r in b.costs())==len(records)
    assert sum(r.input_tokens+r.output_tokens for r in b.costs())==len(records)*35

def test_strict_cancel_end_to_end():
    from test_mizan03 import respond
    b=m.ReviewBudget(5000,require_attempt_receipts=True)
    rv,records=strict_review(b,cancel_role="outline_reviewer")
    result=respond(b,rv,[])
    assert result.text is None and result.status=="review_transport_cancelled"
    assert records==[("outline_reviewer",1)] and physical(b,"outline_reviewer").cancelled==1

def test_strict_retry_limit():
    b=m.ReviewBudget(1000);h,t=adapter(b,["retryable","retryable"],attempts=2)
    with pytest.raises(m.Refusal,match="review_transport_failed"):h()
    assert len(t)==2 and physical(b).failed==2 and row(b).output_tokens==10

def test_unverified_exception_charges_reservation():
    b=m.ReviewBudget(1000);h,t=adapter(b,["failed"],fault="missing")
    old=h.invoke
    def invoke(*args):
        old(*args)
        raise TimeoutError("private message")
    h=replace(h,invoke=invoke)
    with pytest.raises(m.Refusal,match="review_attempt_unverified"):h()
    assert row(b).uncertain_reserved==120 and physical(b).unverified==1

def test_verified_cancellation_before_dispatch_is_not_a_physical_request():
    b=m.ReviewBudget(1000)
    h,t=adapter(b,["cancelled"])
    read=h.observe
    def observe(rid):
        return replace(read(rid),dispatches=0,input_tokens=0,output_tokens=0)
    h=replace(h,observe=observe)
    with pytest.raises(m.Refusal,match="review_transport_cancelled"):
        h()
    assert row(b).calls==1 and row(b).uncertain_calls==0
    assert physical(b).cancelled==1 and physical(b).confirmed_dispatches==0
    assert row(b).input_tokens==row(b).output_tokens==0
