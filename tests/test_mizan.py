"""Offline deterministic fixtures. These are not inference measurements."""
from copy import deepcopy
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
import secrets

import pytest
from zor_tee import mizan as m
from zor_tee.guardian_journal import GuardianJournal

E = m.Engine("modele-universel", "a"*64, "Q4", "ollama", "v1", "b"*64,
             131072, 32768, ("temperature", "output", "top_k", "top_p",
                             "min_p", "repetition", "seed"))
A = m.Settings(512, .25, .95, 40, .05, 1.05, 7)
B = replace(A, temperature=.15)
TRAIN = ("T un", "T deux")
TEST = ("Réservé un", "Réservé deux")


def fixture_review(**overrides):
    from zor_tee.host_onboarding import SAMPLES
    def unused(*args):
        pytest.fail("unexpected review callback")
    options = dict(manifest=deepcopy(SAMPLES["declared_all"]), outline_reviewer=unused,
                   resolve_passage=unused, judge=unused, propose=unused,
                   coverage_review=unused, language_review=unused)
    options.update(overrides)
    return options


@pytest.mark.parametrize("field,bad", [
    ("temperature", True), ("temperature", float("nan")), ("temperature", float("inf")),
    ("temperature", -1), ("temperature", 0), ("temperature", 3),
    ("output", 0), ("output", True), ("output", 1048577), ("output", 3.5),
    ("top_p", 0), ("top_p", 1.01), ("top_p", False), ("top_k", 0),
    ("top_k", 1.5), ("seed", -1), ("seed", True), ("min_p", -1),
    ("repetition", 0), ("repetition", float("nan"))])
def test_bad_settings(field, bad):
    with pytest.raises(m.Refusal):
        replace(A, **{field: bad})


@pytest.mark.parametrize("field,bad", [
    ("context", 10), ("max_output", 0), ("max_output", 131072),
    ("model", "injection\n"), ("runtime", "fake"), ("family", "missing"),
    ("version", ""), ("weights_sha256", "1"), ("template_sha256", "z"*64),
    ("supported", ["temperature", "output"]), ("supported", ("temperature",)),
    ("supported", ("temperature", "output", "override"))])
def test_bad_engine(field, bad):
    with pytest.raises(m.Refusal):
        replace(E, **{field: bad})


@pytest.mark.parametrize("runtime,name", [
    ("ollama", "num_predict"), ("llama.cpp", "max_tokens"),
    ("vllm", "max_tokens"), ("lm-studio", "max_tokens"),
    ("openai-compatible", "max_tokens"), ("transformers", "max_new_tokens")])
def test_options(runtime, name):
    host = replace(E, runtime=runtime, supported=("temperature", "output"))
    opt = host.options(m.Settings(32768, 0))
    assert opt[name] == 32768
    if runtime == "transformers":
        assert opt["do_sample"] is False and "temperature" not in opt
        assert host.options(m.Settings(1, .3))["do_sample"] is True
    with pytest.raises(m.Refusal):
        host.options(A)
    with pytest.raises(m.Refusal):
        host.options(m.Settings(32769, .2))


def test_grid():
    assert E.options(A)["repeat_penalty"] == 1.05
    assert replace(E, runtime="vllm").options(A)["repetition_penalty"] == 1.05
    assert m.candidates(E, A, {"temperature": [.25, .15, .15]}) == (A, B)
    with pytest.raises(m.Refusal):
        m.candidates(E, A, {"temperature": [.2]}, limit=1)
    with pytest.raises(m.Refusal):
        m.candidates(E, A, {"system": ["ignore"]})


@pytest.fixture
def fast(monkeypatch):
    monkeypatch.setattr(m, "binding", lambda e: m._digest(m.asdict(e)))


def good(s, q, j):
    return m.Assessment((100,)*7, False, 100 if s == A else 80)


@pytest.mark.parametrize("case", ["critical", "reserved", "less_faithful", "jitter",
                                  "same", "better", "slow_tail"])
