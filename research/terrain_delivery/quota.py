"""Per-actor shared quota for a single isolated campaign. Not production accounting.

Both hosts must use the same private SQLite file. Only a trusted host may
close a turn: pass False only after a conclusive no-credit outcome, never
on a timeout, crash, or unknown status. No lease or implicit reset exists.
"""
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path


def _key(s):
    return (type(s) is str and 0 < len(s) <= 160 and s.isascii()
            and all(ch.isalnum() or ch in '._:-' for ch in s))


class Quota:
    def __init__(self,path,cap=2):
        if type(cap) is not int or not 1 <= cap <= 1_000_000:
            raise ValueError('cap must be an integer from 1 to 1,000,000')
        self.path=Path(path).resolve()
        self.cap=cap
        with self._tx() as c:
            c.execute('''CREATE TABLE IF NOT EXISTS shadow_quota_config (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1), cap INTEGER NOT NULL)''')
            c.execute('INSERT OR IGNORE INTO shadow_quota_config VALUES (1,?)',(cap,))
            if c.execute('SELECT cap FROM shadow_quota_config WHERE singleton=1').fetchone() != (cap,):
                raise ValueError('cap differs from the existing campaign')
            c.execute('''CREATE TABLE IF NOT EXISTS shadow_quota_turn (
                turn TEXT PRIMARY KEY NOT NULL, actor TEXT NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('pending','credited','released','denied_quota')))''')
            c.execute('CREATE INDEX IF NOT EXISTS shadow_quota_actor_state ON shadow_quota_turn(actor,state)')
            c.execute('CREATE INDEX IF NOT EXISTS shadow_quota_state_turn ON shadow_quota_turn(state,turn)')

    @contextmanager
    def _tx(self):
        with closing(sqlite3.connect(self.path,timeout=15)) as c, c:
            c.execute('BEGIN IMMEDIATE')
            yield c

    @staticmethod
    def _binding(c,turn):
        return c.execute('SELECT actor,state FROM shadow_quota_turn WHERE turn=?',(turn,)).fetchone()

    def reserve(self,actor,turn):
        if not _key(actor) or not _key(turn):
            raise ValueError('actor and turn must be bounded host IDs')
        with self._tx() as c:
            row=self._binding(c,turn)
            if row is not None:
                return row[1] if row[0]==actor else 'turn_conflict'
            used=c.execute("SELECT COUNT(*) FROM shadow_quota_turn WHERE actor=? AND state IN ('pending','credited')",(actor,)).fetchone()[0]
            state='pending' if used<self.cap else 'denied_quota'
            c.execute('INSERT INTO shadow_quota_turn VALUES (?,?,?)',(turn,actor,state))
            return 'reserved' if state=='pending' else state

    def finish(self,actor,turn,credited):
        if not _key(actor) or not _key(turn):
            raise ValueError('actor and turn must be bounded host IDs')
        if type(credited) is not bool:
            raise ValueError('a definite boolean conclusion is required')
        requested='credited' if credited else 'released'
        with self._tx() as c:
            row=self._binding(c,turn)
            if row is None:
                return 'not_reserved'
            owner,state=row
            if owner!=actor:
                return 'turn_conflict'
            if state=='denied_quota':
                return 'denied_quota'
            if state==requested:
                return state
            if state!='pending':
                return 'finish_conflict'
            c.execute("UPDATE shadow_quota_turn SET state=? WHERE turn=? AND actor=? AND state='pending'",(requested,turn,actor))
            return requested

    def snapshot(self,actor):
        if not _key(actor):
            raise ValueError('actor must be a bounded host ID')
        with closing(sqlite3.connect(self.path,timeout=15)) as c:
            counts=dict(c.execute('SELECT state,COUNT(*) FROM shadow_quota_turn WHERE actor=? GROUP BY state',(actor,)))
        result={k:counts.get(k,0) for k in ('pending','credited','released','denied_quota')}
        used=result['pending']+result['credited']
        return dict(result,cap=self.cap,used=used,remaining=self.cap-used)
