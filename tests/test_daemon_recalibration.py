"""Scheduler tests with a deterministic clock, not a throughput benchmark."""
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from zor_tee import terrain
from test_terrain_credit_admission import Q, ANSWER, config


class Clock:
    def __init__(self, daemon, max_cycles, monkeypatch):
        self.now = 1.0
        self.finished = False
        self.daemon = daemon
        self.max_cycles = max_cycles
        regular_time = terrain.time
        class Proxy:
            def monotonic(self_):
                return self.now

            def __getattr__(self_, name):
                return getattr(regular_time, name)
        monkeypatch.setattr(terrain, "time", Proxy())
        daemon._stop = self

    def wait(self, delay):
        self.now += delay
        if self.daemon.cycles == self.max_cycles:
            self.set()
        return self.finished

    def set(self):
        self.finished = True

    def is_set(self):
        return self.finished


@pytest.mark.parametrize(("limit", "expected", "attempts", "deferred"), [
    (None, [0], 0, 5),
    (2, [0, 3, 4, 4, 4, 5, 5, 5], 1, 2),
])
def test_recovery_from_stale_estimate_only_when_opted_in(monkeypatch, limit, expected,
                                                      attempts, deferred):
    started = []
    def exercise():
        started.append(daemon.cycles)
        clock.now += 0.250 if len(started) == 1 else 0.030
        return SimpleNamespace(erreur_technique="")
    fake = SimpleNamespace(une_manche=exercise, _verifier_autorisation=lambda: None,
                           ledger=SimpleNamespace(checkpoint=lambda: None),
                           _ancrage_autorise=None, _ancrage_transaction=nullcontext,
                           solde=lambda: {})
    daemon = terrain.TerrainDaemon(fake, recalibrate_after_cycles=limit)
    daemon.max_ms, daemon.rounds = 200, 3
    clock = Clock(daemon, 6, monkeypatch)
    daemon._boucle()
    assert started == expected
    status = daemon.status()
    assert (status["cycles"], status["completed_rounds"], status["recalibration_attempts"],
            status["deferred_cycles"]) == (6, len(expected), attempts, deferred)


@pytest.mark.parametrize("failure", ["slow", "technical"])
def test_recalibration_stays_spaced_even_when_retry_cannot_help(monkeypatch, failure):
    started = []
    def exercise():
        started.append(daemon.cycles)
        clock.now += 0.250
        return SimpleNamespace(erreur_technique="incident" if failure == "technical"
                               and len(started) == 2 else "")
    fake = SimpleNamespace(une_manche=exercise, _verifier_autorisation=lambda: None,
                           ledger=SimpleNamespace(checkpoint=lambda: None),
                           _ancrage_autorise=None, _ancrage_transaction=nullcontext)
    daemon = terrain.TerrainDaemon(fake, recalibrate_after_cycles=2)
    daemon.max_ms, daemon.rounds = 200, 3
    clock = Clock(daemon, 7, monkeypatch)
    daemon._boucle()
    assert started == [0, 3, 6]
    assert daemon.recalibration_attempts == 2
    assert daemon.completed_rounds == (3 if failure == "slow" else 2)
    assert daemon.deferred_cycles == 4


@pytest.mark.parametrize("covered", [True, False])
def test_real_native_guard_credit_and_replay_still_apply_on_recalibration(tmp_path, monkeypatch,
                                                                        covered):
    events, turns = [], []
    native = terrain.Terrain(credit_review=config(events, scope=covered), secret="fixture-only",
                             data_dir=tmp_path)
    original = native.une_manche
    def complete():
        clock.now += 0.250 if not turns else 0.030
        out = original(question=Q, reponse_forcee=ANSWER)
        turns.append(out)
        return out
    native.une_manche = complete
    daemon = terrain.TerrainDaemon(native, recalibrate_after_cycles=2)
    daemon.max_ms, daemon.rounds = 200, 1
    clock = Clock(daemon, 5, monkeypatch)
    daemon._boucle()
    assert daemon.completed_rounds == len(turns) == 3
    assert daemon.recalibration_attempts == 1 and daemon.deferred_cycles == 2
    assert events == ["resolve", "judge", "coverage"] * 3
    assert all(x.credit_status == ("verified" if covered else "coverage_unconfirmed")
               for x in turns)
    assert [x.hasanat for x in turns] == ([14, 0, 0] if covered else [0, 0, 0])
    assert native.solde()["hasanat"] == (14 if covered else 0)