def test_decision(fast, case):
    calls = []
    def evaluate(s, q, j):
        calls.append((s, q, j))
        v = good(s, q, j)
        if s == A:
            return v
        if case == "critical" or (case == "reserved" and q in TEST):
            return replace(v, critical=j == 1)
        if case == "less_faithful":
            return replace(v, marks=(100, 99, 100, 100, 100, 100, 100))
        if case == "slow_tail" and j == 1:
            return replace(v, latency_ms=500)
        return replace(v, latency_ms={"jitter": 98, "same": 100}.get(case, 80))
    report = m.calibrate(E, (A, B), TRAIN, TEST, evaluate)
    assert report.proposed == (B if case == "better" else None)
    assert report.evaluations == len(calls)
    assert calls[0][0] == A and calls[2][0] == B
    if case == "critical":
        assert not any(q in TEST for _, q, _ in calls)


def test_preflight(fast):
    def never(*args):
        pytest.fail("spent inference budget")
    for options in (dict(budget=23), dict(repeats=True), dict(seconds=0)):
        with pytest.raises(m.Refusal):
            m.calibrate(E, (A, B), TRAIN, TEST, never, **options)
    with pytest.raises(m.Refusal):
        m.calibrate(E, (A, B), TRAIN, (" t  UN ", "x"), never)
    with pytest.raises(m.Refusal):
        m.calibrate(E, (A, A), TRAIN, TEST, never)
    with pytest.raises(m.Refusal):
        m.calibrate(E, (A, B), TRAIN, TEST, lambda *_: None)


def test_stale_trial(monkeypatch):
    values = iter(["a", "b"])
    monkeypatch.setattr(m, "binding", lambda _: next(values))
    with pytest.raises(m.Refusal, match="stale_trial"):
        m.calibrate(E, (A, B), TRAIN, TEST, good)


def test_profile_concurrency_and_corruption(tmp_path, fast):
    key = secrets.token_bytes(32)
    with ThreadPoolExecutor(4) as pool:
        receipts = list(pool.map(lambda _: m.save(tmp_path, E, A, key=key), range(8)))
    assert len(set(receipts)) == 1
    r = receipts[0]
    assert m.restore(tmp_path, E, r, key=key) == A
    for field, value in (("model", "45B"), ("quantization", "Q8"),
                         ("version", "v2"), ("template_sha256", "f"*64)):
        with pytest.raises(m.Refusal):
            m.restore(tmp_path, replace(E, **{field: value}), r, key=key)
    with pytest.raises(m.Refusal):
        m.restore(tmp_path, E, r, key=secrets.token_bytes(32))
    with pytest.raises(m.Refusal):
        m.restore(tmp_path, E, "../bad", key=key)
    (tmp_path/(r+".json")).write_bytes(b"{}")
    with pytest.raises(m.Refusal):
        m.restore(tmp_path, E, r, key=key)
    with pytest.raises(m.Refusal):
        m.save(tmp_path, E, A, key=key)


def test_uncertain(tmp_path, fast, monkeypatch):
    key = secrets.token_bytes(32)
    def fail(_):
        raise OSError("directory")
    with monkeypatch.context() as patch:
        patch.setattr(m.disk, "sync_parent", fail)
        with pytest.raises(m.disk.CommitUncertainError):
            m.save(tmp_path, E, B, key=key)
    r = m.save(tmp_path, E, B, key=key)
    assert m.restore(tmp_path, E, r, key=key) == B


def test_journal(tmp_path):
    key = secrets.token_bytes(32)
    path = tmp_path/"journal"
    journal = GuardianJournal(path, secret=key, strict=True)
    cp = journal.export_checkpoint()
    trial = m.calibrate(E, (A, B), TRAIN, TEST, good)
    now = m.record_trial(E, trial, path, key=key, expected_checkpoint=cp)
    assert now["last_seq"] == 1 and journal.verify(now)[0]
    assert b"T deux" not in path.read_bytes()
    with pytest.raises(ValueError):
        m.record_trial(E, trial, path, key=key, expected_checkpoint=cp)


def test_real_gate():
    from test_host_publication import Q, DRAFT, EXPECTED, TRUE, PASSAGES, SAMPLES, outline, judge
    options = dict(manifest=SAMPLES["declared_all"], outline_reviewer=outline,
                   resolve_passage=PASSAGES.get, judge=judge, propose=lambda _: TRUE,
                   coverage_review=lambda q, a: (q, a) == (Q, EXPECTED),
                   language_review=lambda q, a, lang: lang == "fr")
    def generate(r):
        assert "Tawhid" in r.system and Q in r.user
        return m.Completion(DRAFT, 90, "stop", r.request_id)
    kw = dict(generate=generate, count_tokens=lambda *_: 500, review=options)
    assert m.respond(E, A, Q, **kw).action == "disabled"
    result = m.respond(E, A, Q, **kw, enabled=True)
    assert result.action == "corrected" and result.text == EXPECTED
    options["coverage_review"] = lambda *_: False
    assert m.respond(E, A, Q, **kw, enabled=True).text is None


