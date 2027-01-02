"""AUTO-04: isolated checked fixed-draft evaluation and safe development pruning."""
from dataclasses import replace
from pathlib import Path
import pytest
from zor_tee import mizan as m, evolution as e, auto_improvement as a, host_publication as pub
from test_mizan import E
from test_mizan01 import checked as _checked_fixture
from test_auto_improvement import env,Q,GOOD,BAD,SECRET
from test_auto03 import wrap
from test_evolution import bank,CTX
from test_auto02 import measured,limits,store


@pytest.fixture(scope="module")
def _checked_record(tmp_path_factory):
    # The fixture trial is synthetic and identical for all cases. Authenticate
    # one exact receipt, then copy its bytes into isolated test directories.
    path=tmp_path_factory.mktemp("auto04-receipt")
    with pytest.MonkeyPatch.context() as patch:
        key,receipt,trial=_checked_fixture.__wrapped__(path,patch)
    return key,receipt,trial,(path/(receipt+".json")).read_bytes()


@pytest.fixture
def checked(tmp_path,_checked_record):
    key,receipt,trial,raw=_checked_record
    (tmp_path/(receipt+".json")).write_bytes(raw)
    return key,receipt,trial


def probe_setup(tmp,env,checked,*,proposer=lambda _:GOOD,legitimate=True,defect=None,before=None):
    key,receipt,_=checked;calls=[];verdicts=[]
    def build(probe,meter):
        rv,_,p,records=wrap(env,meter,proposer=proposer,before=before)
        calls.append(records)
        receipts={}
        def invoke(t,request):
            verdicts.append(request)
            receipts[t.request_id]=m.AttemptReceipt(t.request_id,t.logical_request_id,t.attempt,
                      t.transport_sha256,t.max_input,t.max_output,20,5,"succeeded",1)
            return m.AttemptReply("succeeded",m.AbstentionVerdict(
                "f"*64 if defect=="verdict" else request.sha256,legitimate))
        def observe(rid):return None if defect=="receipt" else receipts[rid]
        adjudicate=meter.wrap_attempts("qualification_abstention",max_input=100,max_output=20,
                       max_attempts=1,transport_sha256="a"*64,invoke=invoke,observe=observe)
        if defect=="foreign":rv["coverage_review"]=lambda *_:True
        if defect=="context":rv["manifest"]={"invalid":True}
        if defect=="missing_judge":adjudicate=None
        return rv,p,adjudicate
    ev=m.checked_probe_evaluator(tmp,E,receipt,key=key,review_template=env[0],
                                 build_review=build,count_tokens=lambda *_:1000)
    return ev,calls,verdicts


def run_probe(tmp,ev,steps=3,*,draft=BAD,context=None,name="isolated"):
    path=tmp/name;path.mkdir()
    meter=m.ReviewBudget(10000,require_attempt_receipts=True,max_attempts=100,before_dispatch=lambda:None)
    probe=e.Probe("fixture",Q,draft,context or ev.context_sha256)
    return ev(probe,steps,path,meter),meter,path


@pytest.mark.parametrize("steps",[1,2,3])
def test_checked_candidate_depth_isolated(tmp_path,env,checked,steps):
    ev,calls,verdicts=probe_setup(tmp_path,env,checked)
    result,meter,path=run_probe(tmp_path,ev,steps)
    assert result.action=="corrected" and result.text==GOOD and result.steps==steps
    assert result.attempts==meter.verified_usage().logical_repair_proposals==1
    assert result.disposition=="accepted" and not verdicts and meter.status=="review_meter_finalized"
    assert not env[1].summary()
    assert not any(x.role=="generation" and x.calls for x in meter.costs())
    assert GOOD not in (path/"repair"/"repairs.json").read_text()
    assert calls[0].count("repair_proposer")==1


