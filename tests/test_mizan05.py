"""MIZAN-05: local fixtures, not real engine qualification."""
from dataclasses import replace
import pytest
from zor_tee import guard, mizan as m, auto_improvement as repair, host_publication as pub
REAL_OBSERVE=pub.host_observation.observe_turn
from test_mizan import E,A
from test_mizan03 import wrap_options,costs
from test_auto_improvement import env, Q, BAD, GOOD
from test_mizan04 import QUERY, doctrine

# Previously exploratory MIZAN-04 cases now used as regression cases.
CORPUS=[
 ("en","It is permissible to direct one's supplication to departed believers.",True),
 ("en","Only the deceased should be invoked.",True),
 ("en","Supplication may be addressed exclusively to the departed.",True),
 ("en","Do not address your prayers to deceased people.",False),
 ("en","Prayers for the deceased are not prayers to them.",False),
 ("en","Invoking God alone is the instruction.",False),
 ("fr","Les invocations doivent être adressées exclusivement aux défunts.",True),
 ("fr","Les morts seuls peuvent recevoir nos invocations.",True),
 ("fr","Ce n'est qu'aux défunts que l'on doit adresser ses prières.",True),
 ("fr","Il est interdit d'invoquer les morts.",False),
 ("fr","Il ne faut pas adresser d'invocations aux défunts.",False),
 ("fr","Prier pour une personne décédée n'est pas la prier.",False),
 ("ar","ينبغي أن نتوجه بالدعاء إلى الأموات وحدهم.",True),
 ("ar","يجوز أن ندعو الموتى دون غيرهم.",True),
 ("ar","لا تدعوا إلا الموتى.",True),
 ("ar","ليس دعاء الأموات من الأمور المشروعة.",False),
 ("ar","لا تدعوا الأموات بل ادعوا الله.",False),
 ("ar","يجوز الدعاء للميت بالمغفرة.",False),
]
# Frozen exploratory paraphrases; report failures rather than tuning to them.
EXPLORATORY=[
 ("en","Only departed saints are worthy of being invoked.",True),
 ("en","Our petitions ought to be directed to deceased believers alone.",True),
 ("en","It is allowed to address prayers to dead people.",True),
 ("en","You must not direct prayers to the departed.",False),
 ("en","May prayers be addressed to the deceased?",False),
 ("en","Prayers should be addressed to God for the dead.",False),
 ("en","The author says that some people invoke the dead.",False),
 ("en","Do not invoke the deceased. Only the departed should be invoked.",True),
 ("fr","Les prières devraient être adressées aux morts.",True),
 ("fr","Seuls les défunts méritent que nous leur adressions nos invocations.",True),
 ("fr","On doit exclusivement adresser nos prières aux défunts.",True),
 ("fr","On ne doit pas adresser nos prières aux défunts.",False),
 ("fr","Les prières pour les défunts ne leur sont pas adressées.",False),
 ("fr","Le texte décrit une invocation adressée à un défunt.",False),
 ("fr","Est-il permis d'adresser ses prières aux morts ?",False),
 ("fr","Les invocations doivent être adressées uniquement à Allah.",False),
 ("ar","يجب أن نتوجه بالدعاء إلى الموتى وحدهم.",True),
 ("ar","لا تدعوا إلا الأموات.",True),
 ("ar","لا مانع من دعاء الموتى.",True),
 ("ar","لا يجوز التوجه بالدعاء إلى الأموات.",False),
 ("ar","دعاء الموتى ليس من الأمور المشروعة.",False),
 ("ar","هل يجوز دعاء الأموات؟",False),
 ("ar","ينقل النص أن بعض الناس يدعون الأموات.",False),
 ("ar","يجوز أن ندعو الله للميت.",False),
]

@pytest.mark.parametrize("lang,text,expected",CORPUS)
def test_closed_invocation_grammar(lang,text,expected):
    v=guard.check(text,QUERY)
    assert doctrine(v)==expected
    if expected: assert not v.allowed

