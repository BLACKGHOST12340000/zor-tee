"""Timing, adversarial selection and provider option contracts. No model required."""
import math
from dataclasses import replace,asdict
import pytest
from test_mizan import E,A,B,TRAIN,TEST
from zor_tee import mizan as m


@pytest.fixture
def synthetic(monkeypatch):
    monkeypatch.setattr(m, "binding", lambda _: "fixed")


def test_warm_start_hides_slow_finish(synthetic):
    def evaluate(p,q,j):
        return m.Assessment((100,)*7,False,(100,100,150)[j] if p==A else (60,60,150)[j])
    assert m.calibrate(E,(A,B),TRAIN,TEST,evaluate).proposed == B
    def slow(p,q,j):
        # Same peak, better overall median, but last repeat slower than control.
        if p==A:
            ms = (150,100,100)[j]
        else:
            ms = (60,60,150)[j]
        return m.Assessment((100,)*7,False,ms)
    r = m.calibrate(E,(A,B),TRAIN,TEST,slow)
    assert r.training[1].repeat_medians_ms==(60,60,150)
    assert r.proposed is None


def test_holdout_slowdown(synthetic):
    def evaluate(p,q,j):
        ms=(150,100,100)[j] if p==A else (150 if q in TEST and j==2 else 60)
        return m.Assessment((100,)*7,False,ms)
    r=m.calibrate(E,(A,B),TRAIN,TEST,evaluate)
    assert r.finalist==1 and r.proposed is None and len(r.holdout)==2


def test_absolute_outlier(synthetic):
    def evaluate(p,q,j):
        ms=100 if p==A else (3000 if j==1 and q.endswith('-0') else 50)
        return m.Assessment((100,)*7,False,ms)
    r=m.calibrate(E,(A,B),tuple(f'x-{n}' for n in range(100)),TEST,evaluate,peak_limit_ms=500)
    assert r.training[1].peak_ms==3000 and r.training[1].p99_ms==50
    assert not r.training[1].eligible and r.proposed is None


@pytest.mark.parametrize('v',[False,-1,0,math.nan,math.inf,[],{}])
def test_limit_types(v):
    with pytest.raises(m.Refusal):
        m.calibrate(E,(A,B),TRAIN,TEST,lambda *_:pytest.fail(),peak_limit_ms=v)


def test_provider_data():
    event=dict(done=True,done_reason='stop',total_duration=3000000000,
               prompt_eval_duration=500000000,prompt_eval_count=100,
               eval_count=80,eval_duration=2000000000, message="PRIVATE")
    assert m.ollama_rates(event)=={"server_ms":3000,"eval_tps":40,"prompt_eval_tps":200}
    assert m.ollama_rates(dict(event,prompt_eval_count=0,prompt_eval_duration=0))["prompt_eval_tps"] is None
    for k,v in [('done',1),('done_reason','length'),('total_duration',1),
                ('eval_count',True),('eval_count',0),('eval_duration',0),
                ('prompt_eval_count',-1),('prompt_eval_duration',None)]:
        with pytest.raises(m.Refusal):
            m.ollama_rates(dict(event,**{k:v}))


def test_timing_failure(monkeypatch):
    def prepare(*a,**kw):
        return m.Request("fixture","system","user",(),50,"id","fp")
    monkeypatch.setattr(m,"prepare",prepare)
    def broken(r):
        raise TimeoutError("PRIVATE")
    r,t=m.measure_turn(E,A,"PRIVATE",count_tokens=bool,generate=broken,enabled=True,
                       review=dict(language_review=bool,coverage_review=bool))
    assert r.text is None and t.output_tokens is None and t.input_tokens==50
    assert abs(t.before_ms+t.callback_ms+t.after_ms-t.total_ms)<1e-6
    assert "PRIVATE" not in repr(asdict(t))


def test_no_call():
    r,t=m.measure_turn(E,A,"question",count_tokens=bool,generate=lambda _:pytest.fail(),review={})
    assert r.action==t.action=="disabled" and t.callback_ms is None


@pytest.mark.parametrize('v',[True,"2",2.001,-2.01,float("nan")])
def test_bad_presence(v):
    with pytest.raises(m.Refusal):
        replace(A,presence=v)


def test_presence_declared_only():
    s=replace(A,presence=1.5)
    with pytest.raises(m.Refusal):
        E.options(s)
    engine=replace(E,runtime="vllm",supported=E.supported+("presence",))
    assert engine.options(s)["presence_penalty"]==1.5

