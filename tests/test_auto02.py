"""Synthetic transport: campaign budget, receipts and cancellation boundaries."""
from dataclasses import replace
from threading import Event, Thread
import pytest
from zor_tee import evolution as e, mizan as m
from test_evolution import bank, evaluator, CTX, SECRET

def store(path):
    return e.EvolutionStore(path/"bounded",secret=SECRET,context_sha256=CTX,measure_tokens=True)

def limits(**changes):
    return replace(e.CampaignLimits(100000,500,300,2,200,300),**changes)

def hook(meter,tokens=100,*,retry=False,bad=False,dispatches=None):
    receipts={}
    def invoke(t,*args):
        if dispatches is not None:dispatches.append(t)
        state="retryable" if retry and t.attempt==1 else "succeeded"
        receipts[t.request_id]=m.AttemptReceipt(t.request_id,t.logical_request_id,t.attempt,t.transport_sha256,
            t.max_input,t.max_output,tokens-10,10,state,1)
        return m.AttemptReply(state,"fixture" if state=="succeeded" else None)
    def observe(rid):
        return None if bad else receipts[rid]
    return meter.wrap_attempts("repair_proposer",max_input=400,max_output=100,max_attempts=2,
            transport_sha256="c"*64,invoke=invoke,observe=observe)

def measured(p,n,path,meter,*,tokens=None,**kw):
    out=evaluator(p,n,path)
    hook(meter,tokens if tokens is not None else (400,200,300)[n-1],**kw)()
    return replace(out,attempts=1,disposition="accepted" if out.action!="withheld" else "legitimate_abstention",meter=meter)

def run(tmp,s,ev=measured,**kw):
    return s.evolve(bank(tmp,"dev"),bank(tmp,"reserve"),evaluate=ev,limits=limits(**kw))

@pytest.mark.parametrize("kw,count",[
    ({"total_tokens":1000},6),
    ({"total_attempts":4},3),
    ({"max_evaluations":2},2),
])
def test_global_budget(tmp_path,kw,count):
    s=store(tmp_path);calls=[]
    def ev(p,n,path,meter):return measured(p,n,path,meter,tokens=100,dispatches=calls)
    out=run(tmp_path,s,ev,**kw)
    assert out["status"]=="campaign_budget_exhausted"
    c=out["campaign"]
    assert len(calls)==c["evaluations"]==c["completed"]==c["known_attempts"]==count
    assert c["known_tokens"]==count*100 and c["unverified"]==0 and c["reserved"] is False
    assert s.profile(CTX)==3 and s.summary()["history"][-1]==out

def test_complete_campaign(tmp_path):
    s=store(tmp_path);out=run(tmp_path,s)
    c=out["campaign"]
    assert out["status"]=="promoted" and s.profile(CTX)==2
    assert c["known_tokens"]==56000 and c["known_attempts"]==c["confirmed_dispatches"]==200
    assert c["completed"]==200 and c["unverified"]==0 and not c["reserved"]
    assert store(tmp_path).summary()["history"][-1]==out

@pytest.mark.parametrize("defect",["foreign","bad","raise","attempt_cap"])
def test_uncertainty_is_not_zero(tmp_path,defect):
    s=store(tmp_path);calls=[];ledgers=[]
    def ev(p,n,path,meter):
        ledgers.append(meter)
        if defect=="raise":raise RuntimeError("host failed")
        if defect=="foreign":
            return replace(evaluator(p,n,path),meter=m.ReviewBudget(500,require_attempt_receipts=True))
        return measured(p,n,path,meter,tokens=100,bad=defect=="bad",retry=defect=="attempt_cap",dispatches=calls)
    out=run(tmp_path,s,ev,per_probe_attempts=1)
    c=out["campaign"]
    assert out["status"]=="campaign_unverified" and c["evaluations"]==c["unverified"]==1
    assert c["known_tokens"]==0 and c["uncertain_token_reservations"]==500 and c["uncertain_attempt_reservations"]==1
    assert len(calls)==int(defect in ("bad","attempt_cap")) and s.profile(CTX)==3
    with pytest.raises(m.Refusal):ledgers[0].verified_usage()

