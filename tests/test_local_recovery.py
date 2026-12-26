"""Authenticated, operator-requested forward recovery in temporary sessions."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

import pytest
from zor_tee import host_session as hs
from zor_tee.guardian_journal import GuardianJournal


def _answers(offer):
    return [dict(item, answer="La notice figure au catalogue.", completion="manual_complete")
            for item in offer["questions"][:2]]


def _interrupt(monkeypatch, function, stop):
    real = hs._atomic_write
    def fail(path, body):
        if path.name == stop:
            raise OSError("simulated write failure")
        real(path, body)
    with monkeypatch.context() as m:
        m.setattr(hs, "_atomic_write", fail)
        with pytest.raises(hs.HostSessionError):
            function()


@pytest.mark.parametrize("action", ["next", "submit", "close"])
@pytest.mark.parametrize("stop", ["progress.json", "checkpoint.json"])
def test_recover_once(tmp_path, monkeypatch, action, stop):
    s, key = tmp_path / "session", secrets.token_bytes(32)
    initial = hs.init_session(s, "documentary", limit=3, secret=key)
    offer = hs.next_questions(s, count=3, secret=key) if action != "next" else initial
    previous = offer["checkpoint"]
    def operation():
        if action == "next":
            return hs.next_questions(s, count=3, secret=key)
        if action == "close":
            return hs.close_session(s, secret=key)
        return hs.submit_answers(s, _answers(offer), secret=key)
    _interrupt(monkeypatch, operation, stop)
    with pytest.raises(hs.HostSessionError):
        hs.report_session(s, secret=key)
    before = (s / "journal.jsonl").read_bytes()
    monkeypatch.setattr(hs, "_evaluate_batch", lambda *args: pytest.fail("re-evaluation"))
    recovered = hs.recover_session(s, secret=key, expected_checkpoint=previous)
    assert recovered["recovered"] and recovered["journal_seq"] == previous["last_seq"] + 1
    assert recovered["production_credit"] == recovered["earned_credit"] == 0
    assert recovered["closed"] == (action == "close")
    assert len(recovered["results"]) == (2 if action == "submit" else 0)
    again = hs.recover_session(s, secret=key, expected_checkpoint=recovered["checkpoint"])
    assert not again["recovered"] and again["checkpoint"] == recovered["checkpoint"]
    if action != "close":
        batch = hs.next_questions(s, count=1, secret=key)
        assert len(batch["questions"]) == (1 if action == "submit" else 3)
        if action == "submit":
            with pytest.raises(hs.HostSessionError):
                hs.submit_answers(s, _answers(offer), secret=key)
    assert before == (s / "journal.jsonl").read_bytes()


def test_reject_unproven_recovery_and_stale_writer(tmp_path, monkeypatch):
    s, key = tmp_path / "session", secrets.token_bytes(32)
    first = hs.init_session(s, "documentary", limit=2, secret=key)["checkpoint"]
    offer = hs.next_questions(s, secret=key)
    cp = offer["checkpoint"]
    with pytest.raises(hs.HostSessionError):
        hs.close_session(s, secret=key, expected_checkpoint=first)
    _interrupt(monkeypatch, lambda: hs.submit_answers(s, _answers(offer), secret=key), "progress.json")
    def files():
        return {p.name: p.read_bytes() for p in s.glob("*.json*")}
    before = files()
    for bad in [first, None, {**cp, "last_seq":9}, {**cp, "mac":"0"*64}]:
        with pytest.raises(hs.HostSessionError):
            hs.recover_session(s, secret=key, expected_checkpoint=bad)
    for args in [dict(allow_unsigned=True), dict(secret=secrets.token_bytes(32))]:
        with pytest.raises(hs.HostSessionError):
            hs.recover_session(s, expected_checkpoint=cp, **args)
    with monkeypatch.context() as m:
        m.setattr(hs, "verify_anchor", lambda x: (False, "simulated drift"))
        with pytest.raises(hs.HostSessionError):
            hs.recover_session(s, secret=key, expected_checkpoint=cp)
    assert files() == before
    journal = s / "journal.jsonl"
    journal.write_bytes(before[journal.name][:-3])
    with pytest.raises(hs.HostSessionError):
        hs.recover_session(s, secret=key, expected_checkpoint=cp)
    assert journal.read_bytes() == before[journal.name][:-3]


def test_second_interruption_and_racing_journal(tmp_path, monkeypatch):
    key = secrets.token_bytes(32)
    s = tmp_path / "session"
    cp = hs.init_session(s, "documentary", limit=3, secret=key)["checkpoint"]
    _interrupt(monkeypatch, lambda: hs.next_questions(s, secret=key), "progress.json")
    _interrupt(monkeypatch, lambda: hs.recover_session(s, secret=key, expected_checkpoint=cp), "checkpoint.json")
    report = hs.recover_session(s, secret=key, expected_checkpoint=cp)
    assert report["recovered"] and report["journal_seq"] == 2
    old = (s / "progress.json").read_bytes()
    score = hs._evaluate_batch
    def concurrent(*args):
        value = score(*args)
        GuardianJournal(s / "journal.jsonl", secret=key, strict=True).append("test", {"id":1})
        return value
    monkeypatch.setattr(hs, "_evaluate_batch", concurrent)
    offer = hs.next_questions(s, secret=key)
    with pytest.raises(hs.HostSessionError):
        hs.submit_answers(s, _answers(offer), secret=key)
    assert (s / "progress.json").read_bytes() == old
    with pytest.raises(hs.HostSessionError):
        hs.recover_session(s, secret=key, expected_checkpoint=report["checkpoint"])


@pytest.mark.parametrize("stop", ["progress.json", "checkpoint.json"])
def test_real_process_exit_and_cli(tmp_path, stop):
    s = tmp_path / "session"
    key = secrets.token_hex(32)
    env = {**os.environ, hs.SECRET_ENV:key, "PYTHONPATH":str(Path(hs.__file__).parents[1])}
    # Every stage runs in a fresh interpreter. Other tests may have loaded
    # optional M10 tables into the pytest process, changing its policy digest.
    cli = [sys.executable, "-B", "-m", "zor_tee.host_session"]
    def invoke(stage, *args):
        run = subprocess.run(cli + [stage, "--state", str(s), *args], env=env,
                             capture_output=True, timeout=60, check=True)
        return json.loads(run.stdout)
    invoke("init", "--bank", "documentary", "--limit", "2")
    offer = invoke("next")
    receipt = tmp_path / "receipt.json"
    receipt.write_text(json.dumps(offer["checkpoint"]))
    code = """
