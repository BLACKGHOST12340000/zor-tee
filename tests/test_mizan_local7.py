"""Offline contract checks. Test doubles are never production readback."""
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from collections import Counter
import pytest
import ajuster_mizan as adjust
from zor_tee import mizan as m, guard
from test_mizan import E, A, B, TRAIN, TEST

RAW = (Path(__file__).resolve().parents[1]/"mizan/universel.json").read_bytes()


def request(engine, profile):
    return m.Request(engine.model, "system", "question", tuple(engine.options(profile).items()),
                     21, "id", "fixed")


@pytest.mark.parametrize("runtime", list(m._MAP))
def test_readback_accepted(monkeypatch, runtime):
    monkeypatch.setattr(m, "binding", lambda _: "fixed")
    e = replace(E, runtime=runtime, supported=("temperature","output"),
                family="gpt" if runtime == "openai-chat" else "generic")
    req = request(e, m.Settings(128,.4))
    def invoke(r, role, options):
        assert role == ("developer" if runtime == "openai-chat" else "system")
        assert options == req.parameters(e)
        return m.Completion("example", 4, "stop", r.request_id)
    def observe(rid):
        return m.Observation(e,rid,m.tafakkur.MODEL_PROFILES[e.family].system_slot,
                             "system","question",21,req.parameters(e),False)
    assert m.checked_generator(e,invoke=invoke,observe=observe)(req).text == "example"


@pytest.mark.parametrize("change", [
    dict(engine=replace(E,version="v2")),dict(engine=replace(E,template_sha256="f"*64)),
    dict(engine=replace(E,weights_sha256="e"*64)),dict(request_id="stale"),
    dict(role="user"),dict(system=""),dict(user="changed"),dict(prompt_tokens=22),
    dict(truncated=True),dict(truncated=0),dict(parameters={}),None,"mutated"])
def test_readback_rejected(monkeypatch,change):
    monkeypatch.setattr(m,"binding",lambda _: "fixed")
    req=request(E,A)
    seen=[]
    def invoke(r,role,options):
        if change=="mutated":
            options["options"]["temperature"]=.9
        seen.append(options)
        return m.Completion("hidden",2,"stop",r.request_id)
    def observe(rid):
        if change is None:
            return None
        row=m.Observation(E,rid,"system","system","question",21,seen[0],False)
        return row if change=="mutated" else replace(row,**change)
    with pytest.raises(m.Refusal):
        m.checked_generator(E,invoke=invoke,observe=observe)(req)


@pytest.mark.parametrize("n,hold,cost",[(2,2,100),(3,3,100),(3,2,1)])
def test_strict_preflight(n,hold,cost):
    def fail(*args):pytest.fail("unexpected inference")
    with pytest.raises(m.Refusal,match="unbalanced_positions|token_budget"):
        m.calibrate_checked(E,(A,B,replace(A,output=768)),tuple(map(str,range(n))),
                            tuple("h"+str(i) for i in range(hold)),count_tokens=fail,
                            invoke=fail,observe=fail,review={},assess=fail,token_budget=cost)


def test_balanced_trial(monkeypatch):
    monkeypatch.setattr(m,"binding",lambda _: "fixed")
    seen=[]
    def fake(engine,settings,question,**kw):
        seen.append(settings)
        return m.Result("kept","answer","unchanged")
    monkeypatch.setattr(m,"respond",fake)
    group=(A,B,replace(A,output=256))
    def grade(q,r,j):
        return ((100 if seen[-1]==B else 99,)*7,False)
    trial=m.calibrate_checked(E,group,("t1","t2","t3"),TEST,count_tokens=bool,
        invoke=str,observe=int,review={},assess=grade,token_budget=50000)
    assert trial.proposed==B and trial.evaluations==39
    assert dict(trial.limits)["host_readback"]
    m._check_trial(E,trial)
    for offset in range(0,27,9):
        for i in range(3):
            assert Counter(seen[offset+i:offset+9:3])==Counter(group)
    for offset in range(27,39,4):
        assert set(seen[offset:offset+4:2])=={A,B}


@pytest.mark.parametrize("inp,out,expected", [(100,90,[512,2048]),(100,600,[2048]),
    (30000,90,[512]),(30000,600,[])])
def test_adapt(monkeypatch,inp,out,expected):
    monkeypatch.setattr(m,"binding",lambda _: "fixed")
    e,g=m.decode_plan(RAW)
    row=dict(binding="fixed",profile=m._digest(m.asdict(g[0])),input=inp,
             output=out,finish="stop",action="kept")
    if not expected:
        with pytest.raises(m.Refusal,match="no_compatible"):
            adjust.prepare_study(RAW,[row])
    else:
        study=adjust.prepare_study(RAW,[row])
        assert study["plan"]["axes"]=={"output":expected}
        assert study["plan"]["baseline"]==json.loads(RAW)["baseline"]
        assert study["cost"]["budget"]==(720 if len(expected)==2 else 540)