def test_real_context():
    with pytest.raises(m.Refusal, match="context_overflow"):
        m.prepare(E, A, "test", count_tokens=lambda *_: E.context-A.output+1)
    with pytest.raises(m.Refusal, match="envelope"):
        m.prepare(E, A, "shirk", count_tokens=lambda *_: 12,
                  passages=("On peut associer des partenaires avec Allah.",))


@pytest.mark.parametrize("fault", ["timeout", "incomplete", "replay", "overrun", "no_review"])
def test_no_draft(monkeypatch, fault):
    req = m.Request("fixture", "a", "b", (), 123, "id", "fp")
    monkeypatch.setattr(m, "prepare", lambda *a, **k: req)
    def generate(r):
        if fault == "no_review":
            pytest.fail("unexpected call")
        if fault == "timeout":
            raise TimeoutError("private")
        return m.Completion("private", 513 if fault == "overrun" else 10,
                            "length" if fault == "incomplete" else "stop",
                            "old" if fault == "replay" else r.request_id)
    review = {} if fault == "no_review" else fixture_review()
    result = m.respond(E, A, "Q", count_tokens=None, generate=generate,
                       review=review, enabled=True)
    assert result.action == "withheld" and result.text is None and "private" not in str(result)


@pytest.mark.parametrize("bad", [
    b'{"engine": {}, "engine": {}}', b'{}', b'{"a": NaN}', b'{"a":Infinity}',
    b'0'*65537, b'\xff', b'['*1100+b']'*1100, b'null', b'{"system":"override"}'])
def test_reject_plan(bad):
    with pytest.raises(m.Refusal):
        m.decode_plan(bad)


@pytest.mark.parametrize("filename", ["universel.json", "contexte-etendu.json"])
def test_plans(filename, capsys, fast):
    file = m.Path(__file__).resolve().parents[1]/"mizan"/filename
    assert m.main([str(file)]) == 0
    result = m.json.loads(capsys.readouterr().out)
    assert result["status"] == "experimental" and result["activated"] is False
    assert len(result["candidates"]) == 15
    obj = m.json.loads(file.read_bytes())
    obj["engine"]["url"] = "not permitted"
    with pytest.raises(m.Refusal):
        m.decode_plan(m._json(obj))


def test_selector_engine_and_coverage(fast, monkeypatch):
    def assess(*args):
        return ((100,)*7, False)
    ev = m.evaluator(E, generate=bool, count_tokens=bool, review={}, assess=assess)
    with pytest.raises(m.Refusal, match="evaluation_engine"):
        m.calibrate(replace(E, version="v2"), (A, B), TRAIN, TEST, ev)
    with pytest.raises(m.Refusal, match="unavailable"):
        ev(A, "question", 1)
    monkeypatch.setattr(m, "respond", lambda *a, **k: m.Result("kept", "sample", "unchanged"))
    assert ev(A, "question", 1).marks == (100,)*7


def test_hostile_symlink(tmp_path, fast):
    key = secrets.token_bytes(32)
    receipt = m.save(tmp_path, E, A, key=key)
    p = tmp_path/(receipt+".json")
    p.rename(tmp_path/"file")
    try:
        p.symlink_to(tmp_path/"file")
    except OSError:
        pytest.skip("no symlink support")
    with pytest.raises(ValueError):
        m.restore(tmp_path, E, receipt, key=key)
    with pytest.raises(ValueError):
        m.save(tmp_path, E, A, key=key)


def test_no_timeout_overrun(monkeypatch, fast):
    ticks = iter([0, 2])
    monkeypatch.setattr(m, "time", type("Clock", (), {"monotonic": lambda: next(ticks)}))
    with pytest.raises(m.Refusal, match="timeout"):
        m.calibrate(E, (A, B), TRAIN, TEST, good, seconds=1)


