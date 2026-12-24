"""Local state errors must be reported without replacing existing data."""
import json
import subprocess

import pytest

from zor_tee import axiome, universal


@pytest.mark.parametrize(
    "body",
    [
        b'{"axiome":',
        b'\xff',
        b'[]',
        b'{"axiome":"install-v1","core_digest":31,"piliers_digest":"unused"}',
    ],
)
def test_axiome_reports_malformed_state_without_writing(tmp_path, body):
    path = tmp_path / "axiome_install_etat.json"
    path.write_bytes(body)
    report = axiome.verifier_install_etat(data_dir=str(tmp_path))
    assert report == {"installe": False, "reason": "état d'installation invalide"}
    assert path.read_bytes() == body


def test_axiome_non_ascii_signature_does_not_crash(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_HMAC_SECRET", "a" * 40)
    axiome.persist_install_etat(data_dir=str(tmp_path))
    path = tmp_path / "axiome_install_etat.json"
    data = json.loads(path.read_bytes())
    data["sig"] = "é" * 64
    body = json.dumps(data).encode()
    path.write_bytes(body)
    result = axiome.verifier_install_etat(data_dir=str(tmp_path))
    assert not result["installe"] and not result["signature_ok"]
    assert path.read_bytes() == body


def _no_work(*args, **kwargs):
    pytest.fail("no steps should run on unavailable or malformed storage")


def test_universal_reports_missing_parent_without_starting_work(tmp_path, monkeypatch):
    state = tmp_path / "missing" / "resume.json"
    monkeypatch.setattr(universal.subprocess, "run", _no_work)
    result = universal.run(repo_root=str(tmp_path), state_path=str(state))
    assert result["verdict"] == "FAIL"
    assert result["storage_error"] == "state_directory_unavailable"
    assert not state.parent.exists()


@pytest.mark.parametrize("reset", [False, True])
@pytest.mark.parametrize("body", [b'{"steps":', b'[]', b'{"steps":[{}]}'])
def test_universal_preserves_malformed_state_even_with_reset(tmp_path, monkeypatch, reset, body):
    state = tmp_path / "resume.json"
    state.write_bytes(body)
    monkeypatch.setattr(universal.subprocess, "run", _no_work)
    result = universal.run(repo_root=str(tmp_path), state_path=str(state), reset=reset)
    assert result["verdict"] == "FAIL"
    assert result["storage_error"] == "state_invalid"
    assert state.read_bytes() == body
    assert universal.load_state(str(state)) is None


@pytest.mark.parametrize("reset", [False, True])
def test_universal_preserves_last_save_on_replacement_error(tmp_path, monkeypatch, reset):
    state = tmp_path / "resume.json"
    monkeypatch.setattr(universal, "_revision", lambda *_: "1"*40)
    original = {
        "version": universal._zor_version(),
        "budget_s": 90,
        "steps": [{"id": "first", "status": "ok"}],
    }
    mini_plan = [{"id": key, "kind": "cmd", "cmd": [key], "timeout": 1}
                 for key in ("first", "second", "third")]
    original["context"] = universal._context(tmp_path, state, mini_plan)
    initial = json.dumps(original).encode()
    state.write_bytes(initial)
    calls = []

    def complete(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "passed", "")

    def fail_replace(source, dest):
        raise PermissionError("simulated storage refusal")

    monkeypatch.setattr(universal, "plan", lambda budget, **kwargs: mini_plan)
    monkeypatch.setattr(universal.subprocess, "run", complete)
    monkeypatch.setattr(universal.os, "replace", fail_replace)

    result = universal.run(repo_root=str(tmp_path), state_path=str(state), reset=reset)
    assert result["verdict"] == "FAIL"
    assert result["storage_error"] == "state_write_failed"
    assert result["steps_done"] == result["ok"] == 1
    assert calls == [["first" if reset else "second"]]
    assert state.read_bytes() == initial
    assert list(tmp_path.iterdir()) == [state]
