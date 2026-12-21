"""Opt-in, one-round Terrain runner for a host-managed quiet window.

The host must drain and hold request admission until the supplied context
exits. A snapshot saying traffic happens to be idle is not such a window.
"""
import errno
import os
from dataclasses import dataclass
from typing import Callable, ContextManager, Optional

from zor_tee.terrain import MancheResult, Terrain, TerrainError

try:
    import fcntl
except ImportError:  # This experimental runner has no non-POSIX lock fallback.
    fcntl = None


@dataclass(frozen=True)
class DeferredRound:
    status: str
    result: Optional[MancheResult] = None


def run_deferred_round(
    terrain: Terrain,
    maintenance_window: Callable[[], ContextManager[bool]],
    *,
    question: Optional[str] = None,
) -> DeferredRound:
    """One local owner per registry; no exercise without a held quiet window."""
    if os.environ.get("ZOR_TERRAIN_ENABLED") != "1":
        return DeferredRound("disabled")
    if fcntl is None:
        raise TerrainError("deferred runner: local owner lock unavailable")
    # Sibling of the real ledger, never its transaction lock; do not unlink.
    lock_path = os.path.realpath(terrain.ledger.path) + ".deferred-owner.lock"
    try:
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
    except OSError as exc:
        raise TerrainError("deferred runner: local owner lock unavailable") from exc
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EAGAIN):
                return DeferredRound("owner_busy")
            raise TerrainError("deferred runner: local owner lock unavailable") from exc
        outcome = DeferredRound("technical_error")
        with maintenance_window() as drained:
            if drained is not True:
                return DeferredRound("traffic_deferred")
            terrain.preparer()
            result = terrain.une_manche(question=question)
            outcome = DeferredRound("technical_error" if result.erreur_technique else "completed", result)
        return outcome
    finally:
        os.close(fd)
