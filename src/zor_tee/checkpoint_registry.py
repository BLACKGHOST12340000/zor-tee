"""Host-owned monotone checkpoint protocol and SQLite reference adapter.

Only pins and transaction identities are stored, never the local HMAC key,
answers, or models. The external registry must be outside the rollback and
administrative domain of the protected state; a same-host SQLite file is a
reference implementation, *not* protection if both files can be restored.
The host is responsible for authenticated transport, stable store identity,
and durable/monotone deployment. No daemon or network is started here.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import contextmanager
from dataclasses import dataclass, replace
import os
from pathlib import Path
import secrets
import sqlite3
from typing import Optional

from ._local_storage import checked_path, regular_fd, sync_parent

_MAX_SEQUENCE = 2**63 - 2


def _hex(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


class RegistryError(ValueError):
    """Unverified, unavailable, stale, or incompatible external checkpoint."""


@dataclass(frozen=True)
class Checkpoint:
    store_id: str
    binding: str
    sequence: int
    pin: str
    pending_pin: Optional[str] = None
    transaction: Optional[str] = None

    def __post_init__(self):
        if (not all(_hex(x) for x in (self.store_id, self.binding, self.pin))
                or type(self.sequence) is not int or not 0 <= self.sequence <= _MAX_SEQUENCE
                or (self.pending_pin is None) != (self.transaction is None)
                or (self.pending_pin is not None and
                    (not _hex(self.pending_pin) or not _hex(self.transaction)
                     or self.pending_pin == self.pin or self.sequence == _MAX_SEQUENCE))):
            raise RegistryError("invalid checkpoint")

    def proposed(self, pin, transaction):
        if self.pending_pin is not None:
            raise RegistryError("checkpoint already pending")
        return replace(self, pending_pin=pin, transaction=transaction)

    def committed(self):
        if self.pending_pin is None:
            raise RegistryError("checkpoint not pending")
        return Checkpoint(self.store_id, self.binding, self.sequence + 1, self.pending_pin)


class CheckpointRegistry(ABC):
    """Trusted host adapter; each mutation is atomic conditional on exact state.

    Provisioning is explicit and only creates a previously unused identity.
    A prepared point cannot be cancelled, replaced, or reused. An uncertain
    transport response is recovered by reading the current point, never by
    overwriting it with a local snapshot. Implementations must never reset an
    existing ID. No fallback to an unsigned or unanchored store is allowed.
    """
    @abstractmethod
    def read(self, store_id: str) -> Checkpoint: ...

    @abstractmethod
    def provision(self, store_id: str, binding: str, initial_pin: str) -> Checkpoint: ...

    @abstractmethod
    def prepare(self, expected: Checkpoint, new_pin: str) -> Checkpoint: ...

    @abstractmethod
    def finalize(self, pending: Checkpoint) -> Checkpoint: ...


class SQLiteCheckpointRegistry(CheckpointRegistry):
    """Reference CAS backend. Use an independently administered durable volume.

    Opening a lost registry does not recreate it. Explicit create=True
    provisions a new database, and refuses to overwrite an existing one.
    SQLite serializes concurrent prepare/finalize under BEGIN IMMEDIATE.
    Trusted directory and server authentication are host responsibilities.
    """
    def __init__(self, path, *, create=False):
        if type(create) is not bool:
            raise RegistryError("invalid registry creation flag")
        self.path = checked_path(path)
        if create:
            # Explicit creation; never truncate an existing or restored DB.
            try:
                fd = regular_fd(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
                with self._connection(require_schema=False) as db:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("CREATE TABLE checkpoints (store_id TEXT PRIMARY KEY, binding TEXT NOT NULL, sequence INTEGER NOT NULL, pin TEXT NOT NULL, pending_pin TEXT, transaction_id TEXT)")
                    db.execute("PRAGMA user_version=1")
                    db.execute("COMMIT")
                sync_parent(self.path)
            except (OSError, sqlite3.Error, ValueError) as exc:
                raise RegistryError("registry creation failed") from exc
        else:
            with self._connection():
                pass

    @contextmanager
    def _connection(self, *, require_schema=True):
        db = None
        try:
            path = checked_path(self.path)
            # Reject symlinks and special files. SQLite owns its own file
            # locks; this check assumes the external directory is trusted.
            fd = regular_fd(path, os.O_RDONLY)
            os.close(fd)
            for suffix in ("-journal", "-wal", "-shm"):
                checked_path(Path(str(path) + suffix))
            db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True,
                                 timeout=5, isolation_level=None)
            db.execute("PRAGMA synchronous=FULL")
            if require_schema and db.execute("PRAGMA user_version").fetchone() != (1,):
                raise RegistryError("registry schema unavailable")
            yield db
        except RegistryError:
            raise
        except (OSError, sqlite3.Error, ValueError) as exc:
            raise RegistryError("registry unavailable") from exc
        finally:
            if db is not None:
                db.close()  # rollback an incomplete SQL transaction, not a committed pin

    @staticmethod
    def _read(db, store_id):
        if not _hex(store_id):
            raise RegistryError("invalid store identity")
        row = db.execute("SELECT store_id,binding,sequence,pin,pending_pin,transaction_id FROM checkpoints WHERE store_id=?", (store_id,)).fetchone()
        if row is None:
            raise RegistryError("unprovisioned store identity")
        return Checkpoint(*row)

    def read(self, store_id):
        with self._connection() as db:
            return self._read(db, store_id)

    def provision(self, store_id, binding, initial_pin):
        point = Checkpoint(store_id, binding, 0, initial_pin)
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO checkpoints VALUES (?,?,?,?,?,?)", (point.store_id, point.binding, point.sequence, point.pin, None, None))
            db.execute("COMMIT")
        return point

    def prepare(self, expected, new_pin):
        if type(expected) is not Checkpoint:
            raise RegistryError("expected checkpoint required")
        candidate = expected.proposed(new_pin, secrets.token_hex(32))
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if self._read(db, expected.store_id) != expected:
                raise RegistryError("checkpoint compare-and-swap mismatch")
            db.execute("UPDATE checkpoints SET pending_pin=?, transaction_id=? WHERE store_id=?", (candidate.pending_pin, candidate.transaction, candidate.store_id))
            db.execute("COMMIT")
        return candidate

    def finalize(self, pending):
        if type(pending) is not Checkpoint:
            raise RegistryError("pending checkpoint required")
        committed = pending.committed()
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if self._read(db, pending.store_id) != pending:
                raise RegistryError("checkpoint compare-and-swap mismatch")
            db.execute("UPDATE checkpoints SET sequence=?, pin=?, pending_pin=NULL, transaction_id=NULL WHERE store_id=?", (committed.sequence, committed.pin, committed.store_id))
            db.execute("COMMIT")
        return committed
