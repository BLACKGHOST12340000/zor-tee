"""The display counter is a committed read, not a write-side decision."""
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Event

import pytest

import test_terrain_exercise_shadow as fixture
from zor_tee.terrain_private_points import PrivatePoints


A, B = 'tester-a', 'tester-b'


def make_host(path, campaign='snapshot-test'):
    return fixture.host(path, engine=PrivatePoints, campaign=campaign,
                        allowed_actors=(A, B), cap=2)


def enroll(host, actor, turn):
    assert host.offer(turn, actor, fixture.SID)
    assert host.accept(turn, actor)


def submit(host, actor, turn):
    return host.submit(turn, actor, fixture.FR, fixture.OK, fixture.memory_transport)


def test_snapshot_matches_balance_and_actor_campaign_isolated(tmp_path):
    db = tmp_path / 'pilot #%.sqlite'
    host = make_host(db)
    other_campaign = make_host(tmp_path / 'other.sqlite', 'other-campaign')
    assert host.balance_snapshot(A) == host.balance(A) == 0
    enroll(host, A, 'first')
    assert submit(host, A, 'first').delta == 10
    assert host.balance_snapshot(A) == host.balance(A) == 10
    assert host.balance_snapshot(B) == host.balance(B) == 0
    assert other_campaign.balance_snapshot(A) == 0
    with pytest.raises(ValueError, match='not enrolled'):
        host.balance_snapshot('stranger')
    assert host.withdraw(A)
    assert host.balance_snapshot(A) == host.balance(A) == 10

    # Stale object must not read against a database whose campaign changed.
    with closing(sqlite3.connect(db)) as c, c:
        c.execute("UPDATE private_campaign SET id='other-campaign'")
    with pytest.raises(ValueError, match='campaign unavailable'):
        host.balance_snapshot(A)


def test_snapshot_does_not_recreate_an_unavailable_database(tmp_path):
    db = tmp_path / 'pilot.sqlite'
    host = make_host(db)
    db.unlink()
    with pytest.raises(sqlite3.OperationalError):
        host.balance_snapshot(A)
    assert not db.exists()


def test_snapshot_reads_previous_commit_before_normal_credit_releases_writer(tmp_path, monkeypatch):
    host = make_host(tmp_path / 'pilot.sqlite')
    enroll(host, A, 'first')
    assert submit(host, A, 'first').delta == 10
    enroll(host, A, 'second')

    inserted, release = Event(), Event()
    post_credit = host._post_credit

    def hold_real_credit(connection, key, status, now):
        outcome = post_credit(connection, key, status, now)
        if key.turn != 'second':
            return outcome
        assert outcome[1] == 10 and connection.in_transaction
        assert connection.execute('SELECT sum(points) FROM private_points WHERE actor=?',
                                  (A,)).fetchone() == (20,)
        inserted.set()
        assert release.wait(10)
        return outcome

    monkeypatch.setattr(host, '_post_credit', hold_real_credit)
    with ThreadPoolExecutor(max_workers=2) as pool:
        writer = pool.submit(submit, host, A, 'second')
        try:
            assert inserted.wait(5)
            read = pool.submit(host.balance_snapshot, A)
            assert read.result(timeout=5) == 10
            assert not release.is_set() and not writer.done()
        finally:
            release.set()
        assert writer.result(timeout=5).delta == 10

    assert host.balance_snapshot(A) == host.balance(A) == 20
    assert host.balance_snapshot(B) == 0
    assert submit(host, A, 'second').delta == 0
    enroll(host, A, 'over-quota')
    assert submit(host, A, 'over-quota').delta == 0
    assert host.balance_snapshot(A) == 20