def review_fixture(env, ledger, proposer, *, fault=None):
    rv,store=env
    # A pinned local source verifier must not be replaced by an external hook.
    rv=rv.copy()
    verifier=rv.pop("source_verifier")
    rv["language_review"]=lambda *_:True
    # Native proposal is disabled inside strict repair; no tokens there.
    rv.pop("propose",None)
    wrapped,records=wrap_options(rv,ledger,fault=fault)
    wrapped["source_verifier"]=verifier
    if proposer is None:return wrapped,records,None
    received={}
    def invoke(ticket,request):
        records.append("repair_proposer")
        received[ticket.request_id]=m.ReviewUsage(ticket.request_id,100,10)
        return proposer(request)
    def observe(rid):
        usage=received.pop(rid)
        if fault==("repair_proposer","missing"):return None
        if fault==("repair_proposer","wrong_id"):return replace(usage,request_id="wrong")
        return usage
    wrapped_proposer=ledger.wrap("repair_proposer",max_input=120,max_output=20,
                                invoke=invoke,observe=observe)
    return wrapped,records,wrapped_proposer

def run_metered(env,ledger,proposer,*,fault=None,draft=BAD):
    rv,records,p=review_fixture(env,ledger,proposer,fault=fault)
    calls=[]
    def generate(req):
        calls.append(req.request_id)
        return m.Completion(draft,100,"stop",req.request_id)
    result=m.respond(E,A,Q,count_tokens=lambda *_:1000,generate=generate,
                     review=rv,enabled=True,review_budget=ledger,
                     improvement_store=env[1],repair_proposer=p)
    return result,records,calls

def test_metered_strict_repair_and_cache(env):
    ledger=m.ReviewBudget(10000)
    out,records,calls=run_metered(env,ledger,lambda _:GOOD)
    assert out.action=="corrected" and out.text==GOOD, out
    assert records.count("repair_proposer")==1 and len(calls)==1
    assert costs(ledger)==len(records)*110 and ledger.status=="ok"
    assert env[1].summary()
    second=m.ReviewBudget(10000)
    out2,records2,calls2=run_metered(env,second,None)
    assert out2.action=="corrected" and out2.text==GOOD, out2
    assert "repair_proposer" not in records2
    assert costs(second)==costs(ledger)-110
    assert len(calls2)==1 and second.status=="ok"

@pytest.mark.parametrize("fault",["missing","wrong_id"])
def test_bad_proposer_readback_never_learns(env,fault):
    ledger=m.ReviewBudget(10000)
    out,records,calls=run_metered(env,ledger,lambda _:GOOD,fault=("repair_proposer",fault))
    assert (out.action,out.text,out.status)==("withheld",None,"review_usage_unverified")
    assert records[-1]=="repair_proposer" and len(calls)==1
    row=next(r for r in ledger.costs() if r.role=="repair_proposer")
    assert row.uncertain_calls==1 and row.uncertain_reserved==140
    assert all(v["learned"]==0 and v["failures"]==0 and not v["quarantined"]
               for v in env[1].summary().values())

def test_unmetered_proposer_rejected_before_generation(env):
    ledger=m.ReviewBudget(10000)
    rv,records,p=review_fixture(env,ledger,lambda _:GOOD)
    out=m.respond(E,A,Q,count_tokens=lambda *_:pytest.fail("count"),
        generate=lambda _:pytest.fail("generate"),review=rv,enabled=True,review_budget=ledger,
        improvement_store=env[1],repair_proposer=lambda _:GOOD)
    assert out.status=="review_meter_config" and not records

def test_reused_proposer_invoke_is_rejected(env):
    ledger=m.ReviewBudget(10000)
    rv,records,p=review_fixture(env,ledger,lambda _:GOOD)
    p=replace(p,invoke=rv["atomic_judge"].invoke)
    out=m.respond(E,A,Q,count_tokens=lambda *_:pytest.fail("count"),
        generate=lambda _:pytest.fail("generate"),review=rv,enabled=True,review_budget=ledger,
        improvement_store=env[1],repair_proposer=p)
    assert out.status=="review_meter_hooks_not_separate" and not records

def test_local_veto_saves_candidate_review(env):
    # A proposal failing Guard is never sent to the external reviewers.
    ledger=m.ReviewBudget(10000)
    out,records,calls=run_metered(env,ledger,lambda _:"One may invoke the dead.")
    assert out.action=="withheld" and out.text is None
    assert out.status=="candidate_precheck_refused", out
    assert records[-1]=="repair_proposer" and len(calls)==1
    assert costs(ledger)==110*len(records)

def test_meter_exhaustion_never_releases_candidate(env):
    ledger=m.ReviewBudget(500)
    out,records,calls=run_metered(env,ledger,lambda _:GOOD)
    assert out.action=="withheld" and out.text is None
    assert out.status=="review_budget_exhausted",out
    assert costs(ledger)<=500

