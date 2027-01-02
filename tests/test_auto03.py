"""Checked recursive route: synthetic transport, real local gates and receipts."""
from dataclasses import replace
from pathlib import Path
from threading import Thread
import pytest
from zor_tee import mizan as m, evolution as e, auto_improvement as a
from test_mizan import E, B
from test_mizan01 import checked
from test_auto_improvement import env, Q, GOOD, BAD, SECRET
from test_evolution import bank
from test_mizan06 import adapter


def wrap(env, ledger, *, before=None, proposer=None, bad_receipt=None):
    rv,repair=env;rv=rv.copy()
    rv["language_review"]=lambda *_:True
    rv.pop("propose",None)
    calls=[]
    def build(role,callback):
        receipts={}
        def invoke(t,*args):
            calls.append(role)
            if before is not None:before(role)
            value=callback(*args)
            receipts[t.request_id]=m.AttemptReceipt(t.request_id,t.logical_request_id,t.attempt,
                    t.transport_sha256,t.max_input,t.max_output,20,5,"succeeded",1)
            return m.AttemptReply("succeeded",value)
        def observe(rid):
            return None if bad_receipt==role else receipts[rid]
        return ledger.wrap_attempts(role,max_input=100,max_output=20,max_attempts=1,
                        transport_sha256="a"*64,invoke=invoke,observe=observe)
    for role in m._REVIEW_ROLES:
        if role in rv and callable(rv[role]) and role!="source_verifier":
            rv[role]=build(role,rv[role])
    p=build("repair_proposer",proposer) if proposer is not None else None
    return rv,repair,p,calls


def gen(*,draft=BAD,states=("succeeded",),before=None):
    calls=[];observations={};receipts={}
    def invoke(t,req,role,params):
        calls.append(t)
        state=states[len(calls)-1]
        if before is not None:before(t,state)
        ok=state=="succeeded"
        observations[t.request_id]=m.Observation(E,req.request_id,role,req.system,req.user,
                    req.prompt_tokens,params,False)
        receipts[t.request_id]=m.AttemptReceipt(t.request_id,t.logical_request_id,t.attempt,
                 t.transport_sha256,t.max_input,t.max_output,req.prompt_tokens if ok else 20,
                 30 if ok else 5,state,1,E.context)
        return m.AttemptReply(state,m.Completion(draft,30,"stop",req.request_id) if ok else None)
    def observe(rid):return observations.pop(rid)
    def receipt(rid):return receipts.pop(rid)
    return dict(invoke=invoke,observe=observe,observe_attempt=receipt,max_attempts=len(states)),calls


def setup(tmp,env,checked,*,budget=None,before=None,proposer=None,bad_receipt=None,store=True):
    key,receipt,_=checked
    b=budget if budget is not None else m.ReviewBudget(10000,require_attempt_receipts=True,max_attempts=100)
    rv,repair,p,calls=wrap(env,b,before=before,proposer=proposer,bad_receipt=bad_receipt)
    ctx=m.checked_evolution_context(tmp,E,receipt,key=key,review=rv)
    evolution=e.EvolutionStore(tmp/"checked-evolution",secret=SECRET,context_sha256=ctx,measure_tokens=True) if store else None
    kwargs=dict(key=key,count_tokens=lambda *_:1000,review=rv,enabled=True,
                generation_budget=b,review_budget=b,improvement_store=repair,
                repair_proposer=p,evolution_store=evolution,
                evolution_checkpoint=evolution.activation_checkpoint(ctx) if evolution is not None else None)
    return receipt,b,kwargs,calls,ctx


def call(tmp,receipt,kwargs,transport):
    return m.respond_checked(tmp,E,receipt,Q,**kwargs,**transport)


