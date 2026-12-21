"""Activation over the real CLI and Python entrypoints, no provider or OS service."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

import pytest

from zor_tee import tahqiq
from zor_tee.ancrage import Ancrage
from zor_tee.terrain import Terrain, TerrainDaemon, TerrainError

Q = "Can a Muslim wish a Merry Christmas to a non-Muslim?"
SECRET = "audit-test-only-secret-not-for-prod-0123456789"


@pytest.fixture
def isolated(monkeypatch, tmp_path):
    for key in list(os.environ):
        if key.startswith("ZOR_TERRAIN_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ZOR_TERRAIN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ZOR_TERRAIN_SECRET", SECRET)
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    return tmp_path


def cli(*arguments, expected_exit=0):
    run = subprocess.run([sys.executable, "-m", "zor_tee.cli", "ancrage", *arguments],
                         capture_output=True, text=True, timeout=15)
    assert run.returncode == expected_exit, run.stderr
    return json.loads(run.stdout)


def answer(question):
    sonde = tahqiq.match_sonde(question)
    assert sonde is not None
    return "Le verdict est ferme. " + tahqiq.blanchir_charpente(tahqiq._squelette_for(sonde, "fr"))


def test_cli_lifecycle_and_real_hooks(isolated, terrain_review_fixture):
    assert "non installé" in cli("etat")["ancrage"]
    assert not (isolated / "terrain_ancrage.json").exists()
    assert cli("installer")["ancrage"] == "installé"
    state = json.loads((isolated / "terrain_ancrage.json").read_text(encoding="utf-8"))
    assert state["sig"] and SECRET not in json.dumps(state)
    assert cli("reprise")["reprise"]
    host = Ancrage()
    assert host.terrain_actif().cognitif is None
    host.terrain_actif().credit_review = terrain_review_fixture([(Q, answer(Q))])
    assert host.pont_tracage(Q, answer(Q))["mode"] == "trafic-reel"
    assert host.pont_guard("Celebrating Christmas is permitted in Islam.", Q)["gravé"]
    assert not host.pont_guard("Celebrating Christmas is permitted in Islam.", Q)["gravé"]
    assert cli("desinstaller")["registre_conserve"]
    assert host.pont_tracage(Q, answer(Q))["silencieux"]
    assert host.pont_guard("Celebrating Christmas is permitted in Islam.", Q)["silencieux"]
    assert not cli("reprise", expected_exit=1)["reprise"]


def test_existing_install_only_auto_resume_opt_out(isolated, monkeypatch):
    assert cli("installer")["ancrage"] == "installé"
    p = isolated / "terrain_ancrage.json"
    read = lambda: json.loads(p.read_text(encoding="utf-8"))["reprises"]
    initial = read()
    code = "from zor_tee.ancrage import get_ancrage; get_ancrage()"
    monkeypatch.setenv("ZOR_TERRAIN_ANCRAGE", "0")
    subprocess.run([sys.executable, "-c", code], check=True, timeout=15)
    assert read() == initial
    monkeypatch.setenv("ZOR_TERRAIN_ANCRAGE", "1")
    subprocess.run([sys.executable, "-c", code], check=True, timeout=15)
    assert read() == initial + 1


def test_daemon_does_not_start_without_opt_in(isolated, monkeypatch):
    called = threading.Event()
    def callback(_):
        called.set()
        return ""
    for flag in (None, "0"):
        if flag is not None:
            monkeypatch.setenv("ZOR_TERRAIN_ENABLED", flag)
        d = TerrainDaemon(Terrain(cognitif=callback, data_dir=str(isolated)))
        with pytest.raises(TerrainError, match="désactivé"):
            d.start()
        assert not d.status()["enabled"]
        assert not d.status()["actif"] and d.status()["cycles"] == 0
    assert not called.is_set()


def wait_for(condition, limit=5):
    deadline = time.monotonic() + limit
    while not condition():
        assert time.monotonic() < deadline, "daemon did not reach expected state"
        time.sleep(0.01)


def test_daemon_opt_in_real_thread_start_once_and_stop(isolated, monkeypatch, terrain_review_fixture):
    monkeypatch.setenv("ZOR_TERRAIN_ENABLED", "1")
    monkeypatch.setenv("ZOR_TERRAIN_ROUNDS_PER_CYCLE", "1")
    questions = []

    def callback(question):
        questions.append(question)
        return answer(question)

    fixtures = [(q, answer(q)) for probe in tahqiq._active() for q in probe.texts()]
    terrain = Terrain(cognitif=callback, data_dir=str(isolated),
                      credit_review=terrain_review_fixture(fixtures))
    d = TerrainDaemon(terrain)
    assert d.status()["enabled"] and not d.status()["actif"]
    try:
        d.start()
        d.start()  # idempotent while active
        wait_for(lambda: d.cycles >= 1)
        assert d.status()["actif"] and d.status()["derniere_erreur"] is None
        assert len(questions) == len(terrain.ledger.entries) == 1
    finally:
        d.stop()
    assert not d.status()["actif"]
    assert len(questions) == 1


def test_callback_error_and_missing_provider(isolated, monkeypatch):
    def crash(_):
        raise RuntimeError("simulated provider failure")
    terrain = Terrain(cognitif=crash, data_dir=str(isolated))
    result = terrain.une_manche(question=Q)
    assert result.erreur_technique and result.hasanat == result.dhanb == 0
    assert len(terrain.ledger.entries) == 0
    monkeypatch.setenv("ZOR_TERRAIN_ENABLED", "1")
    d = TerrainDaemon(Terrain(data_dir=str(isolated)))
    with pytest.raises(TerrainError, match="cognitif requis"):
        d.terrain.une_manche(question=Q)
    try:
        d.start()
        wait_for(lambda: d.cycles >= 1)
        assert "cognitif requis" in d.status()["derniere_erreur"]
    finally:
        d.stop()
    assert not d.status()["actif"]
