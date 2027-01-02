"""AUTO-01: bounded repair and synthetic cost-aware evolution.

No real model, source authority or provider telemetry is simulated as real.
"""
from dataclasses import replace
import pytest
from zor_tee import auto_improvement as a, evolution as e, mizan as m
from test_auto_improvement import env, run, BAD, GOOD, Q, SECRET
from test_evolution import bank, evaluator, CTX
from test_mizan import E, A


def test_adaptive_depth_survives_restarts(env):
    review,store=env
    calls=[]
    for _ in range(4):
        reopened=a.RepairStore(store._directory,secret=SECRET)
        r=run((review,reopened),proposer=lambda req:calls.append(req.attempt) or BAD,max_steps=1)
    assert calls==[1]
    assert r.status=="budget_exhausted" and r.decision.text!=GOOD


def test_failed_callback_counts_debited_attempt(env):
    def failed(_):raise RuntimeError("private detail")
    first=run(env,proposer=failed,max_steps=1)
    assert (first.status,first.attempts)==("error",1)
    second=run(env,proposer=lambda _:pytest.fail("persistent depth"),max_steps=1)
    assert second.status=="budget_exhausted" and second.attempts==0


def test_stale_cache_revoked_without_inventing_report(env):
    assert run(env,proposer=lambda _:GOOD).learned
    seen=[]
    def veto(text):seen.append(text);return False
    assert run(env,candidate_precheck=veto).status=="candidate_withheld"
    assert seen==[GOOD]
    assert all(not r["quarantined"] for r in env[1].summary().values())
    assert run(env,candidate_precheck=veto).status=="no_verified_repair"
    assert seen==[GOOD]
    assert run(env,proposer=lambda _:GOOD).decision.text==GOOD


def test_reported_cache_revocation_does_not_lift_quarantine(env):
    review,store=env
    key=a.report_error(Q,BAD,review=review,context_sha256="a"*64,store=store)
    assert run(env,proposer=lambda _:GOOD,candidate_accept=lambda _:True,repair_reported=True).learned
    assert run(env,candidate_accept=lambda _:True,candidate_precheck=lambda _:False,
               repair_reported=True).status=="candidate_withheld"
    assert store.report_snapshot(key)[1] is None
    assert store.is_quarantined(key)
    assert run(env).decision.action=="withheld"


def test_initial_gate_rechecks_context_before_accepting(env,monkeypatch):
    review,_=env
    def drift(*args,**kwargs):
        review["manifest"]["new"]=True
        return a.pub.DisplayDecision("kept",GOOD,"fixture")
    monkeypatch.setattr(a.pub,"decide_display",drift)
    out=run(env,GOOD)
    assert out.decision.action=="withheld" and out.decision.review_status=="context_drift"


def test_no_development_gain_avoids_reserve_calls(tmp_path):
    store=e.EvolutionStore(tmp_path/"state",secret=SECRET,context_sha256=CTX)
    dev=bank(tmp_path,"dev");res=bank(tmp_path,"reserve")
    calls=[]
    def score(p,n,path):
        calls.append(p.id)
        return replace(evaluator(p,n,path),attempts=0)
    out=store.evolve(dev,res,evaluate=score)
    assert out["status"]=="rejected" and out["reserve_evaluated"] is False
    assert len(calls)==120 and all(c.startswith("dev-") for c in calls)
    with pytest.raises(ValueError):store.evolve(dev,res,evaluate=score)


def test_withheld_text_cannot_count_as_correct_abstention(tmp_path):
    store=e.EvolutionStore(tmp_path/"state",secret=SECRET,context_sha256=CTX)
    def leaking(p,n,path):
        out=evaluator(p,n,path)
        return replace(out,text="unreleased") if out.action=="withheld" else out
    assert store.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=leaking)["status"]=="evaluation_failed"
    assert store.profile(CTX)==3


