import json
import subprocess

import pytest

from zor_tee import universal


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.DEVNULL)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init")
    (tmp_path / "input.txt").write_text("version 1")
    git(tmp_path, "add", "input.txt")
    git(tmp_path, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-m", "fixture")
    return tmp_path


def mini(command, sid="fixture"):
    from sys import executable
    return [{"id": sid, "kind": "cmd", "cmd":[executable, "-c", command], "timeout": 3}]


@pytest.mark.parametrize("change", ["ids", "command", "revision", "dirty", "opt_out", "semantics", "clause_limit", "char_limit"])
def test_no_old_pass_on_context_change(repo, monkeypatch, change):
    sp = repo / "universal_state.json"
    monkeypatch.setenv("ZOR_DIFFUSE", "0")
    monkeypatch.setenv("ZOR_SEMANTICS", "1")
    monkeypatch.setenv("ZOR_GUARD_MAX_CLAUSES", "2000")
    monkeypatch.setenv("ZOR_GUARD_MAX_CHARS", "100000")
    monkeypatch.setattr(universal, "plan", lambda _, **kwargs: mini("pass"))
    assert universal.run(str(repo))["verdict"] == "PASS"
    assert universal.compact_report(universal.load_state(str(sp)), repo_root=str(repo))["verdict"] == "PASS"
    if change == "ids":
        monkeypatch.setattr(universal, "plan", lambda _, **kwargs: mini("raise SystemExit(2)", "new"))
    elif change == "command":
        monkeypatch.setattr(universal, "plan", lambda _, **kwargs: mini("raise SystemExit(2)"))
    elif change == "revision":
        git(repo, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-m", "new commit")
    elif change == "dirty":
        (repo / "input.txt").write_text("version 2")
    elif change == "semantics":
        monkeypatch.setenv("ZOR_SEMANTICS", "0")
    elif change == "clause_limit":
        monkeypatch.setenv("ZOR_GUARD_MAX_CLAUSES", "100")
    elif change == "char_limit":
        monkeypatch.setenv("ZOR_GUARD_MAX_CHARS", "1000")
    else:
        monkeypatch.setenv("ZOR_DIFFUSE", "1")
    reported = universal.compact_report(universal.load_state(str(sp)), repo_root=str(repo))
    assert (reported["verdict"], reported["steps_done"], reported["context_status"]) == (
        "PARTIAL", 0, "unverified_or_changed")
    rerun = universal.run(str(repo))
    assert rerun["verdict"] == ("FAIL" if change in ("ids","command") else "PASS")


def test_legacy_state_and_no_checkout_never_get_saved_pass(tmp_path, monkeypatch):
    sp = tmp_path / "universal_state.json"
    monkeypatch.setattr(universal, "plan", lambda _, **kwargs: mini("raise SystemExit(2)"))
    sp.write_text(json.dumps({"version": universal._zor_version(), "budget_s":90,
                              "steps":[{"id":"fixture","status":"ok"}]}))
    assert universal.compact_report(universal.load_state(str(sp)), repo_root=str(tmp_path))["verdict"] == "PARTIAL"
    assert universal.run(str(tmp_path))["verdict"] == "FAIL"


@pytest.mark.parametrize("kind", ["seed", "broadcast"])
def test_sys_path_restored_when_stage_fails(tmp_path, monkeypatch, kind):
    import sys
    from zor_tee import seed, diffuse

    def fail(*args, **kwargs):
        raise RuntimeError("simulated fixture failure")

    monkeypatch.setattr(universal, "plan", lambda _, **kwargs: [{"id":kind, "kind":kind, "cmd":[], "timeout":3}])
    monkeypatch.setenv("ZOR_DIFFUSE", "1")
    monkeypatch.setattr(seed, "build", fail)
    monkeypatch.setattr(diffuse, "compose", fail)
    before = list(sys.path)
    assert universal.run(str(tmp_path))["verdict"] == "FAIL"
    assert list(sys.path) == before
