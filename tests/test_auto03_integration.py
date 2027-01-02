"""Additional checked-path regressions: report correction and scope separation."""
from test_auto03 import setup, gen, call, wrap
from test_auto_improvement import env, Q, BAD, GOOD
from test_mizan01 import checked
from test_mizan import E, B
from zor_tee import mizan as m


def test_explicit_checked_report_remediation(tmp_path,env,checked):
    receipt,b,kw,calls,_=setup(tmp_path,env,checked,proposer=lambda _:GOOD,store=False)
    k=m.report_error_checked(tmp_path,E,receipt,Q,BAD,key=kw["key"],count_tokens=kw["count_tokens"],
                             review=kw["review"],improvement_store=kw["improvement_store"])
    kw["repair_reported"]=True
    t,g=gen()
    out=call(tmp_path,receipt,kw,t)
    assert (out.action,out.text)==("corrected",GOOD),out
    assert calls.count("repair_proposer")==1
    assert kw["improvement_store"].is_quarantined(k)
    assert kw["improvement_store"].report_snapshot(k)[1] is not None
    receipt,b2,kw2,calls2,_=setup(tmp_path,env,checked,store=False)
    t2,g2=gen()
    denied=call(tmp_path,receipt,kw2,t2)
    assert denied.action=="withheld" and denied.text is None and "repair_proposer" not in calls2


def test_raw_cache_not_transferred_to_checked_receipt(tmp_path,env,checked):
    b=m.ReviewBudget(10000,require_attempt_receipts=True)
    rv,repair,p,calls=wrap(env,b,proposer=lambda _:GOOD)
    t,g=gen()
    generator=m.checked_attempt_generator(E,budget=b,**t)
    raw=m.respond(E,B,Q,count_tokens=lambda *_:1000,generate=generator,review=rv,
                  enabled=True,improvement_store=repair,repair_proposer=p,
                  generation_budget=b,review_budget=b)
    assert (raw.action,raw.text)==("corrected",GOOD),raw
    receipt,b2,kw,calls2,_=setup(tmp_path,env,checked,store=False)
    t2,g2=gen()
    out=call(tmp_path,receipt,kw,t2)
    assert out.action=="withheld" and out.text is None
    assert "repair_proposer" not in calls2


def test_checked_bad_proposal_receipt_never_learns(tmp_path,env,checked):
    receipt,b,kw,calls,_=setup(tmp_path,env,checked,store=False,
                               proposer=lambda _:GOOD,bad_receipt="repair_proposer")
    t,g=gen()
    result=call(tmp_path,receipt,kw,t)
    assert result.action=="withheld" and result.text is None
    assert b.status=="review_attempt_unverified" and calls.count("repair_proposer")==1
    assert not any(x["learned"] for x in env[1].summary().values())


def test_campaign_dispatch_gate_is_preserved(tmp_path,env,checked):
    gates=[]
    def campaign_gate():
        gates.append(1)
        if len(gates)>1:raise RuntimeError("campaign interrupted")
    b=m.ReviewBudget(10000,require_attempt_receipts=True,max_attempts=10,before_dispatch=campaign_gate)
    receipt,b,kw,calls,_=setup(tmp_path,env,checked,budget=b,store=False,proposer=lambda _:GOOD)
    t,g=gen(states=("retryable","succeeded"))
    result=call(tmp_path,receipt,kw,t)
    assert result.action=="withheld" and result.text is None and len(g)==1 and not calls
    assert b.status=="review_dispatch_stopped" and len(gates)==2