@pytest.mark.parametrize("invalid", [0, 1, False, 2.0, "2"])
def test_recalibration_needs_an_explicit_integer_cooldown(invalid):
    with pytest.raises(ValueError, match="recalibrate_after_cycles"):
        terrain.TerrainDaemon(None, recalibrate_after_cycles=invalid)


def test_recalibration_cannot_run_after_authorization_is_revoked(monkeypatch):
    starts = []
    def check():
        if daemon.cycles >= 3:
            raise terrain.TerrainError("fixture consent withdrawn")
    def work():
        starts.append(daemon.cycles)
        clock.now += 0.25
        return SimpleNamespace(erreur_technique="")
    fake = SimpleNamespace(une_manche=work, _verifier_autorisation=check,
                           ledger=SimpleNamespace(checkpoint=lambda: pytest.fail("revoked")),
                           _ancrage_autorise=None, _ancrage_transaction=nullcontext)
    daemon = terrain.TerrainDaemon(fake, recalibrate_after_cycles=2)
    daemon.max_ms = 200
    clock = Clock(daemon, 8, monkeypatch)
    daemon._boucle()
    assert starts == [0] and daemon.recalibration_attempts == 0
    assert daemon.completed_rounds == 1 and daemon._stop.is_set()


def test_worker_does_not_start_round_when_authorization_spent_remaining_budget(monkeypatch):
    def check():
        clock.now += 0.250
    fake = SimpleNamespace(une_manche=lambda: pytest.fail("budget expired"),
                           _verifier_autorisation=check,
                           ledger=SimpleNamespace(checkpoint=lambda: None),
                           _ancrage_autorise=None, _ancrage_transaction=nullcontext)
    daemon = terrain.TerrainDaemon(fake, recalibrate_after_cycles=2)
    daemon.max_ms = 200
    clock = Clock(daemon, 1, monkeypatch)
    daemon._boucle()
    assert daemon.completed_rounds == daemon.recalibration_attempts == 0


@pytest.mark.parametrize(("limit", "expected", "attempts", "deferred"), [
    (None, [0], 0, 5),
    (2, [0, 3, 4, 4, 5, 5], 1, 2),
])
def test_slow_authorization_uses_the_same_recalibration_rule(
        monkeypatch, limit, expected, attempts, deferred):
    started = []

    def check():
        clock.now += 0.060

    def exercise():
        started.append(daemon.cycles)
        clock.now += 0.160 if len(started) == 1 else 0.030
        return SimpleNamespace(erreur_technique="")

    fake = SimpleNamespace(une_manche=exercise, _verifier_autorisation=check,
                           ledger=SimpleNamespace(checkpoint=lambda: None),
                           _ancrage_autorise=None, _ancrage_transaction=nullcontext,
                           solde=lambda: {})
    daemon = terrain.TerrainDaemon(fake, recalibrate_after_cycles=limit)
    daemon.max_ms, daemon.rounds = 200, 2
    clock = Clock(daemon, 6, monkeypatch)
    daemon._boucle()
    assert started == expected
    status = daemon.status()
    assert (status["cycles"], status["completed_rounds"], status["recalibration_attempts"],
            status["deferred_cycles"]) == (6, len(expected), attempts, deferred)


@pytest.mark.parametrize("interruption", ["expired", "stopped", "revoked"])
def test_post_authorization_recalibration_requires_a_live_authorized_cycle(
        monkeypatch, interruption):
    started = []

    def check():
        if daemon.cycles == 3:
            if interruption == "revoked":
                raise terrain.TerrainError("fixture consent withdrawn")
            if interruption == "stopped":
                daemon._stop.set()
            if interruption == "expired":
                clock.now += 0.200
                return
        clock.now += 0.060

    def exercise():
        started.append(daemon.cycles)
        clock.now += 0.160
        return SimpleNamespace(erreur_technique="")

    fake = SimpleNamespace(une_manche=exercise, _verifier_autorisation=check,
                           ledger=SimpleNamespace(checkpoint=lambda: None),
                           _ancrage_autorise=None, _ancrage_transaction=nullcontext)
    daemon = terrain.TerrainDaemon(fake, recalibrate_after_cycles=2)
    daemon.max_ms, daemon.rounds = 200, 2
    clock = Clock(daemon, 4, monkeypatch)
    daemon._boucle()
    assert started == [0]
    assert daemon.completed_rounds == 1
    assert daemon.deferred_cycles == 2 and daemon.recalibration_attempts == 0
