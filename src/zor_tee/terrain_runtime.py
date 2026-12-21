"""Process-local Terrain readiness, without a model, source judge or ledger."""

from dataclasses import dataclass
import os
import threading
import time


@dataclass(frozen=True)
class TerrainPreparation:
    """Elapsed time for this readiness call, not time spent on a turn."""

    elapsed_ms: float
    reused: bool


_ready = False
_lock = threading.Lock()

# Fixed, short startup witnesses only. They are never handed to the learner,
# evidence callbacks, a user interface or the points ledger.
_WITNESSES = (
    ("Quel est le rôle d’une bibliothèque ?",
     "Une bibliothèque met des ouvrages à la disposition des lecteurs."),
    ("ما وظيفة المكتبة؟", "تتيح المكتبة الكتب للقراء."),
    ("À qui s’adresse l’adoration ?", "L’adoration est vouée à Allah seul."),
    ("Qui connaît l’invisible selon le Coran ?",
     "Seul Allah connaît l’invisible. Il serait erroné d’attribuer cette connaissance à des êtres humains."),
)


def _after_fork() -> None:
    # Do not inherit a potentially held lock. A child prepares itself.
    global _ready, _lock
    _ready = False
    _lock = threading.Lock()


if hasattr(os, "register_at_fork"):
    os.register_at_fork(after_in_child=_after_fork)


def prepare_terrain_runtime() -> TerrainPreparation:
    """Prepare local runtime tables once per process before accepting turns.

    This does not authorize any text, cache a review result, activate Terrain
    or Ancrage, or call an independent reviewer. Preparation failure is
    propagated; it is never represented as "ready".
    """
    global _ready
    started = time.perf_counter()
    with _lock:
        reused = _ready
        if not _ready:
            from . import guard, manhaj, tahqiq

            tahqiq._active()
            for question, text in _WITNESSES:
                guard.check(text, question)
                manhaj.reasoning_domain(question)
                tahqiq.match_sonde(question)
            _ready = True
        return TerrainPreparation((time.perf_counter() - started) * 1000, reused)
