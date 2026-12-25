"""Ancrage state invariants, exercised via real processes and filesystem errors."""
import concurrent.futures
import json
import os
import subprocess
import sys

import pytest

from zor_tee.ancrage import Ancrage, AncrageError

SECRET = "test-ancrage-explicit-key-032-public-testing"


@pytest.fixture
def state(monkeypatch, tmp_path):
    for k in list(os.environ):
        if k.startswith("ZOR_"):
            monkeypatch.delenv(k)
    monkeypatch.setenv("ZOR_TERRAIN_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ZOR_TERRAIN_SECRET", SECRET)
    monkeypatch.setenv("ZOR_TERRAIN_STRICT", "1")
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    return tmp_path / "data"


def check_no_writes(a, *, revoked=False):
    assert a.pont_tracage("q", "r")["silencieux"]
    assert a.pont_guard("", "q")["silencieux"]
    assert a.battement()["battement"] == ("silencieux (désinstallé)" if revoked else "silencieux")
    assert not a.reprise()["reprise"]
    with pytest.raises(AncrageError):
        with a.transaction_active():
            pytest.fail("inactivity must refuse the write transaction")


def test_absent_consent_no_file_creation(state):
    a = Ancrage()
    check_no_writes(a)
    assert not a.desinstaller()["scellé"]
    with pytest.raises(AncrageError):
        a.terrain_actif()
    assert not state.exists()


def test_no_secret_or_weak_secret_never_installs_in_strict(state, monkeypatch):
    for secret in (None, "short", "zor-ancrage-defaut"):
        monkeypatch.delenv("ZOR_TERRAIN_SECRET", raising=False)
        a = Ancrage(secret=secret)
        assert a.installer()["ancrage"] == "refusé"
        assert not state.exists()


@pytest.mark.parametrize("malformed", [b"[]", b'{"sig":null}', "signed incomplete"])
def test_invalid_states_no_writes(state, malformed):
    a = Ancrage()
    state.mkdir()
    p = state / "terrain_ancrage.json"
    raw = malformed if isinstance(malformed, bytes) else json.dumps(
        a._sceller({"v": "ancrage-v1", "battements": 1})
    ).encode()
    p.write_bytes(raw)
    check_no_writes(a)
    assert not a.desinstaller()["scellé"]
    assert a.installer()["ancrage"] == "refusé"
    assert set(state.iterdir()) == {p} and p.read_bytes() == raw


def test_suspend_then_revoke_preserves_disk(state, monkeypatch):
    a = Ancrage()
    assert a.installer()["nouvelle_installation"]
    sig = state / "terrain_ancrage.json"
    snapshot = {p.name: p.read_bytes() for p in state.iterdir()}
    monkeypatch.setenv("ZOR_TERRAIN_ANCRAGE", "0")
    check_no_writes(a)
    assert a.etat()["suspendu"]
    assert {p.name: p.read_bytes() for p in state.iterdir()} == snapshot
    assert a.desinstaller()["scellé"]
    monkeypatch.delenv("ZOR_TERRAIN_ANCRAGE")
    raw = sig.read_bytes()
    check_no_writes(a, revoked=True)
    assert a.etat()["ancrage"] == "désinstallé"
    assert sig.read_bytes() == raw


def test_failing_checkpoint_does_not_advance_state(state):
    a = Ancrage()
    assert a.installer()["nouvelle_installation"]
    cp = state / "terrain_checkpoint.json"
    cp.unlink()
    cp.mkdir()
    p = state / "terrain_ancrage.json"
    raw = p.read_bytes()
    r = a.reprise()
    assert not r["reprise"] and r["checkpoint"] == "non confirmé"
    assert a.battement()["battement"] == "non scellé"
    assert p.read_bytes() == raw


def test_bad_ledger_surfaces_structured_refusal(state):
    a = Ancrage()
    assert a.installer()["nouvelle_installation"]
    ledger = state / "terrain_ledger.jsonl"
    ledger.write_text('{"e":unclosed')
    raw = (state / "terrain_ancrage.json").read_bytes()
    assert not Ancrage().reprise()["reprise"]
    assert (state / "terrain_ancrage.json").read_bytes() == raw