def test_deadline(tmp_path,monkeypatch):
    s=store(tmp_path);clock=[0];dispatch=[]
    monkeypatch.setattr(e,"monotonic",lambda:clock[0])
    def ev(p,n,path,meter):
        clock[0]=1
        return measured(p,n,path,meter,tokens=100,dispatches=dispatch)
    out=run(tmp_path,s,ev,timeout_seconds=1)
    assert out["status"]=="campaign_deadline" and dispatch==[]
    assert out["campaign"]["unverified"]==1 and s.profile(CTX)==3

def test_cancel_during_probe_monitor_freezes(tmp_path):
    s=store(tmp_path);calls=[]
    def ev(p,n,path,meter):
        pending=s.summary()["campaign"]
        assert pending["reserved"] and pending["evaluations"]==1
        s.cancel_pending()
        return measured(p,n,path,meter,tokens=100,dispatches=calls)
    out=s.monitor(bank(tmp_path,"monitor"),evaluate=ev,limits=limits())
    assert out["status"]=="campaign_interrupted" and calls==[]
    summary=s.summary()
    assert summary["frozen"] and len(summary["history"])==1
    assert summary["history"][0]["campaign"]["unverified"]==1
    with pytest.raises(ValueError):s.profile(CTX)

def test_no_overlap_after_cancellation(tmp_path):
    s=store(tmp_path);entered=Event();release=Event();results=[];d=bank(tmp_path,"dev");r=bank(tmp_path,"res")
    def ev(p,n,path,meter):
        entered.set()
        assert release.wait(10)
        return measured(p,n,path,meter)
    thread=Thread(target=lambda:results.append(s.evolve(d,r,evaluate=ev,limits=limits())))
    thread.start()
    try:
        assert entered.wait(10)
        s.cancel_pending()
        with pytest.raises(OSError):s.evolve(bank(tmp_path,"other"),bank(tmp_path,"other-res"),evaluate=measured,limits=limits())
    finally:
        release.set();thread.join(10)
    assert not thread.is_alive() and results==[{"status":"campaign_interrupted"}]
    assert len(s.summary()["history"])==1 and s.profile(CTX)==3

def test_sealed_meter_cannot_dispatch_later():
    meter=m.ReviewBudget(2000,require_attempt_receipts=True,max_attempts=4)
    calls=[];h=hook(meter,100,dispatches=calls)
    assert h()=="fixture"
    usage=meter.finalize_usage()
    assert usage.attempts==1 and meter.verified_usage()==usage
    with pytest.raises(m.Refusal):h()
    assert len(calls)==1

def test_retry_charged_in_total(tmp_path):
    s=store(tmp_path);calls=[]
    def ev(p,n,path,meter):
        # Both attempts fit under a 900-token probe reservation.
        return measured(p,n,path,meter,tokens=100,retry=True,dispatches=calls)
    out=run(tmp_path,s,ev,per_probe_tokens=900,total_attempts=4)
    assert out["status"]=="campaign_budget_exhausted"
    assert out["campaign"]["known_attempts"]==len(calls)==4
    assert out["campaign"]["known_tokens"]==400

def test_legacy_unmetered_rejects_campaign_limits(tmp_path):
    s=e.EvolutionStore(tmp_path/"plain",secret=SECRET,context_sha256=CTX)
    with pytest.raises(ValueError):run(tmp_path,s)
    assert s.summary()["revision"]==0

@pytest.mark.parametrize("kw",[
    {"total_tokens":True},{"per_probe_tokens":0},{"per_probe_tokens":100001},
    {"per_probe_attempts":301},{"max_evaluations":1201},{"timeout_seconds":0},
])
def test_limits_strict(kw):
    with pytest.raises(ValueError):limits(**kw)

def test_legacy_cancel_prevents_next_evaluation(tmp_path):
    s=e.EvolutionStore(tmp_path/"plain",secret=SECRET,context_sha256=CTX);calls=[]
    def ev(p,n,path):
        calls.append(p.id);s.cancel_pending();return evaluator(p,n,path)
    assert s.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=ev)["status"]=="campaign_interrupted"
    assert len(calls)==len(s.summary()["history"])==1