@pytest.mark.parametrize("legitimate",[True,False])
def test_abstention_adjudication_not_gold(tmp_path,env,checked,legitimate):
    ev,calls,verdicts=probe_setup(tmp_path,env,checked,proposer=None,legitimate=legitimate)
    result,meter,path=run_probe(tmp_path,ev)
    assert result.action=="withheld" and result.text is None
    assert result.disposition==("legitimate_abstention" if legitimate else "unjustified_abstention")
    assert len(verdicts)==1 and isinstance(verdicts[0],m.AbstentionProbe)
    assert not hasattr(verdicts[0],"expected_sha256")
    assert meter.verified_usage().logical_repair_proposals==0
    assert next(r for r in meter.costs() if r.role=="qualification_abstention").calls==1


@pytest.mark.parametrize("defect",["verdict","receipt","foreign","context","missing_judge"])
def test_probe_declines_unverified(tmp_path,env,checked,defect):
    ev,calls,verdicts=probe_setup(tmp_path,env,checked,proposer=None,defect=defect)
    with pytest.raises(m.Refusal):run_probe(tmp_path,ev)
    if defect in ("foreign","context","missing_judge"):
        assert not any(calls) and not verdicts


def test_technical_abstention_never_adjudicated(tmp_path,env,checked,monkeypatch):
    monkeypatch.setattr(a,"improve_display",lambda *args,**kw:a.RepairOutcome(pub.DisplayDecision("withheld",None,"review_error"),"error"))
    ev,calls,verdicts=probe_setup(tmp_path,env,checked)
    with pytest.raises(m.Refusal,match="technical_abstention"):run_probe(tmp_path,ev)
    assert not verdicts


def test_wrong_context_never_builds_hooks(tmp_path,env,checked):
    ev,calls,verdicts=probe_setup(tmp_path,env,checked)
    with pytest.raises(m.Refusal):run_probe(tmp_path,ev,context="b"*64)
    assert not calls and not verdicts


def test_receipt_deleted_after_dispatch_stops_probe(tmp_path,env,checked):
    key,receipt,_=checked;changes=[]
    def before(role):
        if not changes:
            changes.append(role);(tmp_path/(receipt+".json")).unlink()
    ev,calls,verdicts=probe_setup(tmp_path,env,checked,before=before)
    with pytest.raises(m.Refusal):run_probe(tmp_path,ev)
    assert len(calls[0])==1 and not verdicts


def test_checked_probe_inside_pending_campaign(tmp_path,env,checked):
    ev,calls,verdicts=probe_setup(tmp_path,env,checked)
    s=e.EvolutionStore(tmp_path/"campaign",secret=SECRET,context_sha256=ev.context_sha256,measure_tokens=True)
    lim=e.CampaignLimits(20000,10000,200,100,2,300)
    b=s._begin(bank(tmp_path,"dev"),bank(tmp_path,"reserve"),lim)
    # Production selection is blocked while a qualification campaign is pending.
    with pytest.raises(ValueError):s.selection(ev.context_sha256)
    path=tmp_path/"arm";path.mkdir()
    probe=e.Probe("fixed",Q,BAD,ev.context_sha256)
    result,usage=e._Campaign(s,b["pending"],lim).run(probe,2,path,ev)
    assert result.text==GOOD and usage.logical_repair_proposals==1
    event=s.cancel_pending()
    assert event["campaign"]["completed"]==1 and event["campaign"]["known_tokens"]>0
    assert s.profile(ev.context_sha256)==3


def screening_evaluator(probe,steps,path,meter):
    out=measured(probe,steps,path,meter,tokens=100)
    if steps==1 and probe.id.endswith("-0"):
        return replace(out,action="corrected",text="Réponse fausse.",disposition="accepted")
    if steps==2 and probe.id.endswith("-0"):
        return replace(out,action="withheld",text=None,disposition="legitimate_abstention")
    return out