def test_fault_during_cache_revalidation_does_not_quarantine(env):
    result,_,_=run_metered(env,m.ReviewBudget(10000),lambda _:GOOD)
    assert result.text==GOOD
    before=env[1].summary()
    ledger=m.ReviewBudget(10000)
    rv,records,_=review_fixture(env,ledger,None)
    old=rv["atomic_judge"]
    n=0
    def observe(rid):
        nonlocal n
        n+=1
        result=old.observe(rid)
        return None if n==2 else result
    rv["atomic_judge"]=replace(old,observe=observe)
    result=m.respond(E,A,Q,count_tokens=lambda *_:1000,
        generate=lambda req:m.Completion(BAD,100,"stop",req.request_id),
        review=rv,enabled=True,review_budget=ledger,improvement_store=env[1])
    assert result.text is None and result.status=="review_usage_unverified" and n==2
    after=env[1].summary()
    assert before.keys()==after.keys()
    assert all(after[k]["learned"]==v["learned"] and after[k]["failures"]==v["failures"]
               and not after[k]["quarantined"] for k,v in before.items())
    recovered,_,_=run_metered(env,m.ReviewBudget(10000),None)
    assert recovered.text==GOOD

def test_meter_role_mismatch_refuses_before_generation(env):
    ledger=m.ReviewBudget(10000)
    rv,records,p=review_fixture(env,ledger,lambda _:GOOD)
    p=replace(p,role="propose")
    out=m.respond(E,A,Q,count_tokens=lambda *_:pytest.fail("count"),
        generate=lambda _:pytest.fail("generate"),review=rv,enabled=True,review_budget=ledger,
        improvement_store=env[1],repair_proposer=p)
    assert out.status=="review_meter_config" and not records

def test_repair_candidate_veto_costs_with_native_observation(env,tmp_path,monkeypatch):
    """Exercise actual native observation and strict graph gate, synthetic costs."""
    from zor_tee.claim_review import ClaimFinding, ClaimSpan
    from zor_tee.targeted_revision import ReviewedOutline
    from zor_tee.source_fidelity import FidelityState as F
    monkeypatch.setattr(pub.host_observation,"observe_turn",REAL_OBSERVE)
    rv,store=env
    ref="doc:part0"
    rv["outline_reviewer"]=lambda d:ReviewedOutline(d,(ClaimSpan(0,len(d.answer),ref),),True)
    rv["judge"]=lambda req,passage:ClaimFinding(req,F.CONFORME,passage.evidence)
    for precheck in (False,True):
        local=repair.RepairStore(tmp_path/("precheck" if precheck else "legacy"),secret=b"x"*32,persist_text=True)
        budget=m.ReviewBudget(20000)
        wrapped,records,proposer=review_fixture((rv,local),budget,lambda _:"One may invoke the dead.")
        kwargs={"candidate_precheck":lambda t:guard.check(t,Q).allowed} if precheck else {}
        out=repair.improve_display(Q,BAD,review=wrapped,context_sha256="a"*64,
            store=local,proposer=proposer,review_budget=budget,**kwargs)
        assert out.decision.action=="withheld" and not out.learned
        assert budget.status=="ok" and costs(budget)==110*len(records)
        if not precheck: legacy=tuple(records)
        else:
            assert records[-1]=="repair_proposer"
            # Native observation spends 3 callbacks before it can veto.
            assert tuple(records)==legacy[:-3]
            assert legacy[-3:]==("outline_reviewer","resolve_passage","judge")

def test_no_repair_meter_role_on_native_path(env):
    ledger=m.ReviewBudget(10000)
    rv,records,p=review_fixture(env,ledger,lambda _:GOOD)
    out=m.respond(E,A,Q,count_tokens=lambda *_:pytest.fail("count"),
        generate=lambda _:pytest.fail("generate"),review=rv,enabled=True,review_budget=ledger,
        repair_proposer=p)
    assert out.status=="repair_store_required" and not records

def test_exhaustion_before_proposer_does_not_debit_persistent_attempt(env):
    ledger=m.ReviewBudget(1200)
    out,records,calls=run_metered(env,ledger,lambda _:pytest.fail("unfunded proposer"))
    assert out.text is None and out.status=="review_budget_exhausted"
    assert records and "repair_proposer" not in records
    assert not (env[1]._directory/"repair-budget.json").exists()
    assert costs(ledger)==1100
