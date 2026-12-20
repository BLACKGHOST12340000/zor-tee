"""Periodic reconciliation of the isolated quota; never sends or awards points."""
import logging
import math
import sqlite3
from contextlib import closing

LOG = logging.getLogger(__name__)
ZERO_TERMINAL = frozenset({'expired','revoked','closed_unconfirmed','delivery_mismatch','not_credited'})
CREDIT_TERMINAL = frozenset({'shadow_credit','recovered_credit'})


class Sweep:
    """Only conclude quota reservations when the authoritative state is terminal."""
    def __init__(self, quota, authority, *, batch_size=64):
        if type(batch_size) is not int or not 1 <= batch_size <= 512:
            raise ValueError('batch_size must be between 1 and 512')
        if authority._lookup is not None:
            raise ValueError('use a recovery instance without a receipt provider')
        self.quota = quota
        self.authority = authority
        self.size = batch_size
        self.after = ''

    def _state(self, actor, turn):
        with closing(sqlite3.connect(self.authority.path, timeout=15)) as conn:
            return conn.execute(
                'SELECT state,delta FROM shadow_exercise_v2 WHERE turn=? AND actor=?',
                (turn,actor),
            ).fetchone()

    def scan(self):
        """Follow bounded pages; failed/unknown reservations retain capacity."""
        with closing(sqlite3.connect(self.quota.path, timeout=15)) as conn:
            candidates=conn.execute(
                "SELECT turn,actor FROM shadow_quota_turn WHERE state='pending' "
                "AND turn>? ORDER BY turn LIMIT ?",(self.after,self.size),
            ).fetchall()
        self.after=candidates[-1][0] if len(candidates)==self.size else ''
        for turn, actor in candidates:
            try:
                # Without a lookup or forced closure the existing authority can
                # persist expiry, but cannot acquire a receipt, award, or send.
                self.authority.recover(turn,actor)
                final=self._state(actor,turn)
                if final is None:
                    continue
                state,delta=final
                if state in ZERO_TERMINAL and delta==0:
                    self.quota.finish(actor,turn,False)
                elif state in CREDIT_TERMINAL and delta==10:
                    self.quota.finish(actor,turn,True)
            except (OSError, sqlite3.Error):
                LOG.warning('Shadow quota reconciliation postponed for an unavailable record')
        return len(candidates)

    def serve(self, stop, *, interval_s=5):
        if (type(interval_s) not in (int,float) or not math.isfinite(interval_s)
                or interval_s <= 0 or interval_s > 3600):
            raise ValueError('interval_s must be positive and at most 3600')
        while not stop.is_set():
            try:
                self.scan()
            except (OSError, sqlite3.Error):
                LOG.warning('Shadow quota reconciliation temporarily unavailable')
            if stop.wait(interval_s):
                break
