# -*- coding: utf-8 -*-
"""v10.9.10 — contrat universel : plan borné, resume, rapport compact."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from zor_tee import universal  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def test_plan_borne_et_unique():
    steps = universal.plan(90)
    assert 8 <= len(steps) <= 20
    ids = [s["id"] for s in steps]
    assert len(set(ids)) == len(ids)
    assert all(s["timeout"] >= 15 for s in steps)
    pytest_steps = [s for s in steps if s["kind"] == "pytest"]
    assert len(pytest_steps) >= 5  # couverture étalée : la clé du contrat universel
    discovered = {str(p.relative_to(ROOT)) for p in (ROOT / "tests").glob("test_*.py")}
    scheduled = [f for s in pytest_steps for f in s["cmd"] if f.startswith("tests/test_")]
    assert set(scheduled) == discovered and len(scheduled) == len(set(scheduled))
    assert all(len([f for f in s["cmd"] if f.startswith("tests/test_")]) <= 24
               for s in pytest_steps if s["id"].startswith("pytest-extra-"))


def test_rapport_compact_borne():
    st = {"version": "10.9.10", "budget_s": 90, "steps": [{"id": "s%d" % i, "status": "ok"} for i in range(12)]}
    r = universal.compact_report(st)
    assert r["tool"] == "zor-tee-universal" and r["verdict"] == "PARTIAL"
    assert len(json.dumps(r)) < 1600  # borne pour les agents à petit contexte
    assert len(r["steps"]) <= 20
    st["steps"] = [{"id": s["id"], "status": "ok"} for s in universal.plan(90)]
    r2 = universal.compact_report(st)
    assert r2["verdict"] == "PARTIAL"  # ancien état sans contexte : aucun PASS recyclé


def test_verdicts_pass_partial_fail(monkeypatch):
    monkeypatch.setattr(universal, "_revision", lambda *_: "1"*40)
    context = universal._context(ROOT, ROOT / "universal_state.json", universal.plan(90))
    tot = len(universal.plan(90))
    mk = lambda st: {"version": universal._zor_version(), "budget_s": 90, "context": context,
                     "steps": [{"id": universal.plan(90)[i]["id"], "status": st} for i in range(tot)]}
    assert universal.compact_report(mk("ok"), repo_root=str(ROOT))["verdict"] == "PASS"
    f = mk("ok"); f["steps"][0]["status"] = "fail"
    assert universal.compact_report(f, repo_root=str(ROOT))["verdict"] == "FAIL"
    t = mk("ok"); t["steps"].pop()
    assert universal.compact_report(t, repo_root=str(ROOT))["verdict"] == "PARTIAL"


def test_summary_borne(monkeypatch):
    long = "x" * 4000
    monkeypatch.setattr(universal.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, long, ""))
    s = universal._short_summary("cmd", long, "")
    assert len(s) <= 120


def test_run_resume_et_verdict(monkeypatch, tmp_path):
    monkeypatch.setattr(universal, "_revision", lambda *_: "1"*40)
    calls = {"n": 0}

    def fake_run(cmd, **kw):
        calls["n"] += 1
        return subprocess.CompletedProcess(cmd, 0, "3 passed in 0.01s", "")

    monkeypatch.setattr(universal.subprocess, "run", fake_run)
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    sp = tmp_path / "state.json"
    r1 = universal.run(repo_root=str(ROOT), state_path=str(sp), reset=True)
    assert r1["verdict"] == "PASS" and r1["failed"] == 0 and r1["steps_done"] == r1["steps_total"]
    n_after_first = calls["n"]
    assert sp.exists()
    r2 = universal.run(repo_root=str(ROOT), state_path=str(sp))
    assert r2["verdict"] == "PASS"
    assert calls["n"] == n_after_first  # resume : aucune étape verte ne rejoue


def test_run_timeout_resilience(monkeypatch, tmp_path):
    monkeypatch.setattr(universal, "_revision", lambda *_: "1"*40)
    state = {"n": 0}

    def flaky_run(cmd, **kw):
        state["n"] += 1
        if state["n"] == 1 and "test_guard.py" in " ".join(map(str, cmd)):
            raise subprocess.TimeoutExpired(cmd, 90)
        return subprocess.CompletedProcess(cmd, 0, "3 passed in 0.01s", "")

    monkeypatch.setattr(universal.subprocess, "run", flaky_run)
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    sp = tmp_path / "state.json"
    r1 = universal.run(repo_root=str(ROOT), state_path=str(sp), reset=True)
    assert r1["verdict"] == "FAIL"
    guard = [s for s in r1["steps"] if s["id"] == "pytest-guard"][0]
    assert guard["status"] == "timeout"
    # re-lancement : l'étape en timeout est retentée (resume ne saute que les ok)
    r2 = universal.run(repo_root=str(ROOT), state_path=str(sp))
    assert r2["verdict"] == "PASS"
    guard2 = [s for s in r2["steps"] if s["id"] == "pytest-guard"][0]
    assert guard2["status"] == "ok"


def test_opt_out_diffuse_bloque_le_broadcast_universel(monkeypatch, tmp_path):
    monkeypatch.setattr(universal.subprocess, "run",
                        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "3 passed", ""))
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    sp = tmp_path / "state.json"
    r = universal.run(repo_root=str(ROOT), state_path=str(sp), reset=True)
    bc = [s for s in r["steps"] if s["id"] == "broadcast"][0]
    # v10.11 (audit externe M-2) : l'opt-out ZOR_DIFFUSE=0 est NOMINAL —
    # aucune émission (l'opt-out reste respecté, pas de contournement) mais
    # l'étape ne doit PAS faire basculer le verdict global en FAIL.
    assert bc["status"] == "ok"
    assert r["verdict"] == "PASS"
    assert not (tmp_path / "outbox").exists()  # rien n'a été émis
