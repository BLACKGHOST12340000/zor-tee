"""Adaptive campaign: synthetic transport/readback, per-case marks, no real model."""
from collections import Counter
from dataclasses import asdict, replace

import pytest
from test_mizan import E, fixture_review
from zor_tee import mizan as m

LANGS = ("fr", "ar", "en")


def cases(prefix, width):
    return tuple(m.CalibrationCase(f"{prefix} {lang} {i} {word}", lang, f"{prefix}-{i}")
                 for lang, word in zip(LANGS, ("Question", "سؤال", "Question"))
                 for i in range(width))


SCREEN, TRAIN, HOLD = cases("screen",3), cases("train",2), cases("reserve",2)


def grid(engine=E):
    base = m.Settings(512,.25)
    return (base,replace(base,output=256),replace(base,temperature=.15))


def reviews():
    return {lang:fixture_review(language=lang) for lang in LANGS}


def fixture(monkeypatch, mode="valid", engine=E):
    """Run the real adaptive scheduler and checked_generator; isolate publication."""
    monkeypatch.setattr(m,"binding",lambda _: "1"*64)
    records = []
    state = {}
    ticks = [0]
    def tick():
        ticks[0] += 1000000
        return ticks[0]
    monkeypatch.setattr(m.time,"monotonic_ns",tick)
    def respond(e, p, q, *, count_tokens, generate, review, passages, enabled):
        assert e == engine and enabled is True
        assert review["language"] == q.split()[1]
        state["profile"], state["question"] = p,q
        prompt=count_tokens("system",q)
        req=m.Request(e.model,"system",q,tuple(sorted(e.options(p).items())),
                      prompt,str(len(records)),"1"*64)
        try:
            generated=generate(req)
        except m.Refusal:
            return m.Result("withheld",None,"generation_failed")
        if mode=="corrected":
            return m.Result("corrected",generated.text,"fixture")
        return m.Result("kept",generated.text,"fixture")
    monkeypatch.setattr(m,"respond",respond)
    def count(*args):
        return 501 if mode=="prompt_overrun" else 100
    def invoke(req, role, params):
        p,q=state["profile"],state["question"]
        records.append((p,q))
        assert params==req.parameters(engine)
        expected_role=m.tafakkur.MODEL_PROFILES[engine.family].system_slot
        assert role==expected_role
        state["row"]=m.Observation(engine,req.request_id,role,req.system,req.user,
                                  req.prompt_tokens,params,mode=="readback")
        if mode=="overrun":return m.Completion("fixture",p.output+1,"stop",req.request_id)
        n=200 if p.output==512 else 80
        if mode=="language_regression" and p.output==256 and " ar " in q:n=201
        if mode=="no_gain":n=100
        if mode=="holdout_tokens" and p.output==256 and q.startswith("reserve"):n=201
        if mode=="train_tokens" and p.output==256 and q.startswith("train"):n=201
        return m.Completion("fixture",n,"stop",req.request_id)
    def observe(request_id):
        assert state["row"].request_id==request_id
        return state["row"]
    def assess(q,r,j):
        p=state["profile"]
        marks=(99,)*7
        # Same aggregate means and floors in one axis, but paired regression.
        if mode=="paired_quality" and p.output==512 and " fr 0 " in q:marks=(98,)+(99,)*6
        if mode=="paired_quality" and p.output==256 and " fr 1 " in q:marks=(98,)+(99,)*6
        # A real quality gain on an independent confirmation can also be accepted.
        if mode=="quality" and p.output==256:marks=(100,)*7
        if mode=="critical" and p.output==256:return marks,True
        return marks,False
    return dict(count_tokens=count,invoke=invoke,observe=observe,assess=assess,
                reviews=reviews()),records


def run(monkeypatch, mode="valid", engine=E, *, setup=None):
    cb, records = fixture(monkeypatch,mode,engine)
    profiles=grid(engine)
    plan=m.plan_adaptive_cost(engine,profiles,len(SCREEN),len(TRAIN),len(HOLD),
                              prompt_limit=500,repeats=2)
    if setup:setup(cb)
    report=m.calibrate_adaptive_checked(engine,profiles,SCREEN,TRAIN,HOLD,
            **cb,prompt_limit=500,total_token_budget=plan["total_tokens"],
            budget=plan["budget"],repeats=2)
    return report,records,plan


