"""Local deferred worker integration, with native credit records and no network."""
from contextlib import contextmanager
from multiprocessing import get_context
from pathlib import Path
import sys

import pytest

from deferred_worker import fcntl, run_deferred_round
from zor_tee.terrain import Terrain, TerrainFenetre

# Reuse the exact independent documentary-review fixture used by native Terrain.
def _credit_fixture():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
    try:
        import test_terrain_credit_admission
        return test_terrain_credit_admission
    finally:
        sys.path.pop(0)


fixture = _credit_fixture()
ANSWER, Q, config = fixture.ANSWER, fixture.Q, fixture.config

SECRET = "deferred-worker-integration-fixture-only-14082026"
pytestmark = pytest.mark.skipif(fcntl is None, reason="local POSIX owner lock required")


@pytest.fixture(autouse=True)
def configuration(monkeypatch):
    monkeypatch.setenv("ZOR_TERRAIN_ENABLED", "1")
    monkeypatch.setenv("ZOR_TERRAIN_STRICT", "1")
    monkeypatch.setenv("ZOR_DIFFUSE", "0")


def test_serving_path_skips_synthetic_round_and_busy_window_defers(tmp_path):
    events = []
    store = Terrain(cognitif=lambda q: events.append(("exercise", q)),
                    data_dir=tmp_path, secret=SECRET)
    window = TerrainFenetre(terrain=store, synthetic_inline=False)
    before = store.solde()
    window.avant_tour()
    window.apres_reponse("Quelle météo demain ?", "Il fera beau.")
    assert not events

    @contextmanager
    def serving():
        events.append("window_busy")
        yield False

    out = run_deferred_round(store, serving, question=Q)
    assert out.status == "traffic_deferred" and out.result is None
    assert events == ["window_busy"] and store.solde() == before
    assert not Path(store.ledger.path).exists()


def test_disabled_does_not_enter_the_window_or_create_lock(tmp_path, monkeypatch):
    monkeypatch.delenv("ZOR_TERRAIN_ENABLED")
    store = Terrain(data_dir=tmp_path, secret=SECRET)
    assert run_deferred_round(store, lambda: pytest.fail("window touched")).status == "disabled"
    assert not list(tmp_path.glob("*.deferred-owner.lock"))


def _worker(path, pipe, release):
    events = []

    def model(q):
        assert q == Q
        pipe.send(("model_started", q))
        if release is not None:
            assert release.wait(10)
        return ANSWER

    @contextmanager
    def maintenance():
        pipe.send(("window_reserved", True))
        try:
            yield True
        finally:
            pipe.send(("window_released", True))

    terrain = Terrain(cognitif=model, credit_review=config(events), data_dir=path, secret=SECRET)
    outcome = run_deferred_round(terrain, maintenance, question=Q)
    result = outcome.result
    pipe.send(("outcome", outcome.status, result.hasanat if result else 0, events))
    pipe.close()


def test_one_owner_across_processes_and_replay_credits_once(tmp_path):
    context = get_context("spawn")
    release = context.Event()
    processes = []

    def begin(block=None):
        receiver, sender = context.Pipe(duplex=False)
        process = context.Process(target=_worker, args=(str(tmp_path), sender, block))
        process.start()
        sender.close()
        processes.append((process, receiver))
        return process, receiver

    def recv(pipe):
        assert pipe.poll(10), "runner did not report"
        return pipe.recv()

    def finish(process):
        process.join(10)
        assert process.exitcode == 0

    try:
        first, a = begin(release)
        assert recv(a) == ("window_reserved", True)
        assert recv(a) == ("model_started", Q)
        second, b = begin()
        assert recv(b) == ("outcome", "owner_busy", 0, [])
        finish(second)
        assert first.is_alive()
        release.set()
        assert recv(a) == ("window_released", True)
        assert recv(a) == ("outcome", "completed", 14, ["resolve", "judge", "coverage"])
        finish(first)

        third, c = begin()
        assert recv(c) == ("window_reserved", True)
        assert recv(c) == ("model_started", Q)
        assert recv(c) == ("window_released", True)
        assert recv(c) == ("outcome", "completed", 0, ["resolve", "judge", "coverage"])
        finish(third)
        final = Terrain(data_dir=tmp_path, secret=SECRET).solde()
        assert final["manches"] == 1 and final["hasanat"] == 14 and final["dhanb"] == 0
    finally:
        release.set()
        for process, receiver in processes:
            if process.is_alive():
                process.terminate()
                process.join(5)
            receiver.close()


def test_owner_released_if_host_window_fails(tmp_path):
    store = Terrain(data_dir=tmp_path, secret=SECRET)

    @contextmanager
    def broken():
        raise RuntimeError("host reservation failed")
        yield False  # pragma: no cover - make this a window context manager

    @contextmanager
    def serving():
        yield False

    with pytest.raises(RuntimeError, match="host reservation failed"):
        run_deferred_round(store, broken, question=Q)
    assert run_deferred_round(store, serving, question=Q).status == "traffic_deferred"
    assert not Path(store.ledger.path).exists()


def test_owner_released_only_after_blocked_process_dies(tmp_path):
    context = get_context("spawn")
    release = context.Event()
    receiver, sender = context.Pipe(duplex=False)
    owner = context.Process(target=_worker, args=(str(tmp_path), sender, release))
    owner.start()
    sender.close()
    terrain = Terrain(data_dir=tmp_path, secret=SECRET)

    @contextmanager
    def serving():
        yield False

    try:
        assert receiver.poll(10) and receiver.recv() == ("window_reserved", True)
        assert receiver.poll(10) and receiver.recv() == ("model_started", Q)
        assert run_deferred_round(terrain, serving, question=Q).status == "owner_busy"
        owner.kill()
        owner.join(10)
        assert owner.exitcode == -9
        assert run_deferred_round(terrain, serving, question=Q).status == "traffic_deferred"
        assert terrain.solde()["manches"] == 0
    finally:
        if owner.is_alive():
            owner.kill()
            owner.join(5)
        receiver.close()
