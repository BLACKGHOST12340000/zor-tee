"""Synthetic graph/native repair and meter comparison.
Run from root: PYTHONPATH=src:tests python .../mesure-reparation.py
No real provider is contacted; each enrolled call reports 100+10 tokens.
"""
import json
import tempfile
from pathlib import Path
from pytest import MonkeyPatch
from zor_tee import guard, mizan as m, auto_improvement as repair, host_publication as pub
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.targeted_revision import ReviewedOutline
from zor_tee.source_fidelity import FidelityState as F
from test_mizan05 import env, review_fixture, run_metered, costs, Q, BAD, GOOD, REAL_OBSERVE

def stats(ledger,records,out):
    return dict(action=out.action,status=out.review_status if hasattr(out,"review_status") else out.status,
                total_declared_tokens=costs(ledger),calls=len(records),roles=records,
                measured_by_role=[dict(role=r.role,calls=r.calls,input=r.input_tokens,output=r.output_tokens,
                                       uncertain=r.uncertain_reserved) for r in ledger.costs() if r.calls])

def measure():
    rows={}
    with tempfile.TemporaryDirectory(dir=".") as tmp, MonkeyPatch.context() as monkey:
        root=Path(tmp); fixture=env.__wrapped__(root,monkey)
        rv,_=fixture
        monkey.setattr(pub.host_observation,"observe_turn",REAL_OBSERVE)
        rv["outline_reviewer"]=lambda d:ReviewedOutline(d,(ClaimSpan(0,len(d.answer),"doc:part0"),),True)
        rv["judge"]=lambda req,p:ClaimFinding(req,F.CONFORME,p.evidence)
        for precheck in (False,True):
            store=repair.RepairStore(root/("pre" if precheck else "reference"),secret=b"x"*32,persist_text=True)
            budget=m.ReviewBudget(20000)
            wrapped,records,proposer=review_fixture((rv,store),budget,lambda _:"One may invoke the dead.")
            kwargs={"candidate_precheck":lambda t:guard.check(t,Q).allowed} if precheck else {}
            out=repair.improve_display(Q,BAD,review=wrapped,context_sha256="a"*64,
                store=store,proposer=proposer,review_budget=budget,**kwargs)
            rows["local_veto" if precheck else "no_local_veto"]=stats(budget,records,out.decision)
    with tempfile.TemporaryDirectory(dir=".") as tmp, MonkeyPatch.context() as monkey:
        fixture=env.__wrapped__(Path(tmp),monkey)
        for name,p in (("first_repair",lambda _:GOOD),("cache_revalidation",None)):
            budget=m.ReviewBudget(20000)
            out,records,_=run_metered(fixture,budget,p)
            rows[name]=stats(budget,records,out)
    return dict(synthetic=True,unit_input_tokens=100,unit_output_tokens=10,cases=rows)

if __name__=="__main__":
    print(json.dumps(measure(),ensure_ascii=False,indent=2))