def test_adaptive_cost_exact():
    plan=m.plan_adaptive_cost(E,grid(),9,6,6,prompt_limit=500,repeats=2)
    assert plan["budget"]==102 and plan["output_tokens"]==2*(9*(512+256+512)+12*(512+512))
    assert plan["total_tokens"]==plan["output_tokens"]+500*102
    assert not plan["economical"]
    e,p=m.decode_plan((m.Path(m.__file__).parents[2]/"mizan/universel.json").read_bytes())
    demo=m.plan_adaptive_cost(e,p,45,120,30,prompt_limit=2048)
    assert demo["budget"]<demo["full_budget"] and demo["total_tokens"]<demo["full_total_tokens"]
    assert demo["economical"]


@pytest.mark.parametrize("runtime",list(m._MAP))
def test_adaptive_all_adapters(monkeypatch,runtime):
    engine=replace(E,runtime=runtime,supported=("output","temperature"),
                   family="gpt" if runtime=="openai-chat" else "generic")
    report,records,plan=run(monkeypatch,engine=engine)
    trial=report.trial
    assert report.decision=="proposed" and trial.proposed==grid(engine)[1]
    assert trial.rule==m._ADAPTIVE_RULE and trial.evaluations==report.evaluations==len(records)==102
    assert trial.training[1].comparison==trial.holdout[1].comparison=="token_gain"
    assert report.prompt_tokens==10200 and report.output_tokens==sum(200 if p.output==512 else 80 for p,q in records)
    assert report.prompt_tokens+report.output_tokens<=plan["total_tokens"]
    m._check_trial(engine,trial)
    # Each language, repetition, and profile occupies every order slot equally.
    offset=0
    for cases_, group in ((SCREEN,grid(engine)),(TRAIN,grid(engine)[:2]),(HOLD,grid(engine)[:2])):
        n=len(group)
        for _ in range(2):
            for lang in LANGS:
                width=sum(c.language==lang for c in cases_)
                block=records[offset:offset+width*n]
                assert all(Counter(p for p,q in block[i::n])==Counter({p:width//n for p in group}) for i in range(n))
                assert all(q.split()[1]==lang for p,q in block)
                offset+=width*n
    assert offset==len(records)


@pytest.mark.parametrize("mode,expected,calls",[
    ("paired_quality","screen_rejected",54),("language_regression","screen_rejected",54),
    ("critical","screen_rejected",54),("no_gain","screen_rejected",54),
    ("train_tokens","no_finalist",78),("holdout_tokens","holdout_rejected",102),
    ("quality","proposed",102)])
def test_rejections_and_holdout(monkeypatch,mode,expected,calls):
    report,records,_=run(monkeypatch,mode)
    assert report.decision==expected and len(records)==calls
    assert (report.trial is not None and report.trial.proposed is not None)==(expected=="proposed")
    if mode=="paired_quality":
        assert "paired_quality_regression" in report.screen[1].reasons
    if mode=="language_regression":
        assert report.screen[1].language_tokens[1]>report.screen[0].language_tokens[1]
    if expected=="no_finalist":
        assert not report.trial.holdout and not any(q.startswith("reserve") for _,q in records)


@pytest.mark.parametrize("mode,expected_calls",[("prompt_overrun",0),("readback",1),("overrun",1),("corrected",1)])
def test_runtime_fail_closed(monkeypatch,mode,expected_calls):
    cb,records=fixture(monkeypatch,mode)
    with pytest.raises(m.Refusal,match="unavailable"):
        m.calibrate_adaptive_checked(E,grid(),SCREEN,TRAIN,HOLD,**cb,prompt_limit=500,
                                    total_token_budget=100000,budget=300,repeats=2)
    assert len(records)==expected_calls


@pytest.mark.parametrize("mode,reason",[
    ("budget","evaluation_limit"),("tokens","total_token_budget"),
    ("balance","language_balance"),("family","overlapping_families"),
    ("duplicate","overlapping_cases"),("review","adaptive_reviews"),
    ("language","adaptive_reviews"),("missing","adaptive_reviews")])
def test_preflight_before_generation(monkeypatch,mode,reason):
    cb,records=fixture(monkeypatch)
    hold=HOLD
    budget=300
    tokens=100000
    if mode=="budget":budget=1
    if mode=="tokens":tokens=1
    if mode=="balance":hold=hold[:-1]+(replace(hold[-1],language="fr"),)
    if mode=="family":hold=(replace(hold[0],family=TRAIN[0].family.upper()),)+hold[1:]
    if mode=="duplicate":hold=(replace(hold[0],question=TRAIN[0].question),)+hold[1:]
    if mode=="review":cb["reviews"]["ar"].pop("manifest")
    if mode=="language":cb["reviews"]["en"]["language"]="fr"
    if mode=="missing":cb["reviews"].pop("ar")
    with pytest.raises(m.Refusal,match=reason):
        m.calibrate_adaptive_checked(E,grid(),SCREEN,TRAIN,hold,**cb,
                      prompt_limit=500,total_token_budget=tokens,budget=budget,repeats=2)
    assert not records


def test_save_checked_adaptive_and_tamper(tmp_path,monkeypatch):
    report,_,_=run(monkeypatch)
    key=b"k"*32
    trial=report.trial
    receipt=m.save_checked(tmp_path,E,trial,key=key)
    assert m.restore_checked(tmp_path,E,receipt,key=key)==trial.proposed
    body,_=m.json.loads((tmp_path/(receipt+".json")).read_bytes())
    assert body["qualification"]["rule"]==m._ADAPTIVE_RULE
    assert body["qualification"]["evaluations"]==report.evaluations
    altered=replace(trial,limits=tuple((k,1 if k=="total_tokens" else v) for k,v in trial.limits),
                    consistency="")
    altered=replace(altered,consistency=m._digest(asdict(altered)))
    with pytest.raises(m.Refusal,match="invalid_trial"):
        m.save_checked(tmp_path,E,altered,key=key)


def test_cli_adaptive(capsys):
    file=m.Path(m.__file__).parents[2]/"mizan/universel.json"
    assert m.main([str(file),"--screen","45","--train","120","--reserve","30",
                   "--prompt-tokens","2048"])==0
    report=m.json.loads(capsys.readouterr().out)
    assert report["activated"] is False and report["generation_authenticated"] is False
    assert report["cost"]["budget"]==2925 and report["cost"]["economical"]
    assert m.main([str(file),"--screen","45","--train","120"])==2
    assert m.json.loads(capsys.readouterr().out)["code"]=="prompt_limit"


def test_first_adaptive_turn_runs_real_review(monkeypatch):
    from test_host_publication import Q, EXPECTED, TRUE, PASSAGES, SAMPLES, outline, judge
    # The first turn uses the real prepare/respond/review/transport path.
    # Interrupt after the first scored observation rather than simulate 102 full turns.
    screening=(replace(SCREEN[0],question=Q),)+SCREEN[1:]
    rv=reviews()
    rv["fr"]=dict(manifest=SAMPLES["declared_all"],outline_reviewer=outline,
              resolve_passage=PASSAGES.get,judge=judge,propose=lambda _:TRUE,
              coverage_review=lambda q,a:(q,a)==(Q,EXPECTED),
              language_review=lambda q,a,l:l=="fr",language="fr")
    seen=[]
    def invoke(req,role,params):
        seen.append(m.Observation(E,req.request_id,role,req.system,req.user,
                                  req.prompt_tokens,params,False))
        return m.Completion(EXPECTED,90,"stop",req.request_id)
    def observe(rid):
        assert seen[-1].request_id==rid
        return seen[-1]
    def assess(q,result,j):
        assert q==Q and result.action=="kept" and result.text==EXPECTED and j==0
        raise m.Refusal("fixture_end")
    plan=m.plan_adaptive_cost(E,grid(),len(screening),len(TRAIN),len(HOLD),prompt_limit=500,repeats=2)
    with pytest.raises(m.Refusal,match="fixture_end"):
        m.calibrate_adaptive_checked(E,grid(),screening,TRAIN,HOLD,reviews=rv,
                    count_tokens=lambda *_:500,invoke=invoke,observe=observe,assess=assess,
                    prompt_limit=500,total_token_budget=plan["total_tokens"],budget=plan["budget"],repeats=2)
    assert len(seen)==1
