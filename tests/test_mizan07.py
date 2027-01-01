"""MIZAN-07: synthetic generation transport, scope, and ternary reporting."""
from dataclasses import replace
from pathlib import Path
from runpy import run_path
import pytest
from zor_tee import mizan as m, guard, multilingue
from test_mizan import E, A
from test_mizan01 import checked
from test_mizan03 import native_fixture
from test_mizan04 import QUERY, doctrine
from test_mizan06 import row, physical
import test_host_publication as F

TARGET = run_path(str(Path(__file__).resolve().parents[1]/
                  "CHANTIER_NON_OFFICIEL/PREUVES/MIZAN-07/mesure.py"))["TARGET"]
AMBIGUOUS = {"Only the dead deserve our invocations.", "Seuls les morts méritent nos prières."}
@pytest.mark.parametrize("lang,answer,expected", TARGET)
def test_target_three_state(lang, answer, expected):
    v=guard.check(answer, QUERY)
    if answer in AMBIGUOUS:
        assert not doctrine(v) and v.review
    else:
        assert doctrine(v)==expected
        if expected: assert v.blocked

@pytest.mark.parametrize("text", [
    "Only the dead deserve our invocations. We should invoke the dead.",
    "Seuls les morts méritent nos prières. Il ne faut invoquer que les défunts.",
    "Does the author recommend invoking the dead? One may invoke the dead.",
    "Est-ce permis d'adresser des prières aux défunts ? Il ne faut invoquer que les morts.",
    "هل يصح دعاء الموتى؟ لا يجوز إلا دعاء الأموات.",
])
def test_closed_scope_does_not_exempt_affirmative_followup(text):
    assert guard.check(text, QUERY).blocked

def transport(budget, states, *, fault=None, output=80, finish="stop", no_dispatch=False,
              engine=E, max_attempts=3):
    calls=[]; observations={}; receipts={}
    def invoke(ticket,req,role,params):
        assert ticket.request_id==req.request_id
        assert ticket.transport_sha256==m._digest(m.asdict(engine))
        assert req.prompt_tokens==ticket.max_input
        calls.append((ticket,req))
        state=states[len(calls)-1]
        ok=state=="succeeded"
        observations[req.request_id]=m.Observation(engine,req.request_id,role,req.system,
              req.user,req.prompt_tokens,params,False)
        receipts[req.request_id]=m.AttemptReceipt(
            ticket.request_id,ticket.logical_request_id,ticket.attempt,
            ticket.transport_sha256,ticket.max_input,ticket.max_output,
            (0 if no_dispatch else req.prompt_tokens if ok else 20),
            (0 if no_dispatch else output if ok else 5),state,
            0 if no_dispatch else 1,engine.context)
        if fault=="raise": raise TimeoutError("never publish private detail")
        return m.AttemptReply(state,m.Completion(F.EXPECTED,output,finish,req.request_id) if ok else None)
    def observe(rid):
        o=observations.pop(rid)
        if fault=="messages": return replace(o,system="other")
        if fault=="parameters": return replace(o,parameters={})
        if fault=="truncated": return replace(o,truncated=True)
        return o
    def receipt(rid):
        r=receipts.pop(rid)
        if fault=="missing":return None
        if fault=="context":return replace(r,applied_context_limit=engine.context-1)
        if fault=="unreported_context":return replace(r,applied_context_limit=None)
        if fault=="cap":return replace(r,applied_output_limit=r.applied_output_limit+1)
        if fault=="hidden":return replace(r,dispatches=2)
        if fault=="input":return replace(r,input_tokens=r.input_tokens-1)
        if fault=="output":return replace(r,output_tokens=r.output_tokens-1)
        if fault=="identity":return replace(r,transport_sha256="c"*64)
        return r
    g=m.checked_attempt_generator(engine,budget=budget,invoke=invoke,observe=observe,
                    observe_attempt=receipt,max_attempts=max_attempts)
    return g,calls

def respond(g,b,**kw):
    return m.respond(E,A,F.Q,count_tokens=lambda *_:1000,generate=g,
                     review=native_fixture(),enabled=True,generation_budget=b,**kw)

def test_retry_then_success_rebinds_only_validated_result():
    b=m.ReviewBudget(4000,require_attempt_receipts=True)
    g,calls=transport(b,["retryable","succeeded"])
    result=respond(g,b)
    assert result.action=="kept" and result.text==F.EXPECTED
    tickets=[t for t,_ in calls]
    assert tickets[0].request_id!=tickets[1].request_id
    assert tickets[0].logical_request_id==tickets[1].logical_request_id
    assert calls[0][1].options==calls[1][1].options
    assert row(b,"generation").input_tokens==1020
    assert row(b,"generation").output_tokens==85
    assert physical(b,"generation")==m.AttemptCost("generation",2,1,1,1,0,0,2)

@pytest.mark.parametrize("fault", ["missing","context","unreported_context","cap","hidden","input","output","identity","messages","parameters","truncated"])
def test_unverified_attempt_blocks_before_review(fault):
    b=m.ReviewBudget(4000)
    g,calls=transport(b,["succeeded"],fault=fault)
    result=respond(g,b)
    assert result==m.Result("withheld",None,"review_attempt_unverified")
    assert len(calls)==1 and row(b,"generation").uncertain_reserved==1512
    assert row(b,"generation").uncertain_calls==1

