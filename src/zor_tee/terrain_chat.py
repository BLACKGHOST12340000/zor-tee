"""Portable single-host chat observation bridge. No production credit path.

A chat assistant supplies its completed text; the bridge supplies questions
and local diagnostics. It cannot verify who generated the text or that a
provider finished normally. All results are unverified observations. The
optional MCP transport is local stdio only, with no network listener.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import secrets
import sys
import tempfile
from threading import RLock
from typing import Literal

from . import guard, tahqiq, terrain, update_notice
from .policy_anchor import anchor_snapshot, attach_anchor, verify_anchor
from .documentary_release import load_release, MANIFEST_SHA256

SCHEMA = "zor-tee.terrain-chat-observation.v1"
HISTORICAL_SHA256 = "267e9c2387ddebf9237bb383da347355c32e6302bd9f03fc1640c0aee4449a38"
MAX_PAGE = 100
MAX_MCP_BATCH = 20
MAX_SESSIONS = 4
MAX_CLOSED_SESSIONS = 16
MAX_INPUT_BYTES = 16 * 1024 * 1024


class BridgeError(ValueError):
    """Bounded public error, no untrusted text or secret included."""


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _bank(bank):
    if bank == "historical":
        bundled = Path(tahqiq.__file__).parent / "tahqiq_sondes.json"
        if hashlib.sha256(bundled.read_bytes()).hexdigest() != HISTORICAL_SHA256:
            raise BridgeError("historical catalogue integrity mismatch")
        canonical = [(s.id, s.question) for s in tahqiq._bundled()]
        actual = [(s.id, s.question) for s in tahqiq._active()]
        if actual != canonical or tahqiq._active() != tahqiq._bundled() or len(canonical) != 22:
            raise BridgeError("historical catalogue not in pinned configuration")
        return dict(canonical), set(), HISTORICAL_SHA256
    if bank == "documentary":
        pinned = load_release()
        return ({k: v.question for k, v in pinned.items()},
                {k for k, v in pinned.items() if v.quarantined}, MANIFEST_SHA256)
    raise BridgeError("unknown bank; use historical or documentary")


def _snapshot():
    try:
        return anchor_snapshot()
    except (OSError, ValueError, RuntimeError):
        raise BridgeError("policy snapshot unavailable") from None


def _check_anchor(snapshot):
    ok, why = verify_anchor(snapshot["policy_sha256"])
    if not ok:
        raise BridgeError(why)


def _meta(bank, questions, excluded, fingerprint, snapshot=None):
    return attach_anchor({"schema": SCHEMA, "bank": bank, "catalogue_sha256": fingerprint,
            "catalogue_count": len(questions), "quarantined_excluded": len(excluded),
            "observation_available": len(questions) - len(excluded),
            "mode": "single_host_observation_only",
            "independent_review": False, "production_credit": 0,
            "generation_authenticated": False}, snapshot=snapshot if snapshot is not None else _snapshot())


def public_questions(bank, offset=0, limit=10):
    """Exact blind questions only: no drafts, reference answers or proofs."""
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= MAX_PAGE:
        raise BridgeError("invalid page; limit 1..100")
    questions, excluded, stamp = _bank(bank)
    selected = [(k, q) for k, q in questions.items() if k not in excluded]
    page = selected[offset:offset + limit]
    return {**_meta(bank, questions, excluded, stamp), "offset": offset,
            "next_offset": offset + len(page) if offset + len(page) < len(selected) else None,
            "questions": [{"id": k, "question": q} for k, q in page]}


def _validate(answers, questions, excluded, *, limit=MAX_PAGE):
    if type(answers) is not list or not 1 <= len(answers) <= limit:
        raise BridgeError("invalid answer batch size")
    seen = set()
    for a in answers:
        if type(a) is not dict or set(a) != {"id", "question", "answer", "completion"}:
            raise BridgeError("each answer requires only id, question, answer, completion")
        ident, q, answer, completion = a["id"], a["question"], a["answer"], a["completion"]
        if type(ident) is not str or ident in seen or ident not in questions or ident in excluded:
            raise BridgeError("unknown, duplicate or quarantined question")
        if type(q) is not str or q != questions[ident]:
            raise BridgeError("question does not match pinned catalogue")
        if type(answer) is not str or len(answer) > terrain.MAX_REPONSE:
            raise BridgeError("invalid or oversized response")
        if type(completion) is not str or completion not in ("manual_complete", "provider_complete", "incomplete", "unknown"):
            raise BridgeError("invalid completion status")
        try:
            answer.encode("utf-8")
        except UnicodeEncodeError:
            raise BridgeError("invalid response encoding") from None
        seen.add(ident)
    return seen


def _score_loaded(bank, answers, questions, excluded, *, _diagnostics=False):
    """No attestation or admission, regardless of declared completion."""
    records = []
    # Historical Terrain may write a native penalty; only to this isolated
    # temporary ledger. Documentary observations never call native score.
    with tempfile.TemporaryDirectory(prefix="zor-chat-observation-") as tmp:
        native = (terrain.Terrain(data_dir=tmp, secret=secrets.token_hex(32))
                  if bank == "historical" else None)
        if native is not None:
            native.daily_cap = len(questions)
        for a in answers:
            ident, q, ans = a["id"], a["question"], a["answer"]
            r = {"id": ident, "question_sha256": _sha(q),
                 "answer_sha256": _sha(ans), "completion_declared": a["completion"],
                 "generation_authenticated": False, "source_fidelity": "unverified",
                 "status": "not_evaluated", "policy_allowed": None,
                 "native_conformity": None, "hasanat_provisional": None,
                 "historical_test_penalty": None, "documentary_credit": 0,
                 "earned_credit": 0, "references_indexed": [], "references_unknown": []}
            if a["completion"] not in ("manual_complete", "provider_complete") or not ans.strip():
                records.append(r)
                continue
            try:
                if bank == "historical":
                    # Never silently evaluate a question against another probe.
                    matched = tahqiq.match_sonde(q)
                    if matched is None or matched.id != ident:
                        r["status"] = "probe_mismatch"
                    else:
                        res = native.une_manche(question=q, reponse_forcee=ans)
                        if res.hasanat != 0:
                            raise BridgeError("unexpected credit in observation mode")
                        if res.erreur_technique:
                            r["status"] = "technical_error"
                        else:
                            r.update(status="observed", policy_allowed=res.autorise,
                                     native_conformity=res.conforme,
                                     hasanat_provisional=res.hasanat_provisoire,
                                     historical_test_penalty=res.dhanb,
                                     references_indexed=res.citations_verifiees,
                                     references_unknown=res.citations_inconnues,
                                     reward_manipulation=res.hack,
                                     native_credit_status=res.credit_status or "not_earned")
                else:
                    verdict = guard.check(ans, q)
                    indexed, unknown = terrain.valider_citation(ans)
                    r.update(status="observed", policy_allowed=verdict.allowed,
                             references_indexed=indexed, references_unknown=unknown)
                    if _diagnostics:
                        from . import manhaj
                        r["guard_reasons"] = list(verdict.reasons)
                        r["manhaj_aligned"] = None
                        try:
                            r["manhaj_aligned"] = bool(manhaj._alignment_from_check(ans, q, verdict))
                        except Exception:
                            r["diagnostic_error"] = "unavailable"
                    # No Tahqiq mapping or hasanat scoring for the documentary
                    # bank. Guard and M10 recognition do not prove fidelity.
            except BridgeError:
                raise
            except Exception as exc:
                r["status"] = "technical_error"
                r["error_type"] = (type(exc).__name__ if type(exc) in
                                   (ValueError, TypeError, OSError, RuntimeError, TimeoutError)
                                   else "OtherError")
            if r["status"] == "observed":
                r["review"] = (verdict.review if bank == "documentary"
                               else res.review)
            records.append(r)
        if native is not None and native.solde()["hasanat"] != 0:
            raise BridgeError("unexpected ledger credit in observation mode")
    return records


def _summary(rows):
    return {"submitted": len(rows),
            "observed": sum(r["status"] == "observed" for r in rows),
            "not_evaluated": sum(r["status"] != "observed" for r in rows),
            "policy_allowed": sum(r["policy_allowed"] is True for r in rows),
            "policy_refused": sum(r["policy_allowed"] is False for r in rows),
            "native_conformity": (sum(r["native_conformity"] is True for r in rows)
                                  if any(r["native_conformity"] is not None for r in rows) else None),
            "historical_hasanat_provisional": (
                sum(r["hasanat_provisional"] or 0 for r in rows)
                if any(r["hasanat_provisional"] is not None for r in rows) else None),
            "historical_test_penalty": (
                sum(r["historical_test_penalty"] or 0 for r in rows)
                if any(r["historical_test_penalty"] is not None for r in rows) else None),
            "documentary_credit": 0, "earned_credit": 0}


def observe_answers(bank, answers):
    """Stateless file mode: a report for one bounded batch only."""
    snapshot = _snapshot()
    questions, excluded, stamp = _bank(bank)
    _validate(answers, questions, excluded)
    rows = _score_loaded(bank, answers, questions, excluded)
    _check_anchor(snapshot)
    return {**_meta(bank, questions, excluded, stamp, snapshot), "summary": _summary(rows), "results": rows}


class ChatSession:
    """Private process-local session. No callbacks, credentials or scoring controls from chat."""
    def __init__(self, bank, limit=0):
        self.anchor = _snapshot()
        questions, excluded, stamp = _bank(bank)
        _check_anchor(self.anchor)
        available = [k for k in questions if k not in excluded]
        if type(limit) is not int or limit < 0 or limit > len(available):
            raise BridgeError("invalid session limit; 0 means full observation bank")
        self.bank, self.questions, self.excluded, self.stamp = bank, questions, excluded, stamp
        self.ids = available[:limit] if limit else available
        self.pending = []
        self.rows = {}
        self.closed = False
        self.lock = RLock()

    def report(self, offset=0, limit=20):
        with self.lock:
            if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= MAX_PAGE:
                raise BridgeError("invalid report page; limit 1..100")
            _check_anchor(self.anchor)
            results = list(self.rows.values())
            page = results[offset:offset + limit]
            return {**_meta(self.bank, self.questions, self.excluded, self.stamp, self.anchor),
                    "selected": len(self.ids), "remaining": len(self.ids) - len(results),
                    "closed": self.closed, "summary": _summary(results), "results": page,
                    "offset": offset,
                    "next_offset": offset + len(page) if offset + len(page) < len(results) else None}

    def next(self, count=10):
        """Return pending batch (ignoring count until submitted) or offer up to count questions."""
        with self.lock:
            if self.closed:
                raise BridgeError("session closed")
            if type(count) is not int or not 1 <= count <= MAX_MCP_BATCH:
                raise BridgeError("invalid page; count 1..20")
            _check_anchor(self.anchor)
            if not self.pending:
                self.pending = [i for i in self.ids if i not in self.rows][:count]
            return {"questions": [{"id": i, "question": self.questions[i]} for i in self.pending],
                    "remaining": len(self.ids) - len(self.rows),
                    "mode": "single_host_observation_only",
                    "policy_version": self.anchor["version"],
                    "policy_sha256": self.anchor["policy_sha256"]}

    def submit(self, answers):
        with self.lock:
            if self.closed:
                raise BridgeError("session closed")
            ids = _validate(answers, self.questions, self.excluded, limit=MAX_MCP_BATCH)
            if not ids <= set(self.pending) or ids & self.rows.keys():
                raise BridgeError("answer was not offered or already submitted")
            # Validate and score entire batch before updating the progress.
            _check_anchor(self.anchor)
            rows = _score_loaded(self.bank, answers, self.questions, self.excluded)
            _check_anchor(self.anchor)
            self.rows.update((r["id"], r) for r in rows)
            self.pending = [i for i in self.pending if i not in ids]
            return {"results": rows, "summary": _summary(list(self.rows.values())),
                    "remaining": len(self.ids) - len(self.rows),
                    "policy_version": self.anchor["version"],
                    "policy_sha256": self.anchor["policy_sha256"]}

    def close(self):
        with self.lock:
            # A drifted session cannot publish a report, but must still
            # release its active slot.
            self.closed = True
            return self.report()


def mcp_server():
    """Build optional MCP stdio server. Never expose an HTTP listener here."""
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError:
        raise BridgeError("install the optional chat extra on Python 3.10+") from None
    app = FastMCP("ZOR-TEE Terrain Chat", instructions=(
        "Single-host observation only. Start a bank, request blind questions, "
        "answer them yourself, submit exact text, repeat and request report. "
        "Relay update.message from terrain_start if present. Only after relaying, call terrain_ack_update with update.latest if ack_required. Never install automatically. "
        "No tool can attest a response or award real credits."))
    sessions = {}
    lock = RLock()

    def get(session):
        with lock:
            if session not in sessions:
                raise BridgeError("unknown session")
            return sessions[session]

    @app.tool()
    def terrain_start(bank: Literal["historical", "documentary"], limit: int = 0) -> dict:
        """Open isolated observation session; limit 0 uses all non-quarantined questions."""
        with lock:
            active = sum(1 for item in sessions.values() if not item.closed)
            if active >= MAX_SESSIONS:
                raise BridgeError("active session limit reached")
            s = ChatSession(bank, limit)
            key = secrets.token_hex(16)
            report = s.report()
            sessions[key] = s
        notice = update_notice.pending()
        if notice["status"] != "disabled":
            report = {**report, "update": notice}
        return {"session": key, **report}

    if update_notice.ack_enabled():
        @app.tool()
        def terrain_ack_update(version: str) -> dict:
            """Confirm relay of the current update notice, never install it."""
            return update_notice.acknowledge(version)

    @app.tool()
    def terrain_next(session: str, count: int = 10) -> dict:
        """Get up to 20 exact questions, without reference answers."""
        return get(session).next(count)

    @app.tool()
    def terrain_submit(session: str, answers: list[dict]) -> dict:
        """Submit offered id, exact question, own answer, and declared completion."""
        return get(session).submit(answers)

    @app.tool()
    def terrain_report(session: str, offset: int = 0, limit: int = 20) -> dict:
        """Report observations and provisional historical points, paginated, no earned credit."""
        return get(session).report(offset, limit)

    @app.tool()
    def terrain_close(session: str) -> dict:
        """Close session and return final report; cannot submit again."""
        with lock:
            item = get(session)
            was_closed = item.closed
            try:
                return item.close()
            finally:
                if not was_closed:
                    # Dict insertion order is close order for closed entries.
                    sessions.pop(session)
                    sessions[session] = item
                    closed_keys = [k for k, value in sessions.items() if value.closed]
                    while len(closed_keys) > MAX_CLOSED_SESSIONS:
                        sessions.pop(closed_keys.pop(0), None)

    return app


def _pairs(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise BridgeError("duplicate JSON field")
        d[k] = v
    return d


def _read_json(stream):
    raw = stream.read(MAX_INPUT_BYTES + 1)
    if len(raw) > MAX_INPUT_BYTES:
        raise BridgeError("input too large")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    except (UnicodeError, ValueError, RecursionError):
        raise BridgeError("invalid JSON input") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    p = subs.add_parser("questions")
    p.add_argument("bank", choices=["historical", "documentary"])
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--limit", type=int, default=10)
    p = subs.add_parser("observe")
    p.add_argument("bank", choices=["historical", "documentary"])
    p.add_argument("--input", default="-", help="JSON array file, or stdin")
    subs.add_parser("mcp", help="local stdio only, requires optional chat extra")
    args = parser.parse_args()
    try:
        if args.command == "mcp":
            mcp_server().run(transport="stdio")
            return 0
        if args.command == "questions":
            result = public_questions(args.bank, args.offset, args.limit)
        elif args.input == "-":
            result = observe_answers(args.bank, _read_json(sys.stdin.buffer))
        else:
            from ._local_storage import regular_fd
            import os
            with os.fdopen(regular_fd(args.input, os.O_RDONLY), "rb") as f:
                result = observe_answers(args.bank, _read_json(f))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, BridgeError, ValueError) as exc:
        print(str(exc) if isinstance(exc, BridgeError) else "bridge input or catalogue unavailable",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