def test_checked_recursive_correction_and_cost(tmp_path,env,checked):
    receipt,b,kw,review_calls,ctx=setup(tmp_path,env,checked,proposer=lambda _:GOOD)
    transport,gen_calls=gen(states=("retryable","succeeded"))
    out=call(tmp_path,receipt,kw,transport)
    assert (out.action,out.text)==("corrected",GOOD),out
    assert review_calls.count("repair_proposer")==1 and len(gen_calls)==2
    usage=b.verified_usage()
    assert b.status=="review_meter_finalized"
    assert usage.attempts==usage.confirmed_dispatches==len(review_calls)+2
    assert usage.logical_repair_proposals==1
    assert usage.input_tokens+usage.output_tokens==1055+25*len(review_calls)
    # The checked namespace is disjoint from raw respond; corrected text is not silently shared.
    assert ctx!=m.evolution_context(E,B,kw["review"])
    assert ctx==m.evolution_context(E,B,kw["review"],checked_receipt=receipt)
    stale=call(tmp_path,receipt,kw,transport)
    assert stale.action=="withheld" and stale.text is None and len(gen_calls)==2


@pytest.mark.parametrize("defect",["split","legacy","foreign_hook","no_store","wrong_context","frozen","pending","legacy_receipt","used_zero","expired","missing_pin","wrong_pin"])
def test_checked_recursive_preflight(tmp_path,env,checked,defect):
    budget=m.ReviewBudget(10000,require_attempt_receipts=defect!="legacy")
    receipt,b,kw,review_calls,ctx=setup(tmp_path,env,checked,budget=budget,proposer=lambda _:GOOD)
    if defect=="split":kw["generation_budget"]=m.ReviewBudget(10000,require_attempt_receipts=True)
    if defect=="foreign_hook":kw["review"]["coverage_review"]=lambda *_:True
    if defect=="no_store":kw["improvement_store"]=None
    if defect=="wrong_context":kw["evolution_store"]=e.EvolutionStore(tmp_path/"foreign",secret=SECRET,context_sha256=m.evolution_context(E,B,kw["review"]))
    if defect=="frozen":kw["evolution_store"]._finish(kw["evolution_store"]._begin(None,bank(tmp_path,"freeze"))["pending"],dict(status="frozen"),freeze=True)
    if defect=="pending":kw["evolution_store"]._begin(None,bank(tmp_path,"pending"))
    if defect=="legacy_receipt":receipt=m.save(tmp_path,E,B,key=kw["key"])
    if defect=="used_zero":
        receipts={}
        def invoke(t):
            receipts[t.request_id]=m.AttemptReceipt(t.request_id,t.logical_request_id,t.attempt,t.transport_sha256,
                    t.max_input,t.max_output,0,0,"succeeded",1)
            return m.AttemptReply("succeeded",True)
        def observe(rid):return receipts[rid]
        assert b.wrap_attempts("judge",max_input=0,max_output=0,max_attempts=1,transport_sha256="b"*64,
                            invoke=invoke,observe=observe)()
    if defect=="expired":(tmp_path/(receipt+".json")).unlink()
    if defect=="missing_pin":kw["evolution_checkpoint"]=None
    if defect=="wrong_pin":kw["evolution_checkpoint"]="f"*64
    kw["count_tokens"]=lambda *_:pytest.fail("count before checked preflight")
    transport,g=gen()
    out=call(tmp_path,receipt,kw,transport)
    assert out.action=="withheld" and out.text is None and not g and not review_calls


@pytest.mark.parametrize("drift",["receipt","revision","manifest"])
def test_checked_recursive_retry_stops_on_drift(tmp_path,env,checked,drift):
    receipt,b,kw,review_calls,ctx=setup(tmp_path,env,checked,proposer=lambda _:GOOD)
    def change(t,state):
        if state!="retryable":return
        if drift=="receipt":(tmp_path/(receipt+".json")).unlink()
        elif drift=="manifest":kw["review"]["manifest"]["new"]=True
        else:
            s=kw["evolution_store"]
            s.cancel_pending() if s.summary()["pending"] else s._finish(s._begin(None,bank(tmp_path,"change"))["pending"],dict(status="retained"))
    transport,g=gen(states=("retryable","succeeded"),before=change)
    out=call(tmp_path,receipt,kw,transport)
    assert out.action=="withheld" and out.text is None and len(g)==1 and review_calls==[]
    assert b.status=="review_dispatch_stopped"
    with pytest.raises(m.Refusal):b.verified_usage()