import json, os, sys
from zor_tee import host_session as h
write = h._atomic_write
def stop_at(path, value):
    if path.name == sys.argv[2]:
        os._exit(73)
    write(path, value)
h._atomic_write = stop_at
h.submit_answers(sys.argv[1], json.load(sys.stdin))
"""
    proc = subprocess.run([sys.executable, "-B", "-c", code, str(s), stop],
                          input=json.dumps(_answers(offer)), text=True, env=env, timeout=60)
    assert proc.returncode == 73
    cmd = [sys.executable, "-B", "-m", "zor_tee.host_session", "recover", "--state", str(s),
           "--expected-checkpoint"]
    for path, expected in [(s / "checkpoint.json", 2), (receipt, 0)]:
        proc = subprocess.run(cmd + [str(path)], env=env, capture_output=True, timeout=60)
        assert proc.returncode == expected
    assert json.loads(proc.stdout)["recovered"]
    report = invoke("report")
    assert report["journal_seq"] == 3 and report["summary"]["submitted"] == 2



def test_revocation_sync_retry(tmp_path, monkeypatch):
    from zor_tee import ancrage
    a = ancrage.Ancrage(secret=secrets.token_hex(32), data_dir=str(tmp_path/"a"))
    assert a.installer()["nouvelle_installation"]
    calls = []
    real = ancrage.sync_parent

    def uncertain(path):
        calls.append(path)
        if len(calls) == 1:
            raise OSError("simulated sync error")
        return real(path)

    monkeypatch.setattr(ancrage, "sync_parent", uncertain)
    assert not a.desinstaller()["scellé"]
    assert not a.reprise()["reprise"]
    assert a.desinstaller()["scellé"] and len(calls) == 2
    assert not a.reprise()["reprise"]