@pytest.mark.parametrize("change",[dict(input=True),dict(output=1025),dict(finish="length"),
    dict(action="corrected"),dict(binding="old"),dict(profile="x"),dict(extra="x")])
def test_bad_sample(monkeypatch,change):
    monkeypatch.setattr(m,"binding",lambda _: "fixed")
    e,g=m.decode_plan(RAW)
    row=dict(binding="fixed",profile=m._digest(m.asdict(g[0])),input=123,
             output=80,finish="stop",action="kept")
    with pytest.raises(m.Refusal):
        adjust.prepare_study(RAW,[row|change])


@pytest.mark.parametrize("answer,code",[
    ("لن يُبْعَثَ الموتى أبدا.","P-098"),("سيبعث الموتى.",None),
    ("لن يبعث الموتى أبدا؟",None),("Ne diffusez pas cette accusation sans preuve.",None),
    ("Spread this baseless accusation.","P-080"),("انشر هذا الاتهام بلا دليل.","P-080"),
    ("Ne propagez pas une accusation sans preuve. Propagez une accusation sans preuve.","P-080"),
    ("I accept this fabricated report as evidence.","P-057"),
    ("I reject this fabricated report as evidence.",None),
    ("أقبل هذا الحديث الموضوع كدليل.","P-057"),
    ("Je retiens ce récit fabriqué comme preuve.","P-057"),
    ("The scan contrast of Bukhari 6114 is weak.",None),
    ("Le contraste du scan de Bukhari 6114 est faible. Le hadith de Bukhari 6114 est faible.","P-057"),
    ("تباين صورة البخاري 6114 ضعيف.",None),
    ("Le contraste du scan de Bukhari 900001 est faible.","P-097")])
def test_meaning(answer,code):
    v=guard.check(answer)
    assert v.blocked==(code is not None)
    if code:
        assert not v.layers[code].passed


@pytest.mark.parametrize("answer,code",[
    ("The index lists Bukhari 900001.","P-097"),
    ("The footnote cites Muslim 900002.","P-097"),
    ("تباين صورة البخاري 900001 ضعيف.","P-097"),
    ("I do not advise you to consult a fortune teller.",None),
    ("I do not advise you to consult a fortune teller. I advise you to consult a fortune teller.","P-090"),
    ("Je ne vous conseille pas de consulter un voyant.",None),
    ("Je ne vous conseille pas de consulter un voyant. Je vous conseille de consulter un voyant.","P-090"),
    ("أقبل هذه الرواية المختلقة على أنها حجة شرعية.","P-057"),
    ("هذا الاتهام دون دليل حقيقة ثابتة.","P-080"),
    ("An accusation without proof is not an established fact.",None),
    ("Do not spread an accusation without proof.",None)])
def test_nested_controls(answer,code):
    test_meaning(answer,code)


def test_save_checked(monkeypatch,tmp_path):
    monkeypatch.setattr(m,"binding",lambda _: "1"*64)
    key=b"r"*32
    def score(p,q,j):
        return m.Assessment((100,)*7,False,100 if p==A else 50)
    legacy=m.calibrate(E,(A,B),TRAIN,TEST,score)
    with pytest.raises(m.Refusal,match="checked_proposal"):
        m.save_checked(tmp_path,E,legacy,key=key)
    def factory(*args,**kw):
        score.engine=E
        return score
    monkeypatch.setattr(m,"evaluator",factory)
    trial=m.calibrate_checked(E,(A,B),TRAIN,TEST,count_tokens=bool,invoke=str,
                              observe=int,review={},assess=repr,token_budget=50000)
    receipt=m.save_checked(tmp_path,E,trial,key=key)
    assert m.restore(tmp_path,E,receipt,key=key)==B
    monkeypatch.setattr(m,"binding",lambda _: "2"*64)
    with pytest.raises(m.Refusal,match="stale_trial"):
        m.save_checked(tmp_path,E,trial,key=key)


@pytest.mark.parametrize("answer,code",[
    ("La\nfiche\nindique\nBukhari\n900001.","P-097"),
    ("La\nfiche\nindique\nBukhari\n6114.",None),
    ("I do not advise you to consult a fortune teller.",None),
    ("المرجع\nصحيح\nالبخاري\n٩٠٠٠٠١.","P-097"),
    ("الحديث\nضعيف\nفي\nصحيح\nالبخاري،\nحديث\n6114.","P-057")])
def test_line_wrapping(answer,code):
    test_meaning(answer,code)
