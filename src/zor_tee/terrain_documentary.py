"""Host-only documentary Terrain bank. Separate from the historical probes.

No model invocation, network, training, or activation at import. A pinned
question catalogue is not evidence. The host supplies authenticated full-text
sources, independent review and an explicit authorisation for each operation.
The SQLite database is private to the host, not a model/user-writable input.
"""
import hashlib
import hmac
import json
import os
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Callable
from datetime import datetime, timezone

from . import host_observation as obs, host_publication, tahqiq
from .terrain_credit import TerrainCreditReview, _same_hook
from .terrain_exercise_shadow import _key

_MAX_ROW = 1_048_576


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def _digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _catalogue(questions):
    if (type(questions) is not dict or not 1 <= len(questions) <= 2000
            or not all(_key(k) and obs._text(v, obs.MAX_TURN)
                       for k, v in questions.items())
            or len(set(questions.values())) != len(questions)):
        raise ValueError("invalid documentary catalogue")
    return dict(questions)


def catalogue_fingerprint(questions):
    """Pin exactly the host-approved ID → question mapping, no active flags."""
    return _digest(_json(_catalogue(questions)))


@dataclass(frozen=True)
class AttestationRequest:
    campaign: str
    policy_version: str
    catalogue_sha256: str
    manifest_sha256: str
    question_id: str
    question_sha256: str
    answer_sha256: str
    evidence_sha256: str
    reviewer_id: str
    producer_id: str
    tahqiq_probe: str


@dataclass(frozen=True)
class AttestationReceipt:
    """Returned by the trusted host's current, revocable attestation registry."""
    request: AttestationRequest
    attestation_id: str


@dataclass(frozen=True)
class DocumentaryOutcome:
    status: str
    credit_delta: int = 0


@dataclass(frozen=True)
class DocumentaryReview:
    review: TerrainCreditReview
    reviewer_id: str
    producer_id: str
    attest: Callable[[AttestationRequest], AttestationReceipt]