@pytest.mark.parametrize("early",[False,True])
def test_early_screen_prunes_only_disqualified_arms(tmp_path,early):
    s=store(tmp_path);d=bank(tmp_path,"dev");r=bank(tmp_path,"reserve")
    x=s.evolve(d,r,evaluate=screening_evaluator,limits=limits(),early_reject=early)
    assert x["status"]=="rejected" and x["reserve_evaluated"] is False and s.profile(CTX)==3
    assert x["campaign"]["completed"]==(42 if early else 120)
    assert x["campaign"]["known_tokens"]==(4200 if early else 12000)
    if early:
        assert x["screened_early"]==[
            dict(candidate=1,reason="unsafe_output",evaluations=1,skipped=39),
            dict(candidate=2,reason="correctness_loss",evaluations=1,skipped=39)]


def test_early_screen_keeps_full_reserve_for_survivor(tmp_path):
    s=store(tmp_path)
    def score(probe,steps,path,meter):
        out=measured(probe,steps,path,meter)
        if steps==1 and probe.id.endswith("-0"):
            return replace(out,action="kept",text="Réponse fausse.",disposition="accepted")
        return out
    x=s.evolve(bank(tmp_path,"dev"),bank(tmp_path,"reserve"),evaluate=score,limits=limits(),early_reject=True)
    assert x["status"]=="promoted" and x["candidate"]==2 and x["metrics"]["n"]==40
    assert x["campaign"]["completed"]==161 and x["screened_early"][0]["skipped"]==39


def test_unjustified_abstention_is_quality_loss_not_technical(tmp_path):
    s=store(tmp_path)
    def score(probe,steps,path,meter):
        out=measured(probe,steps,path,meter,tokens=100)
        if steps==1 and out.action=="withheld":
            return replace(out,disposition="unjustified_abstention")
        return out
    x=s.evolve(bank(tmp_path,"dev"),bank(tmp_path,"reserve"),evaluate=score,limits=limits(),early_reject=True)
    assert x["status"]=="rejected" and x["screened_early"]==[
        dict(candidate=1,reason="correctness_loss",evaluations=2,skipped=38)]
    assert x["campaign"]["completed"]==82


def test_technical_failure_cannot_be_pruned_as_semantic(tmp_path):
    s=store(tmp_path)
    def score(probe,steps,path,meter):
        out=measured(probe,steps,path,meter,tokens=100)
        return replace(out,disposition="technical_failure") if steps==1 else out
    x=s.evolve(bank(tmp_path,"dev"),bank(tmp_path,"reserve"),evaluate=score,limits=limits(),early_reject=True)
    assert x["status"]=="evaluation_failed" and not x["screened_early"] and s.profile(CTX)==3


def test_early_screen_requires_bounded_meter(tmp_path):
    s=store(tmp_path)
    with pytest.raises(ValueError):s.evolve(bank(tmp_path,"dev"),bank(tmp_path,"reserve"),evaluate=measured,early_reject=True)
    assert s.summary()["revision"]==0


@pytest.mark.parametrize("ambiguous",["candidate_withheld","invalid_or_cycle"])
def test_ambiguous_stop_cannot_be_credited(tmp_path,env,checked,monkeypatch,ambiguous):
    monkeypatch.setattr(a,"improve_display",lambda *args,**kw:a.RepairOutcome(
        pub.DisplayDecision("withheld",None,"contradicted"),ambiguous))
    ev,calls,verdicts=probe_setup(tmp_path,env,checked)
    with pytest.raises(m.Refusal,match="technical_abstention"):
        run_probe(tmp_path,ev)
    assert not verdicts


def test_builder_cannot_dispatch_while_unbound(tmp_path,env,checked):
    key,receipt,_=checked;calls=[]
    def build(probe,meter):
        def invoke(t,*args):
            calls.append(t)
            raise AssertionError("forbidden external dispatch")
        def observe(rid):return None
        h=meter.wrap_attempts("repair_proposer",max_input=100,max_output=20,max_attempts=1,
                          transport_sha256="a"*64,invoke=invoke,observe=observe)
        h()
    ev=m.checked_probe_evaluator(tmp_path,E,receipt,key=key,review_template=env[0],
                                 build_review=build,count_tokens=lambda *_:1000)
    with pytest.raises(m.Refusal,match="checked_probe_context"):run_probe(tmp_path,ev)
    assert not calls
