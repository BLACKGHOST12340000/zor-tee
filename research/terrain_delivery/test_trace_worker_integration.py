"""Equal-work delivery/restart check with real loopback HTTP and private points."""
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
from multiprocessing import get_context
import os
import sqlite3

from integration import call, delivery_process, fixture
from zor_tee.terrain_exercise_shadow import DeliveryReceipt
from zor_tee.terrain_private_points import PrivatePoints

ACTOR = "tester-a"
TASKS = (("corrected", fixture.FALSE), ("faithful", fixture.OK))


def _request(port, operation, turn, **kw):
    return call(port, "/" + operation, dict(turn=turn, actor=ACTOR, **kw))


def _engine(db, port, seen, *, covered=True):
    def receipt(key):
        raw = _request(port, "receipt", key.turn)["receipt"]
        return DeliveryReceipt(**raw) if raw is not None else None

    def independent(req):
        # A separate deterministic fixture, not a human or external model.
        seen.append((req.turn, req.answer))
        return (req.actor == ACTOR and req.question == fixture.FR
                and req.answer == fixture.OK and req.reviewed_references == (fixture.REF,)
                and req.passages == ((fixture.REF, fixture.P),))

    opts = {} if covered else {"coverage_review": lambda *_: False}
    return fixture.host(db, engine=PrivatePoints, campaign="worker-integration",
                        allowed_actors=(ACTOR,), cap=2, receipt_lookup=receipt,
                        require_independent_credit=True, independent_credit_review=independent,
                        **opts)


def _work(db, port, turn, draft, *, operation, defer=False, covered=True):
    seen = []
    engine = _engine(db, port, seen, covered=covered)
    if operation == "submit":
        assert engine.offer(turn, ACTOR, fixture.SID) and engine.accept(turn, ACTOR)

        def send(final):
            assert _request(port, "queue", turn, text=final)["status"] == "queued"
            if defer:
                return None
            received = call(port, "/body", {"turn": turn, "actor": ACTOR}, raw=True)
            assert _request(port, "observe", turn, text=received.decode())["status"] == "observed"
            return received
        result = engine.submit(turn, ACTOR, fixture.FR, draft, send)
    else:
        assert operation == "recover"
        result = engine.recover(turn, ACTOR)
    return os.getpid(), asdict(result), seen


def _child(conn, db, port, turn, draft, opts):
    try:
        conn.send(_work(db, port, turn, draft, **opts))
    finally:
        conn.close()


def _run_child(db, port, turn, draft="", **opts):
    ctx = get_context("spawn")
    r, w = ctx.Pipe(False)
    p = ctx.Process(target=_child, args=(w, db, port, turn, draft, opts))
    p.start()
    w.close()
    try:
        with closing(r):
            assert r.poll(20), "executor did not return a result"
            value = r.recv()
        p.join(10)
        assert p.exitcode == 0
        return value
    finally:
        if p.is_alive():
            p.terminate()
            p.join(5)


def _rows(db):
    with closing(sqlite3.connect(db)) as c:
        return c.execute("SELECT turn,actor,final_hash,points FROM private_points ORDER BY turn").fetchall()


def test_equal_completed_work_without_weakening_credit_after_executor_restart(tmp_path):
    ctx = get_context("spawn")
    for mode in ("inline", "separate"):
        root = tmp_path / mode
        root.mkdir()
        db = root / "private.sqlite"
        r, w = ctx.Pipe(False)
        delivery = ctx.Process(target=delivery_process, args=(w, root / "receipts.sqlite"))
        delivery.start()
        w.close()
        try:
            with closing(r):
                assert r.poll(10)
                port, service_pid = r.recv()
            coverage_failure = _work(db, port, "uncovered", fixture.OK, operation="submit",
                                     covered=False)
            assert coverage_failure[1]["review_status"] == "coverage_unconfirmed"
            assert coverage_failure[1]["delta"] == 0 and not coverage_failure[2]
            assert _rows(db) == []
            assert (call(port, "/body", {"turn": "uncovered", "actor": ACTOR}, raw=True)
                    != fixture.OK.encode())

            completed = 0
            for turn, draft in TASKS:
                if mode == "inline":
                    _, result, reviewed = _work(db, port, turn, draft, operation="submit")
                    assert result["delta"] == 10
                else:
                    first_pid, result, reviewed = _run_child(db, port, turn, draft,
                                                            operation="submit", defer=True)
                    assert first_pid not in (os.getpid(), service_pid)
                    assert (result["status"], result["delta"]) == ("awaiting_receipt", 0)
                    assert len(_rows(db)) == completed
                    actual = call(port, "/body", {"turn": turn, "actor": ACTOR}, raw=True)
                    assert actual == fixture.OK.encode()
                    assert _request(port, "observe", turn, text=fixture.OK + " ")["status"] == "not_confirmed"
                    idle_pid, rejected, calls = _run_child(db, port, turn, operation="recover")
                    assert not calls and rejected["delta"] == 0
                    assert rejected["status"] == "receipt_unconfirmed" and idle_pid != first_pid
                    assert _request(port, "observe", turn, text=actual.decode())["status"] == "observed"
                    resumed_pid, resumed, calls = _run_child(db, port, turn, operation="recover")
                    assert resumed_pid not in {first_pid, idle_pid, os.getpid(), service_pid}
                    assert not calls and (resumed["status"], resumed["delta"]) == ("recovered_credit", 10)

                assert result["action"] == ("corrected" if turn == "corrected" else "kept")
                assert reviewed == [(turn, fixture.OK)]
                assert _request(port, "audit", turn) == {
                    "body_present": True, "http_reads": 1, "has_receipt": True,
                }
                _, replay, calls = _run_child(db, port, turn, operation="recover")
                assert not calls and (replay["status"], replay["delta"]) == ("already_finalized", 0)
                completed += 1

            digest = sha256(fixture.OK.encode()).hexdigest()
            assert completed == 2
            assert _rows(db) == [(turn, ACTOR, digest, 10)
                                 for turn, _ in TASKS]
            assert _engine(db, port, []).balance_snapshot(ACTOR) == 20
        finally:
            delivery.terminate()
            delivery.join(5)
            assert not delivery.is_alive()
