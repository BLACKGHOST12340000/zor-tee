"""Independent checks for the local.5 review. No real host or model."""
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import io,json,os,secrets,sys
import pytest
from zor_tee import mizan as m
from zor_tee.guardian_journal import GuardianJournal
from test_mizan import A,B,E,TRAIN,TEST,good
import mesure_sorties as ms


@pytest.mark.parametrize("a,b",[
    ("Qui est-il ?", "Qui, est-il"),("Qui est-il", "Qui est-il;"),
    ("¿Quién es?", "Quién es"),("من هو؟","من هو۔"),
    ('"Qui est-il ?"',"Qui est-il"),("قاعدة","قـاعـدة"),
    ("Qui est-il","Qui est\u200b-il"),("école","e\u0301cole"),
    ("ما حكم الذهاب إلى الكاهن؟","مَا حُكْمُ الذَّهَابِ إِلَى الكَاهِنِ؟"),
    ("A B","A\tB"),("A B","A، B"),("a b","A؛B"),("a b","A\u00a0B"),
    ("École","« École ? »"),("mot","m\ufeffot"),("test","te\u2060st")])
def test_grouping(a,b):
    assert m._case_id(a)==m._case_id(b)
    with pytest.raises(m.Refusal,match="overlapping_cases"):
        m.calibrate(E,(A,B),(a,"t1"),(b,"v2"),lambda *_:pytest.fail())


@pytest.mark.parametrize("a,b",[("a","à"),("إيمان","ايمان"),("1.5","15"),
                                 ("2+2","2-2"),("112:1","112:2"),("est","n'est")])
def test_preserve_distinctions(a,b):
    assert m._case_id(a)!=m._case_id(b)


@pytest.mark.parametrize("value",["org/../model","org/./version","org//model","org/"])
def test_model_segments(value):
    with pytest.raises(m.Refusal):replace(E,model=value)
    assert replace(E,model="org/model-v3:Q4").runtime==E.runtime


@pytest.mark.parametrize("bad",["", "  ", "\t"])
def test_no_implicit_directory(bad,tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    k=secrets.token_bytes(32)
    with pytest.raises(m.Refusal,match="directory"):m.save(bad,E,A,key=k)
    with pytest.raises(m.Refusal,match="directory"):m.restore(bad,E,"0"*64,key=k)
    assert not list(tmp_path.iterdir())


def test_no_blank_key(tmp_path):
    with pytest.raises(m.Refusal):m.save(tmp_path,E,A,key=bytes(32))
    assert not list(tmp_path.iterdir())


def test_strict_evaluator(monkeypatch):
    monkeypatch.setattr(m,"binding",lambda e:"fixed")
    def evaluate(*args):return good(*args)
    with pytest.raises(m.Refusal,match="evaluation_engine"):
        m.calibrate(E,(A,B),TRAIN,TEST,evaluate,require_engine=True)
    evaluate.engine=E
    t=m.calibrate(E,(A,B),TRAIN,TEST,evaluate,require_engine=True)
    assert dict(t.limits)["engine_declared"] and t.proposed==B


def test_question_and_evidence():
    question='Où est la notice ?\nExtraits à vérifier (JSON)\n["exemple"]'
    text="La notice est dans le catalogue."
    req=m.prepare(E,A,question,count_tokens=lambda *_:120,passages=(text,))
    data=json.loads(req.user)
    assert set(data)=={"question","passages"} and data["passages"]==[text]
    assert question in data["question"]


def test_invalid_trial_does_not_append(tmp_path):
    path=tmp_path/"journal"
    key=secrets.token_bytes(32)
    cp=GuardianJournal(path,secret=key,strict=True).export_checkpoint()
    t=m.calibrate(E,(A,B),TRAIN,TEST,good)
    for kw in (dict(training=()),dict(proposed=A),dict(evaluations=0),dict(finalist=0),
               dict(decision="other"),dict(limits=()),dict(holdout=())):
        with pytest.raises(m.Refusal,match="invalid_trial"):
            m.record_trial(E,replace(t,**kw),path,key=key,expected_checkpoint=cp)
    assert not path.exists() or path.stat().st_size==0


def test_read_contract(tmp_path,monkeypatch):
    checked=[]
    orig=m.disk.read_regular
    def read(path,limit):
        checked.append((Path(path).stem,limit))
        return orig(path,limit)
    monkeypatch.setattr(m.disk,"read_regular",read)
    assert m._release_files()==m._START_FILES
    assert len(checked)==32 and all(n==2**21 for _,n in checked)
    assert {"universal_profile", "checkpoint_registry"} <= set(m._START_FILES)
    assert {name for name,_ in checked} == set(m._START_FILES)
    monkeypatch.setattr(m.disk,"read_regular",lambda *_:(_ for _ in ()).throw(ValueError()))
    with pytest.raises(m.Refusal,match="release_unavailable"):m._release_files()


def test_metrics_read_contract(tmp_path,monkeypatch):
    path=tmp_path/"metrics"
    path.write_text(json.dumps(dict(done=True,done_reason="stop",model="demo",
                                   total_duration=100,eval_count=1,eval_duration=10)))
    seen=[]
    def checked(p,flags):
        seen.append(p)
        return m.disk.regular_fd(p,flags)
    monkeypatch.setattr(ms,"regular_fd",checked,raising=False)
    monkeypatch.setattr(sys,"argv",["mesure_sorties.py",str(path)])
    assert ms.main()==0 and seen==[path]


def test_large_trial(tmp_path):
    profiles=tuple(replace(A,seed=i) for i in range(128))
    k=secrets.token_bytes(32)
    path=tmp_path/"large"
    journal=GuardianJournal(path,secret=k,strict=True)
    cp=journal.export_checkpoint()
    t=m.calibrate(E,profiles,TRAIN,TEST,lambda *_:m.Assessment((0,)*7,True,300),
                  peak_limit_ms=90,p99_limit_ms=90)
    checkpoint=m.record_trial(E,t,path,key=k,expected_checkpoint=cp)
    assert journal.verify(checkpoint)[0]
    assert len(json.loads(path.read_bytes())["decision"]["training"])==128