def test_technical_abstention_not_gold_credit(tmp_path):
    store=e.EvolutionStore(tmp_path/"state",secret=SECRET,context_sha256=CTX)
    def broken(p,n,path):
        out=evaluator(p,n,path)
        return replace(out,disposition="technical_failure") if out.action=="withheld" else out
    assert store.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=broken)["status"]=="evaluation_failed"


def strict_usage(tokens,*,legacy=False,bad=False,role="repair_proposer",proposal_calls=1):
    """Synthetic one-attempt receipt; tokens intentionally not inferred."""
    ledger=m.ReviewBudget(3000,require_attempt_receipts=not legacy)
    records={}
    quota=iter([tokens//proposal_calls+(i<tokens%proposal_calls) for i in range(proposal_calls)])
    def invoke(t,*args):
        used=next(quota)
        records[t.request_id]=m.AttemptReceipt(t.request_id,t.logical_request_id,t.attempt,
          t.transport_sha256,t.max_input,t.max_output,used-10,10,"succeeded",1)
        return m.AttemptReply("succeeded","fixture")
    def observe(rid):
        return None if bad else records[rid]
    hook=ledger.wrap_attempts(role,max_input=600,max_output=100,max_attempts=1,
                transport_sha256="c"*64,invoke=invoke,observe=observe)
    if bad:
        with pytest.raises(m.Refusal):hook()
    else:
        for _ in range(proposal_calls):assert hook()=="fixture"
    return ledger


def metered(p,n,path,*,costs=(400,200,300),ledger=None,**kwargs):
    out=evaluator(p,n,path)
    return replace(out,attempts=1,
                   disposition="accepted" if out.action!="withheld" else "legitimate_abstention",
                   meter=strict_usage(costs[n-1],**kwargs) if ledger is None else ledger)


def metered_store(tmp_path):
    return e.EvolutionStore(tmp_path/"metered",secret=SECRET,context_sha256=CTX,measure_tokens=True)


def test_token_qualification_prefers_cheaper_not_shorter_depth(tmp_path):
    store=metered_store(tmp_path)
    out=store.evolve(bank(tmp_path,"dev"),bank(tmp_path,"reserve"),evaluate=metered)
    assert out["status"]=="promoted" and out["candidate"]==2
    assert out["metrics"]["before_tokens"]==12000 and out["metrics"]["after_tokens"]==8000
    assert out["metrics"]["before_attempts"]==out["metrics"]["after_attempts"]==40
    assert store.selection(CTX).metric=="tokens" and store.profile(CTX)==2
    against=e.EvolutionStore(store._directory,secret=SECRET,context_sha256=CTX)
    with pytest.raises(ValueError):against.profile(CTX)


def test_token_mode_refuses_higher_cost_despite_fewer_attempts(tmp_path):
    store=metered_store(tmp_path)
    def increased(p,n,path):
        # More tokens per candidate, even though all candidate attempts are fewer.
        ledger=strict_usage((400,500,200)[n-1],proposal_calls=n)
        return replace(metered(p,n,path,ledger=ledger),attempts=n)
    out=store.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=increased)
    assert out["status"]=="rejected" and out["reserve_evaluated"] is False and store.profile(CTX)==3


@pytest.mark.parametrize("problem",["legacy","bad","missing","reused","unmetered_proposal","missing_disposition","misreported_steps"])
def test_bad_telemetry_cannot_qualify(tmp_path,problem):
    store=metered_store(tmp_path)
    reused=strict_usage(200)
    def evaluate(p,n,path):
        kw={"legacy":True} if problem=="legacy" else {"bad":True} if problem=="bad" else {}
        out=metered(p,n,path,**kw)
        if problem=="missing":out=replace(out,meter=None)
        elif problem=="reused":out=replace(out,meter=reused)
        elif problem=="unmetered_proposal":out=replace(out,meter=strict_usage(200,role="judge"))
        elif problem=="missing_disposition":out=replace(out,disposition=None)
        elif problem=="misreported_steps":out=replace(out,attempts=0)
        return out
    assert store.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=evaluate)["status"]=="evaluation_failed"
    assert store.profile(CTX)==3


