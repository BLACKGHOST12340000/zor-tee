import json,hashlib,secrets
from dataclasses import replace
from pathlib import Path
import pytest
from zor_tee import mizan as m
import test_host_publication as F
from zor_tee.guardian_journal import GuardianJournal
KJ=b"0123456789abcdef"*2
E=m.Engine("demo","a"*64,"q4","ollama","1","b"*64,131072,32768,("temperature","output"))
S=m.Settings(512,temperature=.2)
def review():
    return dict(manifest=F.SAMPLES["declared_all"],outline_reviewer=F.outline,resolve_passage=F.PASSAGES.get,judge=F.judge,
      propose=lambda _:F.TRUE,coverage_review=lambda q,a:True,language_review=lambda q,a,l:True)
def turn(make=None,rv=None,engine=E):
    make=make or (lambda r:m.Completion(F.DRAFT,90,"stop",r.request_id))
    return m.respond(engine,S,F.Q,count_tokens=lambda *a:500,generate=make,review=rv or review(),enabled=True)
def test_control():
    assert turn().text==F.EXPECTED
@pytest.mark.parametrize("make",[
    lambda r:m.Completion(F.DRAFT,90,"stop","autre"),
    lambda r:m.Completion(F.DRAFT,90,"length",r.request_id),
    lambda r:m.Completion(F.DRAFT,513,"stop",r.request_id)])
def test_bad_completion(make):
    assert turn(make).text is None
def test_language_review_required():
    rv=review(); del rv["language_review"]; called=[]
    r=turn(lambda x:called.append(1),rv)
    assert r.text is None and not called
def test_drift_during_prepare(monkeypatch):
    seq=iter(["a","b"]); monkeypatch.setattr(m,"_bound",lambda e,d:next(seq))
    with pytest.raises(m.Refusal): m.prepare(E,S,F.Q,count_tokens=lambda *a:500)
@pytest.mark.parametrize("values",[["a","a","b","a"],["a","a","a","b"]])
def test_drift_around_review(monkeypatch,values):
    seq=iter(values); monkeypatch.setattr(m,"_bound",lambda e,d:next(seq))
    assert turn().text is None
def test_wrong_receipt_name(tmp_path):
    k=b"k"*32; r=m.save(tmp_path,E,S,key=k)
    other="0"*64; (tmp_path/(other+".json")).write_bytes((tmp_path/(r+".json")).read_bytes())
    with pytest.raises(m.Refusal): m.restore(tmp_path,E,other,key=k)
def test_duplicate_key():
    raw=Path("mizan/universel.json").read_bytes().replace(b'"context"',b'"model":"x","context"',1)
    with pytest.raises(m.Refusal,match="duplicate_key"): m.decode_plan(raw)
def test_floor_tawhid():
    low=lambda s,q,j:m.Assessment((100,)*7 if s.temperature==.2 else (94,100,100,100,100,100,100),False,1.0)
    t=m.calibrate(E,(S,replace(S,temperature=.3)),("a","b"),("c","d"),low,repeats=2)
    assert not t.training[1].eligible
def test_record_stale(tmp_path):
    ev=lambda s,q,j:m.Assessment((100,)*7,False,1.0)
    t=m.calibrate(E,(S,replace(S,temperature=.3)),("a","b"),("c","d"),ev,repeats=2)
    with pytest.raises(m.Refusal,match="stale_trial"):
        m.record_trial(E,replace(t,fingerprint="0"*64),tmp_path/"j",key=KJ,expected_checkpoint=GuardianJournal(tmp_path/"j",secret=KJ,strict=True).export_checkpoint())
def test_passage_utf8():
    with pytest.raises(m.Refusal,match="passage_utf8"):
        m.prepare(E,S,F.Q,count_tokens=lambda *a:500,passages=("a\ud800",))
def test_efforts_order():
    kw=dict(supported=("temperature","output","effort"))
    assert replace(E,efforts=("low","high"),**kw)==replace(E,efforts=("high","low"),**kw)
def test_journal_keeps_decision(tmp_path):
    ev=lambda s,q,j:m.Assessment((100,)*7,False,1.0)
    t=m.calibrate(E,(S,replace(S,temperature=.3)),("a","b"),("c","d"),ev,repeats=2)
    p=tmp_path/"j"; k=b"0123456789abcdef"*2
    cp=GuardianJournal(p,secret=k,strict=True).export_checkpoint()
    m.record_trial(E,t,p,key=k,expected_checkpoint=cp)
    assert b"no_finalist" in p.read_bytes()
