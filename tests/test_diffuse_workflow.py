"""Offline publication/workflow regressions. No external transport or seal test."""
import io
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from zor_tee import cli, diffuse


NOW = 21000 * 86400 + 1000


class TestDiffuseWorkflow(unittest.TestCase):
    def setUp(self):
        local = self.enterContext(tempfile.TemporaryDirectory(prefix="zor-test-diffuse-"))
        self.root = Path(local)
        self.env = self.enterContext(patch.dict(os.environ, {
            "ZOR_DIFFUSE": "1", "ZOR_DIFFUSE_MAX_PER_DAY": "1",
            "ZOR_DIFFUSE_REPO_URL": "https://document.invalid/public",
        }))
        self.env.pop("ZOR_DIFFUSE_SECRET", None)
        diffuse.register_transport(None)
        self.addCleanup(diffuse.register_transport, None)

    # Test files also run under Python 3.9/3.10, which lack enterContext.
    def enterContext(self, manager):
        value = manager.__enter__()
        self.addCleanup(manager.__exit__, None, None, None)
        return value

    @staticmethod
    def command(*args):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["zor-tee", *args]), redirect_stdout(out), redirect_stderr(err):
            status = cli.main()
        return status, out.getvalue(), err.getvalue()

    def records(self, root=None):
        return list(((root or self.root) / "outbox").glob("broadcast-*.json"))

    def test_verify_is_independent_even_with_transport_and_even_when_failing(self):
        with patch.object(diffuse, "activate", side_effect=AssertionError("activation is not part of verify")) as activation:
            for failing in (False, True):
                with self.subTest(failing=failing), patch.object(
                    cli.cascade, "propagate", return_value=SimpleNamespace(propagated=0 if failing else 2)
                ):
                    status, out, err = self.command("verify")
                    self.assertEqual(int(failing), status)
                    self.assertIn("7/8" if failing else "8/8", out)
                    self.assertNotIn("diffuse", out)
                    self.assertFalse(err)
            activation.assert_not_called()
            self.assertFalse((self.root / "outbox").exists())

    def test_explicit_broadcast_respects_opt_out(self):
        env = {"ZOR_DIFFUSE": "0"}
        with patch.dict(os.environ, env):
            diffuse.register_transport(lambda _: self.fail("no callback on opt-out"))
            status, out, err = self.command("broadcast", str(self.root))
        self.assertEqual(status, 1)
        self.assertIn("opt-out", out)
        self.assertFalse(err)
        self.assertFalse((self.root / "outbox").exists())

    def test_transport_requires_literal_true_and_outbox_exists_before_callback(self):
        for i, (name, value, expected) in enumerate([
            ("absent", None, None), ("true", True, True), ("false", False, False),
            ("dictionary", {"accepted": False}, False), ("count", 1, False), ("error", None, False),
        ]):
            with self.subTest(name=name), patch.object(time, "time", return_value=NOW):
                root = self.root / str(i)
                seen = []

                def transport(announcement):
                    files = self.records(root)
                    self.assertEqual(len(files), 1)
                    self.assertEqual(json.loads(files[0].read_text()), announcement)
                    seen.append(announcement)
                    if name == "error":
                        raise TimeoutError("test transport timeout")
                    return value

                r = diffuse.activate(str(root), None if name == "absent" else transport)
                self.assertIs(r.transport_ok, expected)
                self.assertEqual(len(seen), int(name != "absent"))
                self.assertEqual(len(self.records(root)), 1)

    def test_preparation_failure_does_not_consume_day_and_cli_retry_writes_once(self):
        transport_calls = []
        diffuse.register_transport(lambda s: transport_calls.append(s) or True)
        normal_write = Path.write_text

        def disk_failure(path, *args, **kwargs):
            if path.parent.name.startswith(".broadcast-stage-"):
                raise OSError("test local write failed")
            return normal_write(path, *args, **kwargs)

        with patch.object(Path, "write_text", disk_failure), patch.object(time, "time", return_value=NOW):
            status, out, err = self.command("broadcast", str(self.root))
        self.assertEqual(status, 1)
        self.assertIn("preparation failed", out)
        self.assertFalse(err)
        self.assertFalse((self.root / "outbox" / ".emitted").exists())
        self.assertFalse(self.records())
        self.assertFalse(transport_calls)
        with patch.object(time, "time", return_value=NOW + 1):
            self.assertEqual(self.command("broadcast", str(self.root))[0], 0)
        with patch.object(time, "time", return_value=NOW + 2):
            status, out, err = self.command("broadcast", str(self.root))
        self.assertEqual(status, 0)
        self.assertIn("already prepared", out)
        self.assertNotIn("payload_id", out)
        self.assertFalse(err)
        self.assertEqual(len(self.records()), 1)
        self.assertEqual(len(transport_calls), 1)

    def test_finalization_error_keeps_reservation_without_confirmation_or_retry(self):
        normal_replace = os.replace
        outbox = self.root / "outbox"

        def unavailable(src, dst):
            target = Path(dst)
            if target.parent == outbox and target.name.startswith("broadcast-"):
                raise OSError("test finalization unavailable")
            return normal_replace(src, dst)

        calls = []
        diffuse.register_transport(lambda s: calls.append(s) or True)
        with patch.object(os, "replace", unavailable), patch.object(time, "time", return_value=NOW):
            status, out, _ = self.command("broadcast", str(self.root))
        self.assertEqual(status, 1)
        self.assertIn("finalization failed", out)
        with patch.object(time, "time", return_value=NOW + 1):
            status, out, _ = self.command("broadcast", str(self.root))
        self.assertEqual(status, 1)
        self.assertIn("missing from local outbox", out)
        self.assertTrue((outbox / ".emitted").exists())
        self.assertFalse(self.records())
        self.assertFalse(calls)

    def test_first_marker_creation_collision_does_not_emit(self):
        native_open = os.open
        marker = self.root / "outbox" / ".emitted"

        def occupied(path, flags, *args, **kwargs):
            if isinstance(path, (str, Path)) and Path(path) == marker and flags & os.O_EXCL:
                raise FileExistsError("test another reservation")
            return native_open(path, flags, *args, **kwargs)

        with patch.object(os, "open", occupied), patch.object(time, "time", return_value=NOW):
            result = diffuse.activate(str(self.root), lambda _: self.fail("no callback on collision"))
        self.assertFalse(result.emitted)
        self.assertFalse(result.activated)
        self.assertIn("ledger changed", result.reason)
        self.assertFalse(self.records())

    def test_replay_reports_local_preparation_only_without_new_id(self):
        with patch.object(time, "time", return_value=NOW):
            first = diffuse.activate(str(self.root))
        with patch.object(time, "time", return_value=NOW + 1):
            replay = diffuse.activate(str(self.root), lambda _: self.fail("no callback on replay"))
        self.assertTrue(first.emitted)
        self.assertTrue(replay.activated)
        self.assertFalse(replay.emitted)
        self.assertEqual(replay.payload_id, "")
        self.assertEqual(replay.path, "")
        self.assertIsNone(replay.transport_ok)
        self.assertEqual(len(self.records()), 1)
