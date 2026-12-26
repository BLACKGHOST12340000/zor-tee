"""Verify both independent receipts and the configured temporary directory."""
import secrets
from pathlib import Path
import subprocess
import tempfile

from zor_tee import unified_anchor as ua, universal
from zor_tee.guardian_journal import GuardianJournal


def test_independent_receipts_and_exact_tip(tmp_path):
    key = secrets.token_bytes(32)
    journal_key = secrets.token_bytes(32)
    p = tmp_path / "anchor.json"
    j = tmp_path / "events.jsonl"
    log = GuardianJournal(j, secret=journal_key, strict=True)
    cp = log.append("test", {"position":1}, with_checkpoint=True)["checkpoint"]
    record = ua.write_checkpoint(p, secret=key, journal_head=cp["tip_hash"], journal_seq=cp["last_seq"])
    params = dict(secret=key, journal_secret=journal_key, expected_journal_checkpoint=cp,
                  expected_checkpoint_sha256=record["checkpoint_sha256"])
    assert ua.verify_checkpoint(p, secret=key)[1]["journal_binding_authenticated"] is False
    ok, info = ua.verify_journal_checkpoint(p, j, **params)
    assert ok and info["journal_binding_authenticated"] is True and info["journal_seq"] == 1
    for field, wrong in [("expected_checkpoint_sha256",None),("expected_journal_checkpoint",None),
                         ("secret",secrets.token_bytes(32)), ("journal_secret",secrets.token_bytes(32))]:
        failed, info = ua.verify_journal_checkpoint(p, j, **{**params, field:wrong})
        assert not failed and not info["journal_binding_authenticated"]
    newer = log.append("test", {"position":2}, expected_checkpoint=cp, with_checkpoint=True)["checkpoint"]
    assert not ua.verify_journal_checkpoint(p, j, **params)[0]
    assert not ua.verify_journal_checkpoint(p, j, **{**params, "expected_journal_checkpoint":newer})[0]
    assert log.export_checkpoint() == newer


def test_verify_cli_uses_configured_temp_directory(tmp_path, monkeypatch):
    root = Path(universal.__file__).resolve().parents[2]
    seen = []
    def inspect(cmd, cwd=None, **kwargs):
        if cwd and Path(cwd).name.startswith("zor-verify-cli-"):
            work = Path(cwd).resolve()
            assert work.is_dir() and work.parent == Path(tempfile.gettempdir()).resolve()
            assert work != root and work != tmp_path.resolve()
            seen.append(work)
        return subprocess.CompletedProcess(cmd, 0, "3 passed", "")
    monkeypatch.setattr(universal.subprocess, "run", inspect)
    universal.run(repo_root=str(root), state_path=str(tmp_path / "state.json"), reset=True)
    assert len(seen) == 1 and not seen[0].exists()
    assert not (root / "outbox").exists()

