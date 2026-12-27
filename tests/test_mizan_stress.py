"""Load, failure and compatibility tests for Mizan. No external service."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier, Event
import random
import secrets

import pytest
from zor_tee import mizan as m
from test_mizan import E, A, B, TRAIN, TEST, good


@pytest.fixture
def fast(monkeypatch):
    monkeypatch.setattr(m, "binding", lambda e: m._digest(m.asdict(e)))


def reasoning():
    return replace(E, runtime="openai-chat", supported=("output", "effort"),
                   efforts=("low", "high"), reserve=4096)


def test_reasoning_without_sampling():
    engine = reasoning()
    assert engine.options(m.Settings(8192, effort="high")) == {
        "max_completion_tokens": 8192, "reasoning_effort": "high"}
    with pytest.raises(m.Refusal):
        engine.options(m.Settings(8192, .5, effort="high"))
    with pytest.raises(m.Refusal):
        replace(engine, supported=engine.supported+("top_p",)).options(
            m.Settings(8192, top_p=.8, effort="high"))


@pytest.mark.parametrize("value", ["medium", "xhigh", "HIGH", 1, True, None, [], {}, "low\n"])
def test_no_implicit_effort(value):
    with pytest.raises(m.Refusal):
        reasoning().options(m.Settings(512, effort=value))


@pytest.mark.parametrize("changes", [
    {"reserve": -1}, {"reserve": True}, {"reserve": 98304},
    {"max_temperature": float("inf")}, {"max_top_k": 0},
    {"max_top_k": 1.1}, {"efforts": ("low",)}, {"efforts": ["low"]},
    {"supported": ("output","effort","temperature"), "efforts":("xhigh",)}
])
def test_limits(changes):
    with pytest.raises(m.Refusal):
        replace(E, **changes)


def test_ollama_route(fast):
    engine = replace(E, supported=E.supported+("effort",), efforts=("low", "high"))
    values = engine.options(replace(A, effort="high"))
    req = m.Request(engine.model,"a","b",tuple(values.items()),5,"id",m.binding(engine))
    body = req.parameters(engine)
    assert body["think"] == "high" and "think" not in body["options"]
    assert body["stream"] is False
    with pytest.raises(m.Refusal):
        req.parameters(replace(engine, version="v2"))


def test_cost_strict(fast):
    with pytest.raises(m.Refusal, match="token_budget"):
        m.calibrate(E,(A,B),TRAIN,TEST,good,token_budget=24*512-1)
    assert m.calibrate(E,(A,B),TRAIN,TEST,good,token_budget=24*512).proposed == B
    for e in (replace(E,max_top_k=35),replace(E,max_temperature=.2)):
        with pytest.raises(m.Refusal):
            e.options(A)


def test_context_reserve_real():
    engine = replace(E, reserve=4096)
    n = engine.context-engine.reserve-A.output
    assert m.prepare(engine,A,"Essai",count_tokens=lambda *_:n).prompt_tokens == n
    with pytest.raises(m.Refusal,match="context_overflow"):
        m.prepare(engine,A,"Essai",count_tokens=lambda *_:n+1)


@pytest.mark.parametrize("axis", range(7))
def test_no_averaging_over_a_regression(fast,axis):
    def assess(p,q,j):
        marks = [98 if p == A else 100]*7
        marks[axis] = 95 if p==B or j==0 else 100
        return m.Assessment(tuple(marks),False,80 if p==B else 100)
    assert m.calibrate(E,(A,B),TRAIN,TEST,assess).proposed is None


def test_rare_latency(fast):
    def measure(p,q,j):
        return m.Assessment((100,)*7, False,
                            100 if p==A else 1000 if q.endswith("1") and j==0 else 40)
    report = m.calibrate(E,(A,B),tuple(str(i) for i in range(100)),TEST,measure)
    assert report.training[1].p95_ms==40 and report.training[1].p99_ms==1000
    assert report.proposed is None


def test_corrected_draft_earns_no_credit(monkeypatch):
    monkeypatch.setattr(m,"respond",lambda *a,**k:m.Result("corrected","ok","fixed"))
    ev = m.evaluator(E,count_tokens=bool,generate=bool,review={},assess=lambda *_:pytest.fail())
    with pytest.raises(m.Refusal,match="unavailable"):
        ev(A,"case",0)


def test_saturation_and_recovery(monkeypatch):
    gate = m.HostGate(4)
    sync = Barrier(5,timeout=15)
    release = Event()
    def active():
        sync.wait()
        assert release.wait(15)
        return m.Result("kept","ok","ok")
    monkeypatch.setattr(m,"respond",active)
    with ThreadPoolExecutor(16) as pool:
        holders = [pool.submit(gate.respond) for _ in range(4)]
        try:
            sync.wait()
            rejected = list(pool.map(lambda _:gate.respond(),range(2048)))
            assert all(r.status=="host_busy" and r.text is None for r in rejected)
        finally:
            release.set()
        assert all(f.result().action=="kept" for f in holders)
    def error():
        raise TimeoutError()
    monkeypatch.setattr(m,"respond",error)
    for _ in range(10):
        with pytest.raises(TimeoutError):
            gate.respond()


def test_20000_invalid_options():
    rng=random.Random(812)
    for _ in range(20000):
        v=rng.choice((False,True,0,-1,1048577,1.5,"1",None,{},[],float("inf")))
        with pytest.raises(m.Refusal):
            replace(A,output=v)


def test_parallel_store(tmp_path,fast):
    key = secrets.token_bytes(32)
    profiles = [replace(A,seed=k) for k in range(16)]
    def cycle(i):
        profile=profiles[i%16]
        r=m.save(tmp_path,E,profile,key=key)
        assert m.restore(tmp_path,E,r,key=key)==profile
        return r
    with ThreadPoolExecutor(8) as pool:
        receipts=list(pool.map(cycle,range(256)))
    assert len(set(receipts))==16
    assert len(list(tmp_path.glob("*.json")))==16
    assert not list(tmp_path.glob(".mizan-*"))


@pytest.mark.parametrize("n",[0,-1,True,257,1.1,"2"])
def test_host_gate_limits(n):
    with pytest.raises(m.Refusal):
        m.HostGate(n)


def test_p99_budget(fast):
    result=m.calibrate(E,(A,B),TRAIN,TEST,good,p99_limit_ms=79)
    assert result.proposed is None
    assert m.calibrate(E,(A,B),TRAIN,TEST,good,p99_limit_ms=80).proposed == B
    for bad in (True,0,float("inf"),float("nan")):
        with pytest.raises(m.Refusal):
            m.calibrate(E,(A,B),TRAIN,TEST,good,p99_limit_ms=bad)


@pytest.mark.parametrize("n",["low","medium","high","xhigh","max"])
def test_efforts_declared(n):
    engine=replace(reasoning(),efforts=(n,))
    assert engine.options(m.Settings(2048,effort=n))["reasoning_effort"]==n


def test_extreme_windows():
    host=replace(reasoning(),context=4194304,max_output=1048576)
    assert host.options(m.Settings(1048576,effort="low"))["max_completion_tokens"]==1048576
    with pytest.raises(m.Refusal):
        replace(host,context=4194305)
    with pytest.raises(m.Refusal):
        host.options(m.Settings(1048577,effort="low"))


def test_dynamic_hook(fast,monkeypatch):
    ev=m.evaluator(E,count_tokens=bool,generate=bool,review={},
                   assess=lambda *_:((100,)*7,False),gate=m.HostGate(1))
    monkeypatch.setattr(m,"respond",lambda *a,**k:m.Result("kept","ok","unchanged"))
    assert ev(A,"ok",0).marks[0]==100
    monkeypatch.setattr(m,"respond",lambda *a,**k:m.Result("withheld",None,"disabled"))
    with pytest.raises(m.Refusal):
        ev(A,"disabled",1)

