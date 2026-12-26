"""Local append-only decision journal, separate from rewards and attestations.

A hash chain detects corruption; secret-backed MACs authenticate it locally.
Detecting rollback across process restarts additionally requires a checkpoint
retained outside the journal by the operator. Never store secrets in decisions.
Use a trusted local directory (not an attacker-writable shared path).
"""
from __future__ import annotations
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
from threading import RLock
from typing import Dict, Optional, Tuple, Union

from .policy_anchor import policy_sha256
from ._local_storage import checked_path, exclusive_lock, regular_fd, sync_parent

_GENESIS_HASH = "0" * 64
_MIN_SECRET_BYTES = 16
_MAX_LINE = 256 * 1024
_MAX_JOURNAL = 64 * 1024 * 1024
_ENTRY_DOMAIN = b"zor-tee/guardian-journal/entry/v1\0"
_CHECKPOINT_DOMAIN = b"zor-tee/guardian-journal/checkpoint/v1\0"


def _canonical(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def _pairs(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate JSON key")
        result[k] = v
    return result


def _constant(_):
    raise ValueError("nonfinite JSON number")


def _read(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_constant)


def _hex(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


class GuardianJournal:
    """Bounded local journal; cooperating processes serialize verify + append."""

    def __init__(self, path: Union[str, Path], *, secret: Optional[bytes] = None,
                 strict: bool = False, checkpoint: Optional[Dict[str, object]] = None):
        if secret is not None and (not isinstance(secret, (bytes, bytearray)) or len(secret) < _MIN_SECRET_BYTES):
            raise ValueError("secret must be bytes of at least 16 bytes")
        if type(strict) is not bool or (strict and secret is None):
            raise ValueError("external secret required in strict mode")
        self.path = checked_path(path)
        self._secret = bytes(secret) if secret is not None else None
        self._lock = RLock()
        self._last_seq = 0
        self._tip_hash = _GENESIS_HASH
        self._last_record = None
        ok, why = self.verify(checkpoint)
        if not ok:
            raise ValueError(f"guardian journal integrity failure: {why}")

    @contextmanager
    def _file_lock(self):
        checked_path(self.path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with exclusive_lock(self.path.with_name(self.path.name + ".lock")):
            checked_path(self.path)
            yield

    def _sign(self, domain, value):
        if self._secret is None:
            raise ValueError("missing secret")
        return hmac.new(self._secret, domain + value, hashlib.sha256).hexdigest()

    def _scan(self, checkpoint=None):
        # The in-memory high-water point cannot be silently reset, even if
        # an older (otherwise valid) external checkpoint is supplied.
        anchors = [(self._last_seq, self._tip_hash)]
        if checkpoint is not None:
            keys = {"last_seq", "tip_hash", "policy_sha256"}
            if self._secret is not None:
                keys.add("mac")
            if type(checkpoint) is not dict or set(checkpoint) != keys:
                return False, "malformed checkpoint"
            cp = {k: v for k, v in checkpoint.items() if k != "mac"}
            if (type(cp["last_seq"]) is not int or cp["last_seq"] < 0
                    or not _hex(cp["tip_hash"]) or not _hex(cp["policy_sha256"])):
                return False, "malformed checkpoint"
            if self._secret is not None:
                mac = checkpoint["mac"]
                if not _hex(mac) or not hmac.compare_digest(mac, self._sign(_CHECKPOINT_DOMAIN, _canonical(cp))):
                    return False, "checkpoint mac mismatch"
            anchors.append((cp["last_seq"], cp["tip_hash"]))
        prev, seq, last_record = _GENESIS_HASH, 0, None
        for n, tip in anchors:
            if n == 0 and tip != prev:
                return False, "checkpoint rollback mismatch"
        checked_path(self.path)
        if self.path.exists():
            with os.fdopen(regular_fd(self.path, os.O_RDONLY), "rb") as fh:
                if os.fstat(fh.fileno()).st_size > _MAX_JOURNAL:
                    return False, "journal too large"
                while True:
                    raw = fh.readline(_MAX_LINE + 1)
                    if not raw:
                        break
                    if len(raw) > _MAX_LINE or not raw.endswith(b"\n"):
                        return False, "invalid journal record size or incomplete write"
                    rec = _read(raw)
                    keys = {"seq", "ts", "guardian", "policy_sha256", "decision", "prev_hash", "entry_hash"}
                    if self._secret is not None:
                        keys.add("mac")
                    if (type(rec) is not dict or set(rec) != keys or type(rec["seq"]) is not int
                            or rec["seq"] != seq + 1 or rec["prev_hash"] != prev
                            or type(rec["ts"]) is not str or not 1 <= len(rec["ts"]) <= 64
                            or type(rec["guardian"]) is not str or not 1 <= len(rec["guardian"]) <= 64
                            or type(rec["decision"]) is not dict or not _hex(rec["policy_sha256"])
                            or not _hex(rec["entry_hash"])):
                        return False, "invalid record or chain"
                    entry_hash = rec["entry_hash"]
                    body = {k: v for k, v in rec.items() if k not in ("entry_hash", "mac")}
                    if not hmac.compare_digest(hashlib.sha256(_canonical(body)).hexdigest(), entry_hash):
                        return False, "entry hash mismatch"
                    if self._secret is not None:
                        mac = rec["mac"]
                        if not _hex(mac) or not hmac.compare_digest(mac, self._sign(_ENTRY_DOMAIN, entry_hash.encode("ascii"))):
                            return False, "entry mac mismatch"
                    seq, prev, last_record = seq + 1, entry_hash, rec
                    if any(n == seq and tip != prev for n, tip in anchors):
                        return False, "checkpoint rollback mismatch"
        if any(n > seq for n, _ in anchors):
            return False, "checkpoint rollback mismatch"
        self._last_seq, self._tip_hash, self._last_record = seq, prev, last_record
        return True, "ok"

    def verify(self, checkpoint: Optional[Dict[str, object]] = None) -> Tuple[bool, str]:
        """Check chain and external checkpoint, without lowering high-water mark."""
        with self._lock:
            try:
                with self._file_lock():
                    return self._scan(checkpoint)
            except (OSError, ValueError, TypeError, RecursionError, OverflowError):
                return False, "journal unavailable or malformed"

    def append(self, guardian: str, decision: Dict[str, object], *,
               expected_policy_sha256: Optional[str] = None,
               expected_checkpoint: Optional[Dict[str, object]] = None,
               with_checkpoint: bool = False) -> Dict[str, object]:
        """Append under lock, optionally requiring the exact tip and policy.
        
        with_checkpoint returns the checkpoint of this entry before releasing
        the writer lock, avoiding a checkpoint from a different writer.
        """
        if type(guardian) is not str or not 1 <= len(guardian) <= 64 or type(decision) is not dict:
            raise ValueError("invalid guardian or decision")
        if (expected_policy_sha256 is not None and not _hex(expected_policy_sha256)) or type(with_checkpoint) is not bool:
            raise ValueError("invalid expected policy or checkpoint option")
        payload = _canonical(decision)
        if len(payload) > _MAX_LINE // 2:
            raise ValueError("decision too large")
        safe_decision = _read(payload)
        with self._lock, self._file_lock():
            ok, why = self._scan(expected_checkpoint)
            if not ok:
                raise ValueError(f"guardian journal integrity failure: {why}")
            if expected_checkpoint is not None and (expected_checkpoint["last_seq"] != self._last_seq
                                                     or expected_checkpoint["tip_hash"] != self._tip_hash):
                raise ValueError("journal tip changed")
            policy = policy_sha256()
            if expected_policy_sha256 is not None and not hmac.compare_digest(policy, expected_policy_sha256):
                raise ValueError("policy changed before journal append")
            seq = self._last_seq + 1
            body = {
                "seq": seq, "ts": datetime.now(timezone.utc).isoformat(),
                "guardian": guardian, "policy_sha256": policy,
                "decision": safe_decision, "prev_hash": self._tip_hash,
            }
            entry_hash = hashlib.sha256(_canonical(body)).hexdigest()
            rec = {**body, "entry_hash": entry_hash}
            if self._secret is not None:
                rec["mac"] = self._sign(_ENTRY_DOMAIN, entry_hash.encode("ascii"))
            line = _canonical(rec) + b"\n"
            created = not self.path.exists()
            size = 0 if created else self.path.stat().st_size
            if len(line) > _MAX_LINE or size + len(line) > _MAX_JOURNAL:
                raise ValueError("journal size limit")
            fd = regular_fd(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT)
            with os.fdopen(fd, "ab") as fh:
                fh.write(line)
                fh.flush()
                os.fsync(fh.fileno())
            if created:
                sync_parent(self.path)
            self._last_seq, self._tip_hash, self._last_record = seq, entry_hash, rec
            if with_checkpoint:
                cp = {"last_seq": seq, "tip_hash": entry_hash, "policy_sha256": policy}
                if self._secret is not None:
                    cp["mac"] = self._sign(_CHECKPOINT_DOMAIN, _canonical(cp))
                return {**rec, "checkpoint": cp}
            return rec

    @contextmanager
    def locked_snapshot(self, checkpoint=None):
        """Yield a detached checkpoint and tail from one verified read.

        Optional checkpoint is a lower bound. Compare head and sequence
        explicitly when the operation needs an exact position. Do not
        call other journal methods while holding this nonrecursive file lock.
        """
        with self._lock, self._file_lock():
            ok, why = self._scan(checkpoint)
            if not ok:
                raise ValueError(f"guardian journal integrity failure: {why}")
            cp = {"last_seq": self._last_seq, "tip_hash": self._tip_hash,
                  "policy_sha256": policy_sha256()}
            if self._secret is not None:
                cp["mac"] = self._sign(_CHECKPOINT_DOMAIN, _canonical(cp))
            tail = _read(_canonical(self._last_record)) if self._last_record is not None else None
            yield cp, tail

    def export_checkpoint(self) -> Dict[str, object]:
        """Return a verified tip; retain it externally to detect rollback."""
        with self.locked_snapshot() as (cp, _):
            return cp

    def verified_tail(self):
        """Return a detached verified final record (or None for genesis)."""
        with self._lock, self._file_lock():
            ok, why = self._scan()
            if not ok:
                raise ValueError(f"guardian journal integrity failure: {why}")
            return _read(_canonical(self._last_record)) if self._last_record is not None else None