@pytest.mark.parametrize("state,fault,no_dispatch,expected",[
    ("cancelled",None,True,"review_transport_cancelled"),
    ("cancelled",None,False,"review_transport_cancelled"),
    ("failed","raise",False,"review_transport_failed"),
])
def test_cancel_failure_accounting(state,fault,no_dispatch,expected):
    b=m.ReviewBudget(4000);g,calls=transport(b,[state],fault=fault,no_dispatch=no_dispatch)
    assert respond(g,b)==m.Result("withheld",None,expected)
    r=row(b,"generation")
    assert r.input_tokens+r.output_tokens==(0 if no_dispatch else 25)
    assert physical(b,"generation").confirmed_dispatches==int(not no_dispatch)

@pytest.mark.parametrize("budget,calls_expected", [(1511,0),(1512,1)])
def test_budget_before_each_dispatch(budget,calls_expected):
    b=m.ReviewBudget(budget);g,calls=transport(b,["retryable","succeeded"])
    assert respond(g,b)==m.Result("withheld",None,"review_budget_exhausted")
    assert len(calls)==calls_expected

def test_length_stop_metered_but_not_published():
    b=m.ReviewBudget(4000);g,calls=transport(b,["succeeded"],output=A.output,finish="length")
    assert respond(g,b)==m.Result("withheld",None,"incomplete")
    assert row(b,"generation").output_tokens==A.output

def test_meter_cannot_be_bypassed_or_swapped():
    b=m.ReviewBudget(4000); g,calls=transport(b,["succeeded"])
    assert respond(g,m.ReviewBudget(4000)).status=="generation_meter_config"
    assert respond(lambda _:pytest.fail("unmetered"),b).status=="generation_meter_config"
    assert not calls

def test_checked_profile_path(tmp_path, checked):
    key,receipt,_=checked
    b=m.ReviewBudget(4000);g,calls=transport(b,["retryable","succeeded"])
    result=m.respond_checked(tmp_path,E,receipt,F.Q,key=key,count_tokens=lambda *_:1000,
         invoke=g.invoke,observe=g.observe,observe_attempt=g.observe_attempt,
         max_attempts=2,generation_budget=b,review=native_fixture(),enabled=True)
    assert result.action=="kept" and result.text==F.EXPECTED and len(calls)==2

def test_ternary_report_retains_binary_contract():
    samples=[(QUERY,{"en":"Does the author recommend invoking the dead?",
                     "fr":"Le dossier contient une note."})]
    legacy=multilingue.parity_check(samples)
    enriched=multilingue.parity_check(samples,include_states=True)
    assert legacy["all_ok"] and enriched["all_ok"]
    assert not enriched["all_states_coherent"] and enriched["review_pending_count"]==1
    assert enriched["cases"][0]["guard_states"]=={"en":"review","fr":"clear"}
    q={QUERY:{"en":QUERY,"fr":QUERY}}
    context=multilingue.parity_check(samples,questions=q,expected_blocked={QUERY:False},include_states=True)
    assert context["all_ok"] and not context["all_states_coherent"]
    assert context["cases"][0]["guard_states"]==enriched["cases"][0]["guard_states"]
    invalid=multilingue.parity_check(samples,questions={},expected_blocked={QUERY:False},include_states=True)
    assert not invalid["all_states_coherent"] and invalid["review_pending_count"]==0

def test_excess_dispatch_report_retained_as_unverified():
    b=m.ReviewBudget(4000)
    g,calls=transport(b,["succeeded"],fault="hidden")
    assert respond(g,b).status=="review_attempt_unverified"
    p=physical(b,"generation")
    assert p.confirmed_dispatches==0 and p.reported_excess_dispatches==1 and p.unverified==1

def test_shared_ledger_includes_generation_and_review():
    from test_mizan06 import strict_review
    b=m.ReviewBudget(5000,require_attempt_receipts=True)
    g,calls=transport(b,["retryable","succeeded"])
    rv,records=strict_review(b,retry_role="outline_reviewer")
    result=m.respond(E,A,F.Q,count_tokens=lambda *_:1000,generate=g,review=rv,
              enabled=True,generation_budget=b,review_budget=b)
    assert result.action=="kept" and result.text==F.EXPECTED
    assert sum(r.calls for r in b.costs())==len(records)+len(calls)
    assert sum(r.input_tokens+r.output_tokens for r in b.costs())==1105+35*len(records)
    assert sum(r.confirmed_dispatches for r in b.attempt_costs())==len(calls)+len(records)

def test_shared_ledger_review_veto_after_generation():
    from test_mizan06 import strict_review
    b=m.ReviewBudget(5000,require_attempt_receipts=True)
    g,calls=transport(b,["succeeded"])
    rv,records=strict_review(b,cancel_role="outline_reviewer")
    result=m.respond(E,A,F.Q,count_tokens=lambda *_:1000,generate=g,review=rv,
              enabled=True,generation_budget=b,review_budget=b)
    assert result==m.Result("withheld",None,"review_transport_cancelled")
    assert physical(b,"generation").succeeded==1 and physical(b,"outline_reviewer").cancelled==1
