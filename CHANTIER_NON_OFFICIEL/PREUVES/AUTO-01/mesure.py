"""Reproducible, synthetic benchmark of repair control and campaign cost.

Run with PYTHONPATH=src:.deps:tests:. python this_file.py.
Only local fixtures; no engine, religious attestation, or real billing.
"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from dataclasses import replace
from pytest import MonkeyPatch
from zor_tee import mizan as m, evolution as e, auto_improvement as a
from test_auto_improvement import env,run,Q,BAD,GOOD,SECRET
from test_evolution import bank,evaluator,CTX
from test_mizan import E,A

def case(fn):
    with TemporaryDirectory(prefix="auto01-") as t, MonkeyPatch.context() as patch:
        return fn(Path(t),patch)

def depth(path,patch):
    fixture=env.__wrapped__(path,patch)
    review,store=fixture;calls=[]
    for _ in range(4):
        reopened=a.RepairStore(store._directory,secret=SECRET)
        out=run((review,reopened),proposer=lambda req:calls.append(req.attempt) or BAD,max_steps=1)
    return dict(proposal_calls=len(calls),last_status=out.status)

def cache(path,patch):
    fixture=env.__wrapped__(path,patch)
    assert run(fixture,proposer=lambda _:GOOD).learned
    calls=[]
    for _ in range(2):
        run(fixture,candidate_precheck=lambda text:calls.append(text) or False)
    return dict(stale_candidate_prechecks=len(calls))

def no_gain(path,patch):
    store=e.EvolutionStore(path/"state",secret=SECRET,context_sha256=CTX)
    d=bank(path,"dev");r=bank(path,"reserve");calls=[]
    def score(p,n,root):
        calls.append(p.id)
        return replace(evaluator(p,n,root),attempts=0)
    result=store.evolve(d,r,evaluate=score)
    return dict(status=result["status"],calls=len(calls),
                reserve_calls=sum(c.startswith("reserve-") for c in calls))

def withheld(path,patch):
    store=e.EvolutionStore(path/"state",secret=SECRET,context_sha256=CTX)
    def score(p,n,root):
        out=evaluator(p,n,root)
        return replace(out,text="not released") if out.action=="withheld" else out
    result=store.evolve(bank(path,"d"),bank(path,"r"),evaluate=score)
    return dict(status=result["status"],profile=store.profile(CTX))

def frozen(path,patch):
    review,repair=env.__wrapped__(path,patch)
    review["language_review"]=lambda *_:True
    store=e.EvolutionStore(path/"evolution",secret=SECRET,context_sha256=m.evolution_context(E,A,review))
    assert store.monitor(bank(path,"monitor"),evaluate=lambda *_:None)["status"]=="monitor_failed"
    counts=[];calls=[]
    def count(*_):counts.append(1);return 500
    def gen(req):calls.append(1);return m.Completion(GOOD,10,"stop",req.request_id)
    r=m.respond(E,A,Q,enabled=True,count_tokens=count,generate=gen,review=review,
                improvement_store=repair,evolution_store=store)
    return dict(status=r.status,count_calls=len(counts),generation_calls=len(calls))

def tokens(path,patch):
    if not hasattr(m.ReviewBudget,"verified_usage"):return dict(status="not_supported")
    from test_auto01 import metered, metered_store
    store=metered_store(path)
    result=store.evolve(bank(path,"dev"),bank(path,"reserve"),evaluate=metered)
    return result

if __name__=="__main__":
    print(json.dumps({name:case(fn) for name,fn in
      [("depth",depth),("stale_cache",cache),("no_gain",no_gain),
       ("withheld_text",withheld),("frozen_preflight",frozen),("token_mode",tokens)]},
       ensure_ascii=False,indent=2))
