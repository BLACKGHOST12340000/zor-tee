"""Private single-host points pilot; no production ledger or network listeners."""
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from zor_tee.terrain_exercise_shadow import ExerciseShadow, _key


class PrivatePoints(ExerciseShadow):
    """Exercise pilot with spend-free, persistent points for approved test actors.

    A dedicated, administrator-controlled SQLite file must be used. Balances
    in this file are authoritative only for the private campaign.
    """

    def __init__(self, db, *, campaign, allowed_actors, cap=2, **review):
        if not _key(campaign) or type(cap) is not int or not 1 <= cap <= 100:
            raise ValueError('invalid private campaign')
        actors = frozenset(allowed_actors)
        if not actors or not all(map(_key, actors)):
            raise ValueError('explicit list of private test actors required')
        self._campaign = campaign
        # Legacy workers can only open campaign IDs accepted by _key.
        self._storage_campaign = ('independent-v1!' + campaign
                                  if review.get('require_independent_credit') is True else campaign)
        self._cap = cap
        self._actors = actors
        self.path = Path(db).resolve()
        with super()._tx() as c:
            meta = c.execute("SELECT 1 FROM sqlite_master WHERE name='private_campaign'").fetchone()
            if not meta:
                occupied = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()
                if occupied:
                    raise ValueError('use a dedicated, empty private campaign database')
                c.execute('CREATE TABLE private_campaign (id TEXT PRIMARY KEY, cap INTEGER NOT NULL)')
                c.execute('INSERT INTO private_campaign VALUES (?,?)', (self._storage_campaign,cap))
                c.execute('''CREATE TABLE private_points (
                    turn TEXT PRIMARY KEY, actor TEXT NOT NULL, final_hash TEXT NOT NULL,
                    points INTEGER NOT NULL CHECK(points=10), recorded_ns INTEGER NOT NULL)''')
                c.execute('CREATE INDEX private_points_actor ON private_points(actor)')
                c.execute('''CREATE TABLE private_members (
                    actor TEXT PRIMARY KEY, active INTEGER NOT NULL CHECK(active IN (0,1)))''')
                c.executemany('INSERT INTO private_members VALUES (?,1)', ((a,) for a in sorted(actors)))
            if c.execute('SELECT id,cap FROM private_campaign').fetchall() != [(self._storage_campaign, cap)]:
                raise ValueError('campaign or cap differs from stored configuration')
            try:
                roster = frozenset(a for (a,) in c.execute('SELECT actor FROM private_members'))
            except Exception as exc:
                raise ValueError('older pilot store: use a fresh campaign, do not import old credits') from exc
            if roster != actors:
                raise ValueError('roster differs; change membership via explicit withdrawal, not worker configuration')
        super().__init__(db, **review)

    @contextmanager
    def _tx(self):
        with super()._tx() as c:
            if c.execute('SELECT id,cap FROM private_campaign').fetchall() != [(self._storage_campaign,self._cap)]:
                raise ValueError('private campaign unavailable')
            yield c

    def offer(self, turn, actor, sonde_id, question=None, *, language='fr'):
        return _key(actor) and actor in self._actors and super().offer(
            turn,actor,sonde_id,question,language=language)

    def _can_offer(self,c,actor):
        return c.execute('SELECT active FROM private_members WHERE actor=?',(actor,)).fetchone()==(1,)

    def withdraw(self, actor):
        if not _key(actor) or actor not in self._actors:
            return False
        with self._tx() as c:
            changed=c.execute('UPDATE private_members SET active=0 WHERE actor=? AND active=1',(actor,)).rowcount
            if changed:
                c.execute('''UPDATE shadow_exercise_v2 SET state='revoked'
                    WHERE actor=? AND state IN ('offered','accepted','sending','awaiting_receipt')''',(actor,))
            return changed==1

    def _post_credit(self,c,key,status,now):
        if not self._can_offer(c,key.actor) or c.execute(
            'SELECT count(*) FROM private_points WHERE actor=?',(key.actor,)
        ).fetchone()[0] >= self._cap:
            return 'not_credited',0
        c.execute('INSERT INTO private_points VALUES (?,?,?,10,?)',
                  (key.turn,key.actor,key.final_hash,now))
        return status,10

    def balance(self, actor):
        if not _key(actor) or actor not in self._actors:
            raise ValueError('actor not enrolled in private pilot')
        with self._tx() as c:
            return c.execute('SELECT coalesce(sum(points),0) FROM private_points WHERE actor=?',
                             (actor,)).fetchone()[0]


    def balance_snapshot(self, actor: str) -> int:
        """Read this enrolled actor's committed campaign balance for display."""
        if not _key(actor) or actor not in self._actors:
            raise ValueError('actor not enrolled in private pilot')
        # Use a separate read-only connection and one deferred snapshot, not
        # _tx()'s writer reservation. The metadata and balance must agree.
        uri = f'{self.path.as_uri()}?mode=ro'
        with closing(sqlite3.connect(uri, uri=True, timeout=15)) as c, c:
            c.execute('BEGIN')
            if c.execute('SELECT id,cap FROM private_campaign').fetchall() != [(self._storage_campaign,self._cap)]:
                raise ValueError('private campaign unavailable')
            if c.execute('SELECT 1 FROM private_members WHERE actor=?', (actor,)).fetchone() is None:
                raise ValueError('actor not enrolled in private pilot')
            return c.execute('SELECT coalesce(sum(points),0) FROM private_points WHERE actor=?',
                             (actor,)).fetchone()[0]
