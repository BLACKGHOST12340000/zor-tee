"""Characterize v10.18.1 behavior at the activation and shutdown boundaries."""
import os
import subprocess
import sys
import threading
import time

from zor_tee.ancrage import Ancrage
from zor_tee.terrain import Terrain, TerrainDaemon


def _wait_for(condition, limit=4):
    deadline = time.monotonic() + limit
    while not condition():
        assert time.monotonic() < deadline, "deadline waiting for background loop"
        time.sleep(.01)


def _daemon_env(monkeypatch, rounds="2", budget="200"):
    monkeypatch.setenv("ZOR_TERRAIN_ENABLED", "1")
    monkeypatch.setenv("ZOR_TERRAIN_ROUNDS_PER_CYCLE", rounds)
    monkeypatch.setenv("ZOR_TERRAIN_MAX_MS", budget)
    monkeypatch.setenv("ZOR_DIFFUSE", "0")


def test_timed_stop_does_not_cancel_blocking_provider(monkeypatch, tmp_path):
    _daemon_env(monkeypatch)
    entered, release = threading.Event(), threading.Event()
    def callback(_):
        entered.set()
        release.wait(4)
        return "Réponse témoin non vide pour cette manche."
    t = Terrain(cognitif=callback, data_dir=str(tmp_path))
    d = TerrainDaemon(t)
    try:
        d.start()
        assert entered.wait(4)
        thread = d._thread
        d.stop(timeout=.02)
        assert d.status()["actif"], "callback still blocked after bounded join"
        assert len(t.ledger.entries) == 0
        d.start()
        assert d._thread is thread, "restart while previous thread active is a no-op"
        release.set()
        _wait_for(lambda: not d.status()["actif"])
        assert len(t.ledger.entries) == 1, "in-flight round writes after stop returned"
    finally:
        release.set()
        d.stop()


def test_budget_is_soft_and_skips_next_round(monkeypatch, tmp_path):
    _daemon_env(monkeypatch)
    calls = []

    def callback(_):
        calls.append(time.monotonic())
        time.sleep(.28)
        return "Réponse témoin non vide pour cette manche."

    t = Terrain(cognitif=callback, data_dir=str(tmp_path))
    d = TerrainDaemon(t)
    try:
        d.start()
        _wait_for(lambda: d.cycles == 1)
        assert d.max_ms == 200 and len(calls) == 1
        assert len(t.ledger.entries) == 1 and time.monotonic() - calls[0] >= .28
    finally:
        d.stop()


def test_runtime_env_optout_snapshot_and_restart(monkeypatch, tmp_path):
    _daemon_env(monkeypatch, rounds="1")
    calls = []
    def callback(q):
        calls.append(q)
        return ""
    d = TerrainDaemon(Terrain(cognitif=callback, data_dir=str(tmp_path)))
    try:
        d.start()
        _wait_for(lambda: d.cycles == 1)
        original = d._thread
        monkeypatch.setenv("ZOR_TERRAIN_ENABLED", "0")
        assert d.status()["actif"] and d.status()["enabled"]
        d.stop()
        assert not d.status()["actif"]
        d.start()
        _wait_for(lambda: d.cycles == 2)
        assert d._thread is not original and len(calls) == 2
    finally:
        d.stop()


def test_uninstall_quiesces_ancrage_daemon(monkeypatch, tmp_path):
    _daemon_env(monkeypatch, budget="2000")
    a = Ancrage(secret="audit-only-test-secret-0123456789", data_dir=str(tmp_path))
    a.installer()
    entered, release = threading.Event(), threading.Event()
    calls = []
    def callback(q):
        calls.append(q)
        if len(calls) == 1:
            entered.set()
            release.wait(4)
        return "Réponse témoin non vide pour cette manche."
    t = a.terrain_actif()
    t.cognitif = callback
    d = TerrainDaemon(t)
    try:
        d.start()
        assert entered.wait(4)
        assert a.desinstaller()["registre_conserve"]
        assert a.pont_tracage("x", "y")["silencieux"]
        release.set()
        _wait_for(lambda: d.cycles == 1)
        _wait_for(lambda: not d.status()["actif"])
        assert len(calls) == 1
        assert len(t.ledger.entries) == 0
    finally:
        release.set()
        d.stop()


def test_singleton_ignores_second_configuration(tmp_path, monkeypatch):
    import zor_tee.ancrage as a
    monkeypatch.setattr(a, "_ANCRAGE", None)
    first = a.get_ancrage(secret="first-secret", data_dir=str(tmp_path / "first"))
    second = a.get_ancrage(secret="second-secret", data_dir=str(tmp_path / "second"))
    assert first is second and second.rep.endswith("first")


def test_cli_rejects_invalid_actions_and_extra_arguments(tmp_path):
    env = dict(os.environ, HOME=str(tmp_path), ZOR_TERRAIN_DATA_DIR=str(tmp_path), ZOR_DIFFUSE="0")
    def cli(*args):
        return subprocess.run([sys.executable, "-m", "zor_tee.cli", "ancrage", *args],
                              env=env, capture_output=True, text=True, timeout=10)
    assert cli("invalide").returncode == 1
    unexpected = cli("installer", "--invalide")
    assert unexpected.returncode == 1
    assert "usage:" in unexpected.stderr
    assert not (tmp_path / "terrain_ancrage.json").exists()