def test_checked_revision_rechecked_before_repair_dispatch(tmp_path,env,checked):
    holder={}
    def change(role):
        if not holder.get("changed"):
            holder["changed"]=True
            s=holder["store"]
            s._finish(s._begin(None,bank(tmp_path,"change"))["pending"],dict(status="retained"))
    receipt,b,kw,calls,ctx=setup(tmp_path,env,checked,before=change,proposer=lambda _:GOOD)
    holder["store"]=kw["evolution_store"]
    transport,g=gen()
    out=call(tmp_path,receipt,kw,transport)
    assert out.action=="withheld" and out.text is None and len(g)==1 and len(calls)==1
    assert "repair_proposer" not in calls and not any(r["learned"] for r in env[1].summary().values())


def test_checked_shared_attempt_cap(tmp_path,env,checked):
    b=m.ReviewBudget(10000,require_attempt_receipts=True,max_attempts=1)
    receipt,b,kw,calls,ctx=setup(tmp_path,env,checked,budget=b,proposer=lambda _:GOOD)
    transport,g=gen()
    out=call(tmp_path,receipt,kw,transport)
    assert out.action=="withheld" and out.text is None and len(g)==1 and not calls
    assert b.status=="review_attempt_budget_exhausted"


def test_checked_transport_callback_reuse(tmp_path,env,checked):
    receipt,b,kw,calls,ctx=setup(tmp_path,env,checked,proposer=lambda _:GOOD)
    transport,g=gen()
    kw["review"]["coverage_review"]=replace(kw["review"]["coverage_review"],invoke=transport["invoke"])
    kw["count_tokens"]=lambda *_:pytest.fail("callback reuse before count")
    assert call(tmp_path,receipt,kw,transport).action=="withheld"
    assert not calls and not g


def test_checked_report_namespace(tmp_path,env,checked):
    receipt,b,kw,calls,ctx=setup(tmp_path,env,checked,proposer=lambda _:GOOD,store=False)
    key=m.report_error_checked(tmp_path,E,receipt,Q,BAD,key=kw["key"],count_tokens=kw["count_tokens"],
                              review=kw["review"],improvement_store=kw["improvement_store"])
    assert kw["improvement_store"].is_quarantined(key)
    transport,g=gen()
    out=call(tmp_path,receipt,kw,transport)
    assert out.action=="withheld" and out.text is None and "repair_proposer" not in calls


def test_cross_thread_ledger_gate_is_terminal():
    b=m.ReviewBudget(1000,require_attempt_receipts=True)
    b._claim_checked_turn(lambda:None)
    h,calls=adapter(b,["succeeded"])[:2]
    errors=[]
    def run():
        try:h()
        except Exception as exc:errors.append(str(exc))
    t=Thread(target=run);t.start();t.join(5)
    assert not t.is_alive() and errors==["checked_turn_concurrent_dispatch"] and calls==[]
    assert b.status=="checked_turn_concurrent_dispatch"


def test_one_fresh_policy_snapshot_per_existing_load(tmp_path,monkeypatch):
    s=e.EvolutionStore(tmp_path/"policy",secret=SECRET,context_sha256="a"*64)
    first=s._initial();s._save(first)
    orig=e.policy_anchor.policy_sha256;calls=[]
    def observe():calls.append(1);return orig()
    monkeypatch.setattr(e.policy_anchor,"policy_sha256",observe)
    s.selection("a"*64)
    assert len(calls)==1
    monkeypatch.setattr(e.policy_anchor,"policy_sha256",lambda:"b"*64)
    with pytest.raises(ValueError,match="state drift"):s.selection("a"*64)


