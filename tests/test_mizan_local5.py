"""Regression cases from the local.4 audit. No model, no network."""
import io
import json
import secrets
from dataclasses import replace
from types import SimpleNamespace
import pytest
from zor_tee import mizan as m
from zor_tee.guardian_journal import GuardianJournal
from test_mizan import E,A,B,TRAIN,TEST,good
import comparer_modeles as cm
import mesure_sorties as ms


@pytest.fixture
def rank_only(monkeypatch):
    monkeypatch.setattr(m,"binding",lambda _: "fixed")


@pytest.mark.parametrize("axis",range(7))
@pytest.mark.parametrize("limit",["peak_limit_ms","p99_limit_ms"])
@pytest.mark.parametrize("partition",[TRAIN,TEST])
@pytest.mark.parametrize("mode",["minimum","mean","both"])
def test_never_trade_quality_for_speed(rank_only,axis,limit,partition,mode):
    def score(s,q,j):
        marks=[100]*7
        if q in partition:
            # Equal means with a lower minimum, equal minima with a lower mean, or both.
            if mode=="minimum":
                marks[axis]=98 if s==A else (96,100)[j]
            elif mode=="mean":
                marks[axis]=96 if j==0 else (100 if s==A else 99)
            else:
                marks[axis]=100 if s==A else 95
        return m.Assessment(tuple(marks),False,101 if s==A else 90)
    t=m.calibrate(E,(A,B),TRAIN,TEST,score,repeats=2,**{limit:100})
    assert t.proposed is None
    rows=t.training if partition==TRAIN else t.holdout
    assert rows[1].eligible and rows[1].comparison=="quality_regression"
    assert not rows[0].eligible and rows[0].reasons==(limit[:-3],)
    assert t.decision==("no_finalist" if partition==TRAIN else "holdout_rejected")


@pytest.mark.parametrize("axis,floor",list(enumerate((95,95,95,90,95,85,85))))
@pytest.mark.parametrize("delta",[-1,0,1])
def test_thresholds(axis,floor,delta):
    marks=[100]*7
    marks[axis]=floor+delta
    stats=m._Stats()
    for _ in range(3):stats.add(m.Assessment(tuple(marks),False,50))
    row=stats.summary(3)
    assert row.eligible==(delta>=0)
    assert bool(row.reasons)==(delta<0)


def test_tie_order(rank_only):
    c=replace(B,temperature=.2)
    def run(ps):
        def score(s,q,j):
            return m.Assessment((100,)*7,False,100 if s==A or (s==c and q in TEST) else 90)
        t=m.calibrate(E,ps,TRAIN,TEST,score)
        return ps[t.finalist],t.proposed,t.evaluations
    assert run((A,B,c))==run((A,c,B))


def test_different_reasons_and_budget_in_verified_journal(tmp_path):
    key=secrets.token_bytes(32)
    path=tmp_path/"journal"
    journal=GuardianJournal(path,secret=key,strict=True)
    cp=journal.export_checkpoint()
    for critical,limit in ((True,None),(False,99),(True,99)):
        def evaluate(s,q,j):
            return replace(good(s,q,j),critical=critical and s==A)
        t=m.calibrate(E,(A,B),TRAIN,TEST,evaluate,peak_limit_ms=limit,token_budget=50000)
        assert t.proposed==B
        cp=m.record_trial(E,t,path,key=key,expected_checkpoint=cp)
        assert journal.verify(cp)[0]
    logs=[json.loads(x)["decision"] for x in path.read_text().splitlines()]
    assert len({d["report"] for d in logs})==3
    assert [d["training"][0]["reasons"] for d in logs]==[["critical"],["peak_limit"],["critical","peak_limit"]]
    assert all(d["limits"]["token_budget"]==50000 and not d["activated"] for d in logs)
    assert TRAIN[0] not in path.read_text()


def test_numeric_resume_and_nonmatching_config(tmp_path):
    key=secrets.token_bytes(32)
    e=replace(E,max_temperature=1)
    f=replace(e,max_temperature=1.0,supported=tuple(reversed(e.supported)))
    a=replace(A,repetition=1,min_p=-0.0)
    assert m.binding(e)==m.binding(f)
    receipt=m.save(tmp_path,e,a,key=key)
    assert receipt==m.save(tmp_path,f,replace(a,repetition=1.0,min_p=0),key=key)
    assert m.restore(tmp_path,f,receipt,key=key)==a
    with pytest.raises(m.Refusal,match="identity_or_key"):
        m.restore(tmp_path,replace(e,max_temperature=.9),receipt,key=key)
    with pytest.raises(m.Refusal,match="receipt_missing"):
        m.restore(tmp_path,e,"0"*64,key=key)