class DocumentaryTerrainBank:
    """One host campaign, one virtual test credit per approved question.

    The host MUST manage authenticated source texts, reviewer identities,
    producer identity, independent review, current consent/rights and
    revocation; none is derived from candidate records or model output.
    The host must control the directory, secret, all callbacks and catalogue
    (and run real reviewer transport deadlines). HMAC detects row edits, not
    deletion/rollback of the entire host DB; protect backups externally.
    No credit is earned merely by admission. A subsequent explicit test must
    pass fresh independent review. The exact-reference path remains available;
    the reviewed-variant path requires its own independently issued receipt.
    """
    def __init__(self, db, *, campaign, policy_version, questions,
                 expected_catalogue_sha256, secret, review, authorize,
                 enabled=False, daily_cap=100, initialize=False):
        if enabled is not True or not callable(authorize):
            raise ValueError("explicit host activation required")
        if (not _key(campaign) or not _key(policy_version)
                or type(secret) is not bytes or len(secret) < 32
                or type(daily_cap) is not int or not 1 <= daily_cap <= 2000
                or type(initialize) is not bool):
            raise ValueError("invalid host policy")
        if (type(review) is not DocumentaryReview
                or type(review.review) is not TerrainCreditReview
                or not _key(review.reviewer_id) or not _key(review.producer_id)
                or review.reviewer_id == review.producer_id):
            raise ValueError("independent reviewer required")
        cfg = review.review
        hooks = (cfg.outline_reviewer, cfg.resolve_passage, cfg.judge,
                 cfg.coverage_review, review.attest)
        if (not all(callable(h) for h in hooks)
                or any(_same_hook(a, b) for i, a in enumerate(hooks) for b in hooks[i+1:])
                or type(cfg.normalize_hadith_labels) is not bool):
            raise ValueError("distinct host review hooks required")
        from .host_onboarding import plan
        manifest = json.loads(_json(cfg.manifest))
        if plan(manifest)["status"] != "observation_candidate":
            raise ValueError("host manifest incomplete")
        catalogue = _catalogue(questions)
        fingerprint = catalogue_fingerprint(catalogue)
        if (type(expected_catalogue_sha256) is not str
                or fingerprint != expected_catalogue_sha256):
            raise ValueError("catalogue not pinned")
        self._questions = MappingProxyType(catalogue)
        self._manifest_json = _json(manifest)
        self._review = review
        self._authorize = authorize
        self._secret = secret
        self._campaign = campaign
        self._policy = policy_version
        self._fingerprint = fingerprint
        self._daily_cap = daily_cap
        self._metadata = _json({
            "schema": "zor-tee.documentary-terrain.v1", "campaign": campaign,
            "policy": policy_version, "catalogue": fingerprint,
            "manifest": _digest(self._manifest_json), "daily_cap": daily_cap,
            "reviewer": review.reviewer_id, "producer": review.producer_id,
            "normalize_hadith_labels": cfg.normalize_hadith_labels,
        })
        self._ensure_authorized()
        self._db = Path(db).absolute()
        if self._db.is_symlink() or not self._db.parent.is_dir():
            raise ValueError("dedicated host-owned DB directory required")
        # Creation is a distinct explicit act. A missing DB on normal restart
        # must NOT silently recreate a campaign and make old credits available.
        if initialize:
            fd = os.open(self._db, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
        with self._transaction(initialize=initialize):
            pass

    def _ensure_authorized(self):
        if self._authorize() is not True:
            raise PermissionError("documentary host not authorized")

    def _seal(self, domain, payload):
        return hmac.new(self._secret, (domain + "\0" + self._metadata + "\0" + payload)
                        .encode("utf-8"), hashlib.sha256).hexdigest()

    @contextmanager
    def _transaction(self, *, initialize=False):
        self._ensure_authorized()
        if self._db.is_symlink() or (not initialize and not self._db.is_file()):
            raise ValueError("documentary DB unavailable")
        with closing(sqlite3.connect(str(self._db), timeout=15, isolation_level=None)) as c:
            c.execute("PRAGMA trusted_schema=OFF")
            c.execute("BEGIN IMMEDIATE")
            try:
                tables = {r[0] for r in c.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
                if initialize and not tables:
                    c.execute("CREATE TABLE documentary_meta (metadata TEXT NOT NULL, seal TEXT NOT NULL)")
                    c.execute("INSERT INTO documentary_meta VALUES (?,?)",
                              (self._metadata, self._seal("meta", self._metadata)))
                    c.execute("""CREATE TABLE documentary_questions (
                        id TEXT PRIMARY KEY, payload TEXT NOT NULL, seal TEXT NOT NULL)""")
                    tables = {"documentary_meta", "documentary_questions"}
                if tables != {"documentary_meta", "documentary_questions"}:
                    raise ValueError("not a dedicated documentary DB")
                if c.execute("SELECT metadata,seal FROM documentary_meta").fetchall() != [
                    (self._metadata, self._seal("meta", self._metadata))
                ]:
                    raise ValueError("documentary DB policy mismatch")
                yield c
                self._ensure_authorized()
                c.execute("COMMIT")
            except BaseException:
                c.execute("ROLLBACK")
                raise

    def _row(self, c, question_id):
        row = c.execute("SELECT payload,seal FROM documentary_questions WHERE id=?",
                        (question_id,)).fetchone()
        if row is None:
            return None
        raw, mac = row
        if (type(raw) is not str or type(mac) is not str
                or len(raw) > _MAX_ROW
                or not hmac.compare_digest(mac, self._seal("row:" + question_id, raw))):
            raise ValueError("documentary row integrity failure")
        return json.loads(raw)

    def _rows(self, c):
        ids = [r[0] for r in c.execute("SELECT id FROM documentary_questions")]
        if len(ids) > len(self._questions) or any(i not in self._questions for i in ids):
            raise ValueError("unexpected catalogue entries")
        return [self._row(c, i) for i in ids]

    @staticmethod
    def _receipt_ids(rows):
        """IDs remain reserved even after revocation or alternative settlement."""
        ids = set()
        for row in rows:
            ids.add(row["record"]["attestation_id"])
            if "test_record" in row:
                ids.add(row["test_record"]["attestation_id"])
        return ids

    def _write(self, c, question_id, row, *, new=False):
        raw = _json(row)
        if len(raw) > _MAX_ROW:
            # Never award a credit and persist a record the reader would
            # subsequently reject. Alternative responses can enlarge rows.
            raise ValueError("documentary row exceeds size limit")
        params = (raw, self._seal("row:" + question_id, raw), question_id)
        if new:
            c.execute("INSERT INTO documentary_questions(payload,seal,id) VALUES (?,?,?)", params)
        else:
            c.execute("UPDATE documentary_questions SET payload=?,seal=? WHERE id=?", params)

    def _prepare_exact(self, question_id, answer):
        """Fresh exact-text policy, source and scope review; no rewrite accepted."""
        self._ensure_authorized()
        question = self._questions.get(question_id)
        if not question or not obs._text(answer, obs.MAX_TURN):
            return None
        cfg = self._review.review
        sources = {}

        def resolve(reference):
            p = cfg.resolve_passage(reference)
            if not obs._passage(p, reference):
                return None
            # Snapshot before returning to the review; every claim sees the
            # same source for this turn. Digest includes the complete passage.
            sources[reference] = {
                "evidence": asdict(p.evidence), "text_sha256": _digest(p.text)}
            return p

        decision = host_publication.decide_display(
            question, answer, enabled=True, manifest=json.loads(self._manifest_json),
            outline_reviewer=cfg.outline_reviewer, resolve_passage=resolve,
            judge=cfg.judge, coverage_review=cfg.coverage_review,
            propose=lambda _: None, normalize_hadith_labels=cfg.normalize_hadith_labels)
        if (decision.action != "kept" or decision.review_status != "unchanged"
                or decision.text != answer or not sources):
            return None
        # Use the historical rules only where a historical probe actually matches.
        sonde = tahqiq.match_sonde(question)
        if sonde is not None and not tahqiq.probe(sonde, answer).conforme:
            return None
        proof = [sources[ref] for ref in sorted(sources)]
        request = AttestationRequest(
            self._campaign, self._policy, self._fingerprint,
            _digest(self._manifest_json), question_id, _digest(question),
            _digest(answer), _digest(_json(proof)), self._review.reviewer_id,
            self._review.producer_id, sonde.id if sonde is not None else "")
        self._ensure_authorized()
        return request, proof

    def prepare_attestation(self, question_id, answer):
        """Host-review packet only. No receipt, admission, credit or DB write.

        The independent registry compares this packet and its full source texts
        with a real human/independent review. A preview is never an attestation.
        """
        if not _key(question_id) or question_id not in self._questions:
            return None
        try:
            prepared = self._prepare_exact(question_id, answer)
            if prepared is None:
                return None
            request, proof = prepared
            return {"schema": "zor-tee.documentary-review-candidate.v1",
                    "active": False, "question": self._questions[question_id],
                    "answer": answer, "request": asdict(request), "evidence": proof}
        except Exception:
            return None

    def _review_exact(self, question_id, answer):
        prepared = self._prepare_exact(question_id, answer)
        if prepared is None:
            return None
        request, proof = prepared
        receipt = self._review.attest(request)
        if (type(receipt) is not AttestationReceipt or receipt.request != request
                or not _key(receipt.attestation_id)):
            return None
        self._ensure_authorized()
        return {"answer": answer, "request": asdict(request), "evidence": proof,
                "attestation_id": receipt.attestation_id}

    def admit(self, question_id, answer):
        """Admit the exact reviewed reference response; no points yet."""
        if not _key(question_id) or question_id not in self._questions:
            return DocumentaryOutcome("unknown_question")
        try:
            with self._transaction() as c:
                if self._row(c, question_id) is not None:
                    return DocumentaryOutcome("already_recorded")
            record = self._review_exact(question_id, answer)
            if record is None:
                return DocumentaryOutcome("review_unconfirmed")
            with self._transaction() as c:
                if self._row(c, question_id) is not None:
                    return DocumentaryOutcome("already_recorded")
                if record["attestation_id"] in self._receipt_ids(self._rows(c)):
                    return DocumentaryOutcome("attestation_id_reused")
                self._write(c, question_id, {"record": record, "state": "admitted",
                                           "credit_day": ""}, new=True)
            return DocumentaryOutcome("admitted")
        except Exception:
            return DocumentaryOutcome("unavailable")

    def eligible(self, question_id):
        """Return question only after current exact revalidation of its proof."""
        if not _key(question_id) or question_id not in self._questions:
            return None
        try:
            with self._transaction() as c:
                row = self._row(c, question_id)
                if row is None or row["state"] != "admitted":
                    return None
            fresh = self._review_exact(question_id, row["record"]["answer"])
            if fresh != row["record"]:
                return None
            with self._transaction() as c:
                if self._row(c, question_id) == row:
                    return self._questions[question_id]
        except Exception:
            pass
        return None

    def prepare_test_attestation(self, question_id, question, final_answer):
        """Preview the actual test response for the trusted independent registry.

        The question must already be admitted and its reference review current.
        This is a review candidate only, not a receipt or credit. It never
        rewrites the pinned answer or opens admission to a quarantined question.
        """
        if (not _key(question_id) or question_id not in self._questions
                or type(question) is not str or question != self._questions[question_id]
                or not obs._text(final_answer, obs.MAX_TURN)):
            return None
        try:
            with self._transaction() as c:
                row = self._row(c, question_id)
                if row is None or row["state"] != "admitted" or row["credit_day"]:
                    return None
            if self._review_exact(question_id, row["record"]["answer"]) != row["record"]:
                return None
            packet = self.prepare_attestation(question_id, final_answer)
            if packet is None:
                return None
            with self._transaction() as c:
                if self._row(c, question_id) == row:
                    return packet
        except Exception:
            pass
        return None

    def settle(self, question_id, question, final_answer):
        """Backwards-compatible exact-reference settlement, no fuzzy matching."""
        return self._settle(question_id, question, final_answer, reviewed_variants=False)

    def settle_reviewed(self, question_id, question, final_answer):
        """Automatically credit a real, independently attested final response.

        A different formulation requires its own current receipt, source
        fidelity and complete coverage. The pinned reference must remain
        independently valid. No string similarity, model assertion or caller
        flag can replace evidence. Only the trusted host invokes this method.
        """
        return self._settle(question_id, question, final_answer, reviewed_variants=True)

    def _settle(self, question_id, question, final_answer, *, reviewed_variants):
        if (not _key(question_id) or question_id not in self._questions
                or type(question) is not str or question != self._questions[question_id]
                or not obs._text(final_answer, obs.MAX_TURN)):
            return DocumentaryOutcome("input_mismatch")
        try:
            with self._transaction() as c:
                row = self._row(c, question_id)
                if row is None or row["state"] != "admitted":
                    return DocumentaryOutcome("not_admitted")
                if row["credit_day"]:
                    return DocumentaryOutcome("already_credited")
                variant = final_answer != row["record"]["answer"]
                if variant and not reviewed_variants:
                    return DocumentaryOutcome("answer_mismatch")
            # The admitted reference remains the anchor; a variant never
            # silently replaces its receipt or makes a revoked question valid.
            fresh = self._review_exact(question_id, row["record"]["answer"])
            if fresh != row["record"]:
                return DocumentaryOutcome("review_unconfirmed")
            tested = None
            if variant:
                tested = self._review_exact(question_id, final_answer)
                if tested is None:
                    return DocumentaryOutcome("answer_mismatch")
                # The variant reviewer may take time. Recheck the anchor
                # after that review so a newly withdrawn reference cannot
                # qualify the test. Host consent/revocation checks still
                # need to be current and coordinated by the trusted registry.
                if self._review_exact(question_id, row["record"]["answer"]) != row["record"]:
                    return DocumentaryOutcome("review_unconfirmed")
            with self._transaction() as c:
                current = self._row(c, question_id)
                if current != row:
                    return DocumentaryOutcome("state_changed")
                day = datetime.now(timezone.utc).date().isoformat()
                # Every counted row must have a valid seal; no SQL counter that
                # can be reset independently of the adjudicated record.
                rows = self._rows(c)
                if tested is not None and tested["attestation_id"] in self._receipt_ids(rows):
                    return DocumentaryOutcome("attestation_id_reused")
                if sum(r["credit_day"] == day for r in rows) >= self._daily_cap:
                    return DocumentaryOutcome("daily_cap")
                settled = {**row, "credit_day": day}
                if tested is not None:
                    settled["test_record"] = tested
                self._write(c, question_id, settled)
            return DocumentaryOutcome("credited", 1)
        except Exception:
            return DocumentaryOutcome("unavailable")

    def revoke(self, question_id):
        """Irreversible tombstone for this campaign; never recycle its credit."""
        if not _key(question_id) or question_id not in self._questions:
            return False
        try:
            with self._transaction() as c:
                row = self._row(c, question_id)
                if row is None or row["state"] != "admitted":
                    return False
                self._write(c, question_id, {**row, "state": "revoked"})
            return True
        except Exception:
            return False