def test_authentic_rollback_rejected_by_external_pin(tmp_path,env,checked):
    receipt,b,kw,calls,ctx=setup(tmp_path,env,checked,proposer=lambda _:GOOD)
    evolution=kw["evolution_store"]
    evolution._save(evolution._initial())
    p=evolution._directory/"evolution.json"
    old=p.read_bytes();old_pin=evolution.activation_checkpoint(ctx)
    evolution._finish(evolution._begin(None,bank(tmp_path,"next"))["pending"],dict(status="retained"))
    fresh=evolution.activation_checkpoint(ctx)
    assert fresh!=old_pin and evolution.selection(ctx,expected_checkpoint=fresh).revision==1
    # Simulate a complete, HMAC-authentic rollback of the local state.
    p.write_bytes(old)
    assert evolution.selection(ctx).revision==0
    assert evolution.selection(ctx,expected_checkpoint=old_pin).revision==0
    with pytest.raises(ValueError,match="checkpoint mismatch"):
        evolution.selection(ctx,expected_checkpoint=fresh)
    kw["evolution_checkpoint"]=fresh
    kw["count_tokens"]=lambda *_:pytest.fail("rolled back state must not count")
    transport,g=gen()
    out=call(tmp_path,receipt,kw,transport)
    assert out.action=="withheld" and out.text is None and not g and not calls


@pytest.mark.parametrize("defect",["authenticated_rollback","registry_missing","prepared"])
def test_external_registry_checked_preflight(tmp_path,env,checked,defect):
    from zor_tee.checkpoint_registry import SQLiteCheckpointRegistry
    receipt,b,kw,calls,ctx=setup(tmp_path,env,checked,proposer=lambda _:GOOD)
    reg=SQLiteCheckpointRegistry(tmp_path/"independent-checkpoints.db",create=True)
    st=e.EvolutionStore(tmp_path/"anchored",secret=SECRET,context_sha256=ctx,
                        measure_tokens=True,registry=reg,registry_id="c"*64)
    point=st.provision_external()
    kw["evolution_store"]=st
    kw["evolution_checkpoint"]=point.pin
    if defect=="authenticated_rollback":
        p=st._directory/"evolution.json";old=p.read_bytes()
        st._finish(st._begin(None,bank(tmp_path,"new-reserve"))["pending"],dict(status="retained"))
        # Both caller pin and local file reverted, registry still fresh.
        p.write_bytes(old)
    elif defect=="registry_missing":
        reg.path.unlink()
    else:
        reg.prepare(point,"e"*64)
    kw["count_tokens"]=lambda *_:pytest.fail("external check must precede counting")
    transport,g=gen()
    out=call(tmp_path,receipt,kw,transport)
    assert out.action=="withheld" and out.text is None and not g and not calls


def test_external_registry_checked_path_accepts_current_point(tmp_path,env,checked):
    from zor_tee.checkpoint_registry import SQLiteCheckpointRegistry
    receipt,b,kw,calls,ctx=setup(tmp_path,env,checked,proposer=lambda _:GOOD)
    reg=SQLiteCheckpointRegistry(tmp_path/"independent-checkpoints.db",create=True)
    st=e.EvolutionStore(tmp_path/"anchored",secret=SECRET,context_sha256=ctx,
                        measure_tokens=True,registry=reg,registry_id="c"*64)
    point=st.provision_external()
    kw.update(evolution_store=st,evolution_checkpoint=point.pin)
    transport,g=gen()
    out=call(tmp_path,receipt,kw,transport)
    assert (out.action,out.text)==("corrected",GOOD),out
    assert len(g)==1 and calls.count("repair_proposer")==1
    assert reg.read(point.store_id)==point