def test_token_monitor_rolls_back_when_gain_disappears(tmp_path):
    store=metered_store(tmp_path)
    assert store.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=metered)["candidate"]==2
    out=store.monitor(bank(tmp_path,"monitor"),evaluate=lambda p,n,path:metered(p,n,path,costs=(400,400,300)))
    assert out["status"]=="rolled_back" and out["reason"]=="token_gain_not_retained"
    assert store.profile(CTX)==3 and store.summary()["blocked"]==[2]


def mopts(env,tmp_path,**kw):
    rv,repair=env;rv["language_review"]=lambda *_:True
    context=m.evolution_context(E,A,rv)
    store=e.EvolutionStore(tmp_path/"evolution",secret=SECRET,context_sha256=context,**kw)
    return rv,repair,store,context


@pytest.mark.parametrize("problem",["frozen","pending","context","corrupt","meter_required"])
def test_profile_preflight_before_any_generation(env,tmp_path,problem):
    rv,repair,store,ctx=mopts(env,tmp_path,measure_tokens=problem=="meter_required")
    if problem=="frozen":
        assert store.monitor(bank(tmp_path,"m"),evaluate=lambda *_:None)["status"]=="monitor_failed"
    elif problem=="pending":store._begin(None,bank(tmp_path,"pending"))
    elif problem=="context":store=e.EvolutionStore(tmp_path/"other",secret=SECRET,context_sha256=CTX)
    elif problem=="corrupt":(store._directory/"evolution.json").write_text("{}")
    def forbidden(*_):pytest.fail("profile must be checked before tokens")
    out=m.respond(E,A,Q,enabled=True,count_tokens=forbidden,generate=forbidden,
                 review=rv,improvement_store=repair,evolution_store=store)
    assert out==m.Result("withheld",None,"evolution_profile_unverified")


def test_inflight_evolution_revision_change_vetoes_turn(env,tmp_path,monkeypatch):
    rv,repair,store,ctx=mopts(env,tmp_path)
    def generate(req):
        assert store.monitor(bank(tmp_path,"monitor"),
          evaluate=lambda p,n,path:replace(evaluator(p,n,path),engine_context_sha256=ctx))["status"]=="retained"
        return m.Completion(GOOD,10,"stop",req.request_id)
    monkeypatch.setattr(a,"improve_display",lambda *args,**kw:pytest.fail("stale selection"))
    out=m.respond(E,A,Q,enabled=True,count_tokens=lambda *_:500,generate=generate,
                    review=rv,improvement_store=repair,evolution_store=store)
    assert out==m.Result("withheld",None,"evolution_profile_unverified")


@pytest.mark.parametrize("filename",["repairs.json","repair-budget.json"])
def test_invalid_repair_store_refused_before_generation(env,tmp_path,filename):
    rv,repair,store,ctx=mopts(env,tmp_path)
    (repair._directory/filename).write_text("{}")
    def forbidden(*_):pytest.fail("repair state must be checked before tokens")
    out=m.respond(E,A,Q,enabled=True,count_tokens=forbidden,generate=forbidden,
                  review=rv,improvement_store=repair,evolution_store=store)
    assert out==m.Result("withheld",None,"repair_store_unverified")


def test_retry_count_is_not_logical_repair_depth():
    b=m.ReviewBudget(1000,require_attempt_receipts=True)
    from test_mizan06 import adapter
    h,_=adapter(b,["retryable","succeeded"],role="repair_proposer")
    assert h()=="ok"
    report=b.verified_usage()
    assert report.logical_repair_proposals==1 and report.attempts==2
    assert report.confirmed_dispatches==2 and report.input_tokens+report.output_tokens==70