def invoke(method):
    code = "import json; from zor_tee.ancrage import Ancrage; print(json.dumps(Ancrage()." + method + "()))"
    p = subprocess.run([sys.executable, "-c", code], capture_output=True,
                       text=True, check=True, timeout=60)
    return json.loads(p.stdout)


def test_concurrent_install_beats_and_revocation(state):
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(invoke, ["installer"] * 8))
        assert sum(x["nouvelle_installation"] for x in results) == 1
        assert all(x["ancrage"] == "installé" for x in results)
        results = list(pool.map(invoke, ["battement"] * 8))
        assert all(x["battement"] == "scellé" for x in results)
        assert Ancrage().etat()["battements"] == 9
        results = list(pool.map(invoke, ["battement"] * 4 + ["desinstaller"] + ["battement"] * 3))
        assert results[4]["scellé"]
        assert all(x["battement"] in ("scellé", "silencieux", "silencieux (désinstallé)") for i, x in enumerate(results) if i != 4)
    assert Ancrage().etat()["ancrage"] == "désinstallé"
    assert not list(state.glob(".terrain_ancrage-*"))
    check_no_writes(Ancrage(), revoked=True)


def test_old_terrain_cannot_grave_after_fast_reinstall(state):
    a = Ancrage()
    assert a.installer()["nouvelle_installation"]
    old = a.terrain_actif()
    assert old._ancrage_autorise()
    reconfigured = Ancrage()
    assert reconfigured.desinstaller()["scellé"]
    assert reconfigured.installer()["nouvelle_installation"]
    assert not old._ancrage_autorise()
    assert a.terrain_actif() is not old
    assert a.terrain_actif()._ancrage_autorise()


def test_corruption_refused_even_if_terrain_already_cached(state):
    a = Ancrage()
    assert a.installer()["nouvelle_installation"]
    a.terrain_actif()
    state.joinpath("terrain_ledger.jsonl").write_text('{"e":unfinished')
    p = state / "terrain_ancrage.json"
    prior = p.read_bytes()
    assert not a.reprise()["reprise"]
    assert a.battement()["battement"] == "non scellé"
    assert p.read_bytes() == prior


def test_battement_retries_only_atomic_inode_change(state, monkeypatch):
    from zor_tee import _local_storage
    a = Ancrage()
    assert a.installer()["nouvelle_installation"]
    original = _local_storage.read_regular
    attempts = []

    def transient(path, limit):
        if os.fspath(path) == a.etat_path:
            attempts.append(path)
            if len(attempts) == 1:
                raise ValueError("file changed or unsafe")
        return original(path, limit)

    monkeypatch.setattr(_local_storage, "read_regular", transient)
    assert Ancrage().battement()["battement"] == "scellé"
    assert Ancrage().etat()["battements"] == 2
    assert len(attempts) >= 2


@pytest.mark.parametrize("mode", ["persistent_swap", "symlink", "tampered_after_swap"])
def test_inode_retry_does_not_trust_invalid_state(state, monkeypatch, mode):
    from zor_tee import _local_storage
    a = Ancrage()
    assert a.installer()["nouvelle_installation"]
    original = _local_storage.read_regular
    attempts = []

    def unsafe(path, limit):
        if os.fspath(path) == a.etat_path:
            attempts.append(path)
            if mode == "persistent_swap":
                raise ValueError("file changed or unsafe")
            if mode == "symlink":
                raise ValueError("symlink refused")
            if len(attempts) == 1:
                raise ValueError("file changed or unsafe")
            raw = json.loads(original(path, limit))
            raw["battements"] += 1  # stale signature
            return json.dumps(raw).encode()
        return original(path, limit)

    prior = (state / "terrain_ancrage.json").read_bytes()
    monkeypatch.setattr(_local_storage, "read_regular", unsafe)
    assert Ancrage().battement()["battement"] == "silencieux"
    assert len(attempts) == {"persistent_swap": 4, "symlink": 1, "tampered_after_swap": 2}[mode]
    assert (state / "terrain_ancrage.json").read_bytes() == prior