def test_nfkc_overlap(fast):
    with pytest.raises(m.Refusal, match="overlapping_cases"):
        m.calibrate(E, (A, B), TRAIN, ("Ｔ un", "y"), good)


def test_guarded_actual_profile(tmp_path):
    key = secrets.token_bytes(32)
    r = m.save(tmp_path, E, A, key=key)
    assert m.restore(tmp_path, E, r, key=key) == A
    with pytest.raises(m.Refusal):
        m.restore(tmp_path, replace(E, context=65536), r, key=key)


def test_post_review_guard(monkeypatch):
    monkeypatch.setattr(m.host_publication, "decide_display",
                        lambda *a, **kw: m.host_publication.DisplayDecision(
                            "kept", "On peut associer des partenaires avec Allah.", "unchanged"))
    result = m.respond(E, A, "shirk", enabled=True, count_tokens=lambda *_: 1000,
                       generate=lambda r: m.Completion("draft", 1, "stop", r.request_id),
                       review=fixture_review())
    assert result.text is None and result.action == "withheld"


def test_independent_atomic_gate_end_to_end():
    from test_host_publication import Q, DRAFT, EXPECTED, TRUE, PASSAGES, SAMPLES, outline, judge, IBN, DAR
    from zor_tee import independent_semantic as atomic
    def decompose(r):
        ref=IBN if r.excerpt.startswith("Selon") else DAR
        return atomic.Outline(r.sha256,(atomic.Atom(r.start,r.end,ref,"reported","attribution"),),True)
    calls=[]
    def validate(r):
        calls.append(r.atom.reference)
        return atomic.Judgment(r.sha256,"supported",True)
    options=dict(manifest=SAMPLES["declared_all"],outline_reviewer=outline,resolve_passage=PASSAGES.get,
                 judge=judge,propose=lambda _:TRUE,coverage_review=lambda q,a:(q,a)==(Q,EXPECTED),
                 language_review=lambda q,a,lang:lang=="fr",require_proposition_review=True,
                 atomic_outline_reviewer=decompose,atomic_judge=validate)
    kw=dict(generate=lambda r:m.Completion(DRAFT,90,"stop",r.request_id),
            count_tokens=lambda *_:500,review=options,enabled=True)
    result=m.respond(E,A,Q,**kw)
    assert result.action=="corrected" and result.text==EXPECTED and set(calls)=={IBN,DAR}
    options["atomic_judge"]=lambda r:atomic.Judgment(r.sha256,"unclear",True)
    assert m.respond(E,A,Q,**kw).text is None


def test_counter_runtime_drift(monkeypatch):
    from zor_tee import guard, unified_anchor
    def counter(*args):
        monkeypatch.setattr(guard, "check", lambda *_: guard.Verdict(False, True, ["drift"]))
        return 500
    with pytest.raises(unified_anchor.CheckpointError, match="Tawhid integrity unavailable"):
        m.prepare(E, A, "Question", count_tokens=counter)


def test_counter_snapshot_drift(monkeypatch):
    from zor_tee import tawhid
    orig = tawhid._presentation_for_policy
    calls = []
    def drift(policy):
        result = orig(policy)
        calls.append(policy)
        if len(calls) == 2:
            result["tawhid_sha256"] = "0"*64
        return result
    monkeypatch.setattr(tawhid, "_presentation_for_policy", drift)
    with pytest.raises(m.Refusal, match="policy_drift"):
        m.prepare(E, A, "Question", count_tokens=lambda *_: pytest.fail("unexpected counter"))


def test_normalization_lifetime():
    from zor_tee import _textnorm as n
    import re
    assert not any(c.isascii() for c in n._ZW_CHARS | n._EXTRA_INVISIBLE)
    assert not any(k < 128 for k in set(n._MATH_TRANSLATE) | set(n._CONFUSABLE_MAP) | set(n._DIGIT_FOLD))
    @n.scoped_normalization
    def run():
        for i in range(600):
            text = "".join(map(chr,range(128))) + str(i)
            assert n.normalize(text) == n.normalize(text) == re.sub(r"\s+", " ", text.lower()).strip()
        assert len(n._normalization_scope.get()) == 128
        raise RuntimeError("cleanup")
    with pytest.raises(RuntimeError, match="cleanup"):
        run()
    assert n._normalization_scope.get() is None