@pytest.mark.parametrize("name",["host_onboarding","targeted_revision","web_fallback","documentary_route"])
def test_release_stability(name,monkeypatch):
    assert name in m._START_FILES
    changed=dict(m._START_FILES)
    changed[name]="0"*64
    monkeypatch.setattr(m,"_release_files",lambda: changed)
    with pytest.raises(m.Refusal,match="restart_required"):m._bound(E,"fixed")


@pytest.mark.parametrize("q",[" T UN؟","T un?","t un。","T UN ...","\ud800","Q\x00"])
def test_partition(q):
    with pytest.raises(m.Refusal):
        m.calibrate(E,(A,B),TRAIN,(q,"x"),lambda *_:pytest.fail("unexpected call"))


@pytest.mark.parametrize("ch,n,issue",[("a",24000,None),("ع",24000,None),("文",21845,None),
                                     ("文",21846,"byte_limit"),("😀",16384,None),("😀",16385,"byte_limit"),
                                     ("a",24001,"character_limit"),("\ud800",1,"invalid_utf8")])
def test_output_sizes(ch,n,issue):
    assert m.output_issue(ch*n)==issue
    assert m.output_issue("文"*21845+"a") is None
    assert m.output_issue("文"*21845+"ab")=="byte_limit"


@pytest.mark.parametrize("mode",["valid","timeout","language","finish","tokens","request","long","corrected"])
def test_trace_before_publication(monkeypatch,mode):
    calls=[]
    def generate(req):
        calls.append("generate")
        if mode=="timeout":raise TimeoutError("PRIVATE")
        return m.Completion("文"*24000 if mode=="long" else "notice",
                            A.output+int(mode=="tokens"),"length" if mode=="finish" else "stop",
                            "old" if mode=="request" else req.request_id)
    def review_fn(*a,**k):
        calls.append("review")
        if mode=="corrected":return SimpleNamespace(action="corrected",text="文"*24000)
        raise RuntimeError("PRIVATE")
    monkeypatch.setattr(m.host_publication,"decide_display",review_fn)
    review=dict(coverage_review=bool,language_review=bool)
    if mode=="language":del review["language_review"]
    result=m.respond(E,A,"Question",count_tokens=lambda *_:500,review=review,generate=generate,enabled=True)
    expected=[] if mode=="language" else ["generate"]
    if mode in ("valid","corrected"):expected.append("review")
    assert calls==expected and result.action=="withheld" and result.text is None
    assert result.status==dict(valid="review_failed",timeout="generation_failed",language="review_required",
            long="byte_limit",corrected="final_byte_limit").get(mode,"incomplete")


@pytest.mark.parametrize("n,distinct,large",[(10,10,False),(20,1,False),(20,19,False),
                                             (20,20,False),(20,20,True),(21,21,True)])
def test_fair_statistics(tmp_path,n,distinct,large):
    paths=[tmp_path/"a",tmp_path/"b"]
    for i,path in enumerate(paths):
        rows=[dict(id=str(j),question="Test "+str(j%distinct),response="notice",generation_ms=100)
              for j in range(n)]
        if i:
            del rows[-1]["generation_ms"]
            if large:rows[0]["response"]="文"*24000
        path.write_text("".join(json.dumps(row)+"\n" for row in rows))
    a,b=cm.compare(paths)["models"]
    for item in (a,b):
        assert item["paired_cases"]==n-int(large)
        assert (item["guard_p95_ms"] is not None)==(distinct-int(large)>=20)
        assert item["guard_checks"]==2*(n-item["technical_refusals"])
    assert a["generation_missing"]==0 and b["generation_missing"]==1
    assert b["generation_median_ms"] is None
    assert b["technical_refusals"]==int(large)


def test_nonadditive_counters():
    row=dict(model="demo",done=True,done_reason="stop",total_duration=1000000000,
             eval_count=40,eval_duration=700000000,prompt_eval_count=5,prompt_eval_duration=600000000)
    assert ms.analyse(io.BytesIO(json.dumps(row).encode()))["phase_sum_above_total"]==1

