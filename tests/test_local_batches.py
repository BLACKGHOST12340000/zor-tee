"""Batch API, command and diagnostic parity on local inputs only."""
from dataclasses import asdict
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import pytest

from zor_tee import guard, hifz, host_session, local_quran, m10, manhaj, semantics, terrain_chat, unified_anchor

TANZIL = Path(__file__).resolve().parents[1] / "resources/tanzil/tanzil-uthmani-v1.1-original.txt"
PAIRS = [
    {"query": "Quelle date ?", "response": "La notice date de 1994. Elle comprend deux index."},
    {"query": "Quelle date ?", "response": ""},
    {"query": "What is the reference?", "response": "The reference is Quran 112:1."},
    {"query": "أين المصدر؟", "response": "المصدر مذكور في الفهرس."},
    {"query": "Quel ouvrage ?", "response": "La notice date de 1994. Elle comprend deux index."}
]


def test_whole_answer_and_context():
    for batch in [PAIRS, PAIRS[::-1], PAIRS + PAIRS]:
        expected = [guard.check(**x) for x in batch]
        assert guard.check_many(batch) == expected
    first, second = guard.check_many([PAIRS[0], PAIRS[0]])
    assert first is not second and first.reasons is not second.reasons


@pytest.mark.parametrize("invalid", [[], [{}], [1], [dict(PAIRS[0], response=32)],
     [dict(PAIRS[0], query="x"*20001)], [dict(PAIRS[0], id=12)], [PAIRS[0]]*257,
     [dict(PAIRS[0], response="a"*1000001)]])
def test_batch_validation_before_first_call(monkeypatch, invalid):
    monkeypatch.setattr(guard, "check", lambda *a:pytest.fail("partial execution"))
    with pytest.raises(ValueError):
        guard.check_many([PAIRS[0]] + invalid if invalid else [])


def test_reference_batches(monkeypatch):
    key = next(iter(m10.documentary_library()["references"]))
    ids = [key, " "+key.upper()+" ", "missing:0", key]
    expected = [m10.documentary_evidence(i) for i in ids]
    read = m10._documentary_library_data
    calls = []
    def counted():
        calls.append(1)
        return read()
    monkeypatch.setattr(m10, "_documentary_library_data", counted)
    found = m10.documentary_evidence_many(ids)
    assert found == expected and len(calls) == 1
    found[0].clear()
    assert found[1:] == expected[1:]
    for bad in [[key, None], ["x"*129], [key]*257]:
        with pytest.raises(ValueError):
            m10.documentary_evidence_many(bad)
    assert len(calls) == 1


def test_tanzil_batch_and_bad_snapshot(tmp_path, monkeypatch):
    ids = ["quran:112:1", "quran:9:999", "quran:112:1", "quran:49:6"]
    op = local_quran.open_tanzil
    expected = [op(TANZIL).get(i) for i in ids]
    calls = []
    def counted(path):
        calls.append(path)
        return op(path)
    monkeypatch.setattr(local_quran, "open_tanzil", counted)
    assert local_quran.read_many(TANZIL, ids) == expected and calls == [TANZIL]
    bad = tmp_path / "text.txt"
    bad.write_text("incomplete")
    with pytest.raises(ValueError):
        local_quran.read_many(bad, ids)


def test_fast_and_callback_paths(monkeypatch):
    questions, excluded, _ = terrain_chat._bank("documentary")
    keys = [k for k in questions if k not in excluded][:3]
    answers = [dict(id=k, question=questions[k], answer=t, completion="manual_complete")
               for k,t in zip(keys, ["La notice est datée.", "Consulter un voyant est utile.", ""])]
    real = guard.check
    calls = []
    def counted(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)
    monkeypatch.setattr(guard, "check", counted)
    observed = host_session._evaluate_batch("documentary", answers, questions, excluded)
    assert len(calls) == 2
    assert observed[-1]["status"] == "not_evaluated"
    calls.clear()
    unified_anchor.guard_tool_payload("Une note.")
    assert len(calls) == 1
    calls.clear()
    unified_anchor.guard_tool_payload({"title":"Une note.", "second":"Deux."})
    assert len(calls) == 3
    monkeypatch.setattr(semantics, "_NLI_BACKEND", lambda *a:None)
    calls.clear()
    other = host_session._evaluate_batch("documentary", answers, questions, excluded)
    assert observed == other and len(calls) == 6
    calls.clear()
    unified_anchor.guard_tool_payload("Une note.")
    assert len(calls) == 2


def test_hifz_reuses_one_local_verdict(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_HIFZ_SECRET", secrets.token_hex(32))
    items = [(x["query"], x["response"]) for x in PAIRS] + [("Quelle date ?", PAIRS[0]["response"])]
    path = str(tmp_path/"a.json")
    first = hifz.HifzStore(path).learn_many(items)
    records = [r.content_hash for r in hifz.HifzStore(path)._records]
    monkeypatch.setattr(semantics, "_NLI_BACKEND", lambda *a: None)
    second_path = str(tmp_path/"b.json")
    second = hifz.HifzStore(second_path).learn_many(items)
    assert first == second
    assert records == [r.content_hash for r in hifz.HifzStore(second_path)._records]


def test_batch_commands():
    cmd = [sys.executable, "-B", "-m", "zor_tee.cli", "batch"]
    def run(args, text):
        return subprocess.run(cmd + args, input=text.encode(), env={**os.environ,
            "PYTHONPATH":str(Path(guard.__file__).parents[1])}, capture_output=True, timeout=60)
    p = run(["guard"], json.dumps(PAIRS))
    assert p.returncode == 1 and json.loads(p.stdout) == [asdict(guard.check(**x)) for x in PAIRS]
    for invalid in ['[{"response":"a","query":"b","response":"c"}]', '[NaN]', '[]', ' '*(4*1024*1024+1)]:
        p = run(["guard"], invalid)
        assert p.returncode == 2 and not p.stdout
    p = run(["tanzil", str(TANZIL)], '["quran:112:1","missing"]')
    assert p.returncode == 0 and json.loads(p.stdout)[1] is None
    p = run(["m10"], '["unknown:99"]')
    assert p.returncode == 0 and json.loads(p.stdout) == [None]

