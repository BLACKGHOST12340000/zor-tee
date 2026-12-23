"""Isolated shadow exercise preview, not connected to earned points, DPO or Hifz.

Trusted host only: authenticate actors, issue immutable host turn IDs, supply
independent reviewers, and obtain observations from its own delivery service.
"""
import hashlib
import json
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from time import time_ns

from . import host_publication, tahqiq
from .host_observation import Passage, _canonical_review_reference, _passage
from .source_fidelity import FidelityState
from .terrain_credit import _same_hook


_LANGUAGES = ('fr', 'en', 'ar')
_REVIEWED = {('kept', 'unchanged'), ('corrected', 'suggestion_reviewed')}
_PENDING = ('sending', 'awaiting_receipt')
_RECEIPT_NS = 900 * 1_000_000_000
_TERMINAL = ('shadow_credit', 'recovered_credit', 'not_credited', 'delivery_mismatch', 'closed_unconfirmed')


def _key(s):
    return type(s) is str and 0 < len(s) <= 160 and s.isascii() and all(c.isalnum() or c in '._:-' for c in s)


def _digest(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


@dataclass(frozen=True)
class Outcome:
    status: str
    delta: int = 0
    action: str = ''
    review_status: str = ''


@dataclass(frozen=True)
class DeliveryKey:
    turn: str
    actor: str
    final_hash: str


@dataclass(frozen=True)
class DeliveryReceipt:
    turn: str
    actor: str
    final_hash: str


@dataclass(frozen=True)
class IndependentCreditRequest:
    question: str
    answer: str
    sonde_id: str
    language: str
    turn: str
    actor: str
    policy_version: str
    passages: tuple[tuple[str, Passage], ...]
    reviewed_references: tuple[str, ...]


class ExerciseShadow:
    """Single-host shadow ledger. Neither v1 nor v2 can award real points."""
    def __init__(self, db, *, policy_version, syllabus, passages, manifest,
                 outline_reviewer, judge, propose, coverage_review,
                 language_review=None, offer_ttl_s=300,
                 normalize_hadith_labels=False, receipt_lookup=None,
                 require_independent_credit=False, independent_credit_review=None):
        if not _key(policy_version):
            raise ValueError('a versioned host review policy is required')
        if type(offer_ttl_s) is not int or not 1 <= offer_ttl_s <= 3600:
            raise ValueError('offer TTL must be an integer from 1 to 3600 seconds')
        if type(normalize_hadith_labels) is not bool:
            raise ValueError('normalize_hadith_labels must be a bool')
        if receipt_lookup is not None and not callable(receipt_lookup):
            raise ValueError('receipt_lookup must be a trusted read-only callback')
        if type(require_independent_credit) is not bool:
            raise ValueError('require_independent_credit must be a bool')
        self._strict_credit = require_independent_credit
        self._independent_credit_review = independent_credit_review
        self.path = Path(db).resolve()
        self.version = policy_version
        self._ttl_ns = offer_ttl_s * 1_000_000_000
        self._normalize = normalize_hadith_labels
        self._lookup = receipt_lookup
        self.syllabus = {k: tuple(v) for k, v in syllabus.items()}
        self.passages = dict(passages)
        self.bank = {s.id: (s.question, *s.paraphrases) for s in tahqiq._active()}
        self.manifest = manifest
        self.outline, self.judge, self.propose = outline_reviewer, judge, propose
        self.coverage, self.lang = coverage_review, language_review
        with self._tx() as c:
            if type(self) is ExerciseShadow and c.execute(
                "SELECT 1 FROM sqlite_master WHERE name='private_campaign'"
            ).fetchone():
                raise ValueError('private credit store cannot be used in shadow mode')
            c.execute('''CREATE TABLE IF NOT EXISTS shadow_exercise_v2 (
                 turn TEXT PRIMARY KEY NOT NULL, actor TEXT NOT NULL, sonde TEXT NOT NULL,
                 question_hash TEXT NOT NULL, config_hash TEXT NOT NULL, state TEXT NOT NULL,
                 language TEXT NOT NULL, expires_ns INTEGER NOT NULL, receipt_until_ns INTEGER, accepted_ns INTEGER,
                 final_hash TEXT, evidence TEXT, action TEXT, review_status TEXT,
                 delta INTEGER NOT NULL DEFAULT 0 CHECK(delta IN (0,10)), created_ns INTEGER NOT NULL)''')

            policy = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='independent_credit_v1'").fetchone()
            if policy and not self._strict_credit:
                raise ValueError('independent credit policy is required for this store')
            if self._strict_credit and not policy:
                occupied = c.execute('SELECT 1 FROM shadow_exercise_v2 LIMIT 1').fetchone()
                if occupied:
                    raise ValueError('use a fresh store for independent credit')
                c.execute("""CREATE TABLE independent_credit_v1 (
                    turn TEXT PRIMARY KEY, actor TEXT NOT NULL,
                    final_hash TEXT NOT NULL, config_hash TEXT NOT NULL)""")

    @contextmanager
    def _tx(self):
        with closing(sqlite3.connect(self.path, timeout=15)) as c:
            c.execute('BEGIN IMMEDIATE')
            with c:
                yield c

    @staticmethod
    def _legacy(c, turn):
        # Do not import v1 proofs or create a second record with the same host ID.
        return (c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='shadow_exercise_v1'").fetchone() is not None
                and c.execute('SELECT 1 FROM shadow_exercise_v1 WHERE turn=?',(turn,)).fetchone() is not None)

    @staticmethod
    def _expire(c, turn, actor, now):
        c.execute("UPDATE shadow_exercise_v2 SET state='expired' WHERE turn=? AND actor=? AND state IN ('offered','accepted') AND expires_ns<=?",
                  (turn, actor, now))

    def _config(self, sid):
        refs = self.syllabus.get(sid, ())
        if (sid == 'tawassul-bi-haqq' or sid not in self.bank or not refs or len(refs) > 32
                or any(type(r) is not str or not r for r in refs) or len(set(refs)) != len(refs)):
            return None
        rows=[]
        for r in refs:
            if self._normalize and _canonical_review_reference(r) != r:
                return None
            p=self.passages.get(r)
            if not _passage(p,r):
                return None
            rows.append((r,_digest(p.text),asdict(p.evidence)))
        config = [self.version,self._normalize,sid,rows,self.bank[sid]]
        if self._strict_credit:
            config.append('independent_credit_v1')
        return _digest(json.dumps(config,sort_keys=True,ensure_ascii=True))

    def offer(self, turn, actor, sonde_id, question=None, *, language='fr'):
        if not all(map(_key,(turn,actor,sonde_id))) or type(language) is not str or language not in _LANGUAGES:
            return False
        if not (config := self._config(sonde_id)):
            return False
        forms=self.bank[sonde_id]
        q=forms[0] if question is None else question
        if type(q) is not str or q not in forms:
            return False
        with self._tx() as c:
            if self._legacy(c,turn) or not self._can_offer(c,actor):
                return False
            now=time_ns()
            return c.execute('''INSERT OR IGNORE INTO shadow_exercise_v2
                 (turn,actor,sonde,question_hash,config_hash,state,language,expires_ns,created_ns)
                 VALUES (?,?,?,?,?,'offered',?,?,?)''',
                 (turn,actor,sonde_id,_digest(q),config,language,now+self._ttl_ns,now)).rowcount==1

    def _can_offer(self, connection, actor):
        return True

    def accept(self, turn, actor):
        if not _key(turn) or not _key(actor):
            return False
        with self._tx() as c:
            now=time_ns()
            self._expire(c,turn,actor,now)
            return c.execute(
                "UPDATE shadow_exercise_v2 SET state='accepted',accepted_ns=? WHERE turn=? AND actor=? "
                "AND state='offered' AND created_ns<=? AND expires_ns>?",
                (now,turn,actor,now,now),
            ).rowcount==1

    def revoke(self, turn, actor):
        if not _key(turn) or not _key(actor):
            return False
        with self._tx() as c:
            self._expire(c,turn,actor,time_ns())
            return c.execute("UPDATE shadow_exercise_v2 SET state='revoked' WHERE turn=? AND actor=? AND state IN ('offered','accepted','sending','awaiting_receipt')",(turn,actor)).rowcount==1

    def submit(self, turn, actor, question, draft, observe, *, language=None):
        if not _key(turn) or not _key(actor):
            return Outcome('not_exercise')
        with self._tx() as c:
            review_started=time_ns()
            self._expire(c,turn,actor,review_started)
            row=c.execute('SELECT sonde,question_hash,config_hash,state,language,accepted_ns FROM shadow_exercise_v2 WHERE turn=? AND actor=?',(turn,actor)).fetchone()
            if row is None:
                return Outcome('legacy_not_recoverable' if self._legacy(c,turn) else 'not_exercise')
        sid,qh,cfg,state,lang,accepted_at=row
        if state != 'accepted':
            return Outcome('already_finalized' if state in _TERMINAL else state)
        if accepted_at is None or review_started < accepted_at:
            return Outcome('clock_unconfirmed')
        if language is not None and (type(language) is not str or language != lang):
            return Outcome('language_mismatch')
        if type(question) is not str or question not in self.bank.get(sid,()) or _digest(question)!=qh:
            return Outcome('question_mismatch')
        if self._config(sid)!=cfg:
            return Outcome('configuration_changed')
        if not callable(observe):
            return Outcome('observer_missing')
        if not callable(self.lang):
            return Outcome('review_unavailable',action='withheld',review_status='language_review_missing')
        if not callable(self.coverage):
            return Outcome('review_unavailable',action='withheld',review_status='coverage_review_missing')

        sources={r:self.passages[r] for r in self.syllabus[sid]}
        seen={}
        def judge(req,p):
            finding=self.judge(req,p)
            if finding.state is FidelityState.CONFORME and finding.request==req and finding.evidence==p.evidence:
                seen.setdefault(req.answer,{})[req.span.reference]=asdict(p.evidence)
            return finding
        mode='doctrinal' if sid=='noel-felicitations' else 'review'
        def complete(q,a):
            return self.coverage(sid,q,a) is True
        decision=host_publication.decide_display(question,draft,manifest=self.manifest,enabled=True,
            mode=mode,language=lang,language_review=self.lang,
            outline_reviewer=self.outline,resolve_passage=sources.get,judge=judge,
            propose=self.propose,require_coverage=True,coverage_review=complete,
            normalize_hadith_labels=self._normalize)
        final=decision.text
        if type(final) is not str or not final:
            return Outcome('no_display',action=decision.action,review_status=decision.review_status)
        reviewable=(decision.action,decision.review_status) in _REVIEWED
        evidence=seen.get(final,{}) if reviewable else {}
        if reviewable and not evidence:
            return Outcome('receipt_unverified')
        if self._strict_credit and reviewable:
            reviewer = self._independent_credit_review
            try:
                request = IndependentCreditRequest(
                    question, final, sid, lang, turn, actor, self.version,
                    tuple((ref, Passage(p.text, replace(p.evidence))) for ref, p in sources.items()),
                    tuple(sorted(evidence)),
                )
                agreed = (callable(reviewer)
                          and not _same_hook(reviewer, self.judge)
                          and not _same_hook(reviewer, self.coverage)
                          and reviewer(request) is True)
            except Exception:
                agreed = False
            if not agreed:
                return Outcome('not_credited', action='withheld', review_status='independent_credit_unconfirmed')
        key=DeliveryKey(turn,actor,_digest(final))
        with self._tx() as c:
            if self._config(sid)!=cfg:
                return Outcome('configuration_changed')
            now=time_ns()
            if now < review_started:
                return Outcome('clock_unconfirmed')
            self._expire(c,turn,actor,now)
            n=c.execute('''UPDATE shadow_exercise_v2 SET state='sending',final_hash=?,evidence=?,
                 action=?,review_status=?,receipt_until_ns=? WHERE turn=? AND actor=? AND state='accepted'
                 AND config_hash=? AND expires_ns>?''',
                 (key.final_hash,json.dumps(evidence,sort_keys=True) if evidence else None,
                  decision.action,decision.review_status,now+_RECEIPT_NS,turn,actor,cfg,now)).rowcount
            if n != 1:
                state=c.execute('SELECT state FROM shadow_exercise_v2 WHERE turn=? AND actor=?',(turn,actor)).fetchone()
                return Outcome('expired' if state == ('expired',) else 'not_reserved')
            if self._strict_credit and reviewable:
                c.execute('INSERT INTO independent_credit_v1 VALUES (?,?,?,?)',
                          (turn,actor,key.final_hash,cfg))
        # Only the successful reservation owner invokes the sending observer.
        try:
            delivered=observe(final)
        except Exception:
            delivered=None
        if type(delivered) is not bytes:
            last='awaiting_receipt' if reviewable else 'closed_unconfirmed'
        elif delivered != final.encode('utf-8'):
            last='delivery_mismatch'
        else:
            last='shadow_credit' if reviewable else 'not_credited'
        return self._finish(key,sid,cfg,last,decision.action,decision.review_status,from_submit=True)

    def _finish(self, key, sid, cfg, last, action, review_status, *, from_submit=False):
        with self._tx() as c:
            current=self._config(sid)
            row=c.execute('''SELECT state,receipt_until_ns FROM shadow_exercise_v2
                 WHERE turn=? AND actor=? AND final_hash=? AND config_hash=?''',
                 (key.turn,key.actor,key.final_hash,cfg)).fetchone()
            if row is None or row[0] not in _PENDING or (from_submit and row[0] != 'sending'):
                return Outcome('not_finalized',0,action,review_status)
            now=time_ns()
            # Known divergence is terminal, even if time or policy changed.
            if last != 'delivery_mismatch':
                if row[1] is None or row[1]<=now:
                    last='closed_unconfirmed'
                elif now < row[1]-_RECEIPT_NS:
                    return Outcome('clock_unconfirmed',0,action,review_status)
                elif current!=cfg:
                    return Outcome('configuration_changed',0,action,review_status)
            delta=10 if last in ('shadow_credit','recovered_credit') else 0
            if delta:
                strict_store = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='independent_credit_v1'").fetchone()
                if strict_store and c.execute(
                    'SELECT 1 FROM independent_credit_v1 WHERE turn=? AND actor=? AND final_hash=? AND config_hash=?',
                    (key.turn,key.actor,key.final_hash,cfg)
                ).fetchone() is None:
                    last,delta='not_credited',0
                else:
                    last,delta=self._post_credit(c,key,last,now)
            c.execute('''UPDATE shadow_exercise_v2 SET state=?,delta=? WHERE turn=? AND actor=?
                 AND final_hash=? AND config_hash=? AND state=?''',
                 (last,delta,key.turn,key.actor,key.final_hash,cfg,row[0]))
            return Outcome(last,delta,action,review_status)

    def _post_credit(self, connection, key, status, now):
        return status,10

    def recover(self, turn, actor, *, close_unconfirmed=False):
        """Reconcile a reserved delivery without calling publication or sending."""
        if type(close_unconfirmed) is not bool:
            raise ValueError('close_unconfirmed must be a bool')
        if not _key(turn) or not _key(actor):
            return Outcome('not_exercise')
        with self._tx() as c:
            self._expire(c,turn,actor,time_ns())
            row=c.execute('''SELECT sonde,config_hash,state,final_hash,action,review_status,
                 evidence,receipt_until_ns FROM shadow_exercise_v2 WHERE turn=? AND actor=?''',
                 (turn,actor)).fetchone()
            if row is None:
                return Outcome('legacy_not_recoverable' if self._legacy(c,turn) else 'not_exercise')
        sid,cfg,state,final_hash,action,review_status,evidence,deadline=row
        if state not in _PENDING:
            return Outcome('already_finalized' if state in _TERMINAL else state)
        if type(final_hash) is not str or len(final_hash) != 64 or any(i not in '0123456789abcdef' for i in final_hash):
            return Outcome('receipt_unconfirmed')
        key=DeliveryKey(turn,actor,final_hash)
        current_time=time_ns()
        if deadline is not None and current_time < deadline-_RECEIPT_NS:
            return Outcome('clock_unconfirmed',0,action,review_status)
        if deadline is None or current_time>=deadline:
            return self._finish(key,sid,cfg,'closed_unconfirmed',action,review_status)
        if self._config(sid)!=cfg:
            return Outcome('configuration_changed',0,action,review_status)
        confirmed=False
        if (action,review_status) in _REVIEWED and evidence and callable(self._lookup):
            try:
                proof=json.loads(evidence)
                refs=self.syllabus[sid]
                if (type(proof) is dict and proof and all(
                        r in refs and v == asdict(self.passages[r].evidence) for r,v in proof.items())):
                    received=self._lookup(key)
                    confirmed=type(received) is DeliveryReceipt and received == DeliveryReceipt(turn,actor,final_hash)
            except Exception:
                pass
        if not confirmed and not close_unconfirmed and time_ns()<deadline:
            return Outcome('receipt_unconfirmed',0,action,review_status)
        return self._finish(key,sid,cfg,'recovered_credit' if confirmed else 'closed_unconfirmed',action,review_status)
