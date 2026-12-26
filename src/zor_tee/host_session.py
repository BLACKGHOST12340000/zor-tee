"""Persistent local, single-model Terrain observation; no attestation or credit.

All commands use the same pinned catalogue and observation engine as Terrain
Chat. Cooperating processes serialize a complete state transition. Strict HMAC
is the default; integrity-only mode must be explicitly selected each time.
A checkpoint retained outside the session detects whole-directory rollback.
An interrupted multi-file write is refused rather than silently replayed.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
from typing import Optional, Union

from . import guard, manhaj, terrain_chat
from ._local_storage import checked_path, exclusive_lock, read_regular, regular_fd, sync_parent
from .guardian_journal import GuardianJournal
from .policy_anchor import anchor_snapshot, verify_anchor

SCHEMA = "zor-tee.host-session.v1"
SECRET_ENV = "ZOR_HOST_JOURNAL_SECRET"
MAX_BATCH = 50
MAX_INPUT_BYTES = 16 * 1024 * 1024
_MIN_SECRET_BYTES = 16
_META_FILE = "session_meta.json"
_PROGRESS_FILE = "progress.json"
_JOURNAL_FILE = "journal.jsonl"
_CHECKPOINT_FILE = "checkpoint.json"
_LOCK_FILE = ".host.lock"
_FILES = (_META_FILE, _PROGRESS_FILE, _JOURNAL_FILE, _CHECKPOINT_FILE,
          _LOCK_FILE, _JOURNAL_FILE + ".lock")
_MODE = "single_model_terminal_observation_only"


class HostSessionError(ValueError):
    """Bounded public error; no answer text or secret contents."""


def _canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def _sha(obj):
    return hashlib.sha256(_canonical(obj)).hexdigest()


def _hex(value, size=64):
    return type(value) is str and len(value) == size and all(c in "0123456789abcdef" for c in value)


def _pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise HostSessionError("duplicate JSON field")
        out[k] = v
    return out


def _constant(_):
    raise HostSessionError("nonfinite JSON value")


def _read_json_bytes(raw):
    if len(raw) > MAX_INPUT_BYTES:
        raise HostSessionError("input too large")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_constant)
    except HostSessionError:
        raise
    except (UnicodeError, ValueError, RecursionError, OverflowError):
        raise HostSessionError("invalid JSON input") from None


def _read_file(path):
    return _read_json_bytes(read_regular(path, MAX_INPUT_BYTES))


def _read_dict(path):
    obj = _read_file(path)
    if type(obj) is not dict:
        raise HostSessionError("state file must be an object")
    return obj


def _atomic_write(path, payload):
    checked_path(path)
    blob = _canonical(payload) + b"\n"
    if len(blob) > MAX_INPUT_BYTES:
        raise HostSessionError("state file too large")
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".host-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
        checked_path(path)
        os.replace(tmp, path)
        # Durability on POSIX; other platforms may not fsync directories.
        if hasattr(os, "O_DIRECTORY"):
            dfd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _secret(secret, allow_unsigned):
    if type(allow_unsigned) is not bool:
        raise HostSessionError("invalid unsigned mode")
    if secret is None:
        env = os.environ.get(SECRET_ENV)
        secret = env.encode("utf-8") if env else None
    if secret is not None:
        if not isinstance(secret, (bytes, bytearray)) or len(secret) < _MIN_SECRET_BYTES:
            raise HostSessionError("secret must be at least 16 bytes")
        if allow_unsigned:
            raise HostSessionError("unsigned mode cannot be combined with a secret")
        return bytes(secret)
    if not allow_unsigned:
        raise HostSessionError(f"{SECRET_ENV} required; unsigned mode requires explicit opt-in")
    return None


def _seal(payload, sec, label):
    body = b"zor-tee/host-session/v1\0" + label.encode("ascii") + b"\0" + _canonical(payload)
    return hmac.new(sec, body, hashlib.sha256).hexdigest() if sec is not None else hashlib.sha256(body).hexdigest()


def _wrap(payload, sec, label):
    return {"payload": payload, "seal": _seal(payload, sec, label), "hmac": sec is not None}


def _unwrap(obj, sec, label):
    if (type(obj) is not dict or set(obj) != {"payload", "seal", "hmac"}
            or type(obj["payload"]) is not dict or not _hex(obj["seal"])
            or obj["hmac"] is not (sec is not None)):
        raise HostSessionError("invalid state envelope or authentication mode")
    if not hmac.compare_digest(_seal(obj["payload"], sec, label), obj["seal"]):
        raise HostSessionError("state integrity failure")
    return obj["payload"]


@contextmanager
def _locked(state_dir, *, initialize=False):
    try:
        sdir = checked_path(state_dir)
        if initialize:
            sdir.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not sdir.is_dir():
            raise HostSessionError("state directory not found")
        for name in _FILES:
            checked_path(sdir / name)
        with exclusive_lock(sdir / _LOCK_FILE, timeout=30):
            for name in _FILES:
                checked_path(sdir / name)
            yield sdir
    except HostSessionError:
        raise
    except (OSError, ValueError, TypeError, OverflowError, RecursionError, RuntimeError):
        raise HostSessionError("unsafe, unavailable or inconsistent local session") from None


def _check_policy(meta):
    ok, why = verify_anchor(meta["policy_sha256"])
    if not ok:
        raise HostSessionError("policy drift detected")


def _bank_meta(bank, limit, sec):
    snap = anchor_snapshot()
    questions, excluded, stamp = terrain_chat._bank(bank)
    available = [k for k in questions if k not in excluded]
    if type(limit) is not int or not 0 <= limit <= len(available):
        raise HostSessionError("invalid limit; 0 means full available bank")
    meta = {
        "schema": SCHEMA, "session_id": secrets.token_hex(16), "bank": bank,
        "catalogue_sha256": stamp, "catalogue_count": len(questions),
        "quarantined_excluded": len(excluded), "observation_available": len(available),
        "selected_ids": available[:limit] if limit else available,
        "policy_version": snap["version"], "policy_sha256": snap["policy_sha256"],
        "hmac_authenticated": sec is not None, "mode": _MODE,
        "independent_review": False, "production_credit": 0, "generation_authenticated": False,
    }
    _check_policy(meta)
    return meta


def _validate_meta(meta, sec, questions, excluded, stamp):
    allowed = {"schema","session_id","bank","catalogue_sha256","catalogue_count",
               "quarantined_excluded","observation_available","selected_ids",
               "policy_version","policy_sha256","hmac_authenticated","mode",
               "independent_review","production_credit","generation_authenticated"}
    available = [k for k in questions if k not in excluded]
    ids = meta.get("selected_ids")
    if (set(meta) != allowed or meta["schema"] != SCHEMA or not _hex(meta["session_id"], 32)
            or meta["catalogue_sha256"] != stamp or meta["catalogue_count"] != len(questions)
            or meta["quarantined_excluded"] != len(excluded) or meta["observation_available"] != len(available)
            or type(ids) is not list or not ids or ids != available[:len(ids)]
            or not _hex(meta["policy_sha256"]) or meta["hmac_authenticated"] is not (sec is not None)
            or meta["mode"] != _MODE or meta["independent_review"] is not False
            or type(meta["production_credit"]) is not int or meta["production_credit"] != 0
            or meta["generation_authenticated"] is not False):
        raise HostSessionError("invalid session metadata")


def _validate_progress(meta, progress, questions):
    if (set(progress) != {"session_id", "pending", "done", "closed"}
            or progress["session_id"] != meta["session_id"] or type(progress["closed"]) is not bool
            or type(progress["pending"]) is not list or type(progress["done"]) is not dict):
        raise HostSessionError("invalid progress")
    pending, done = progress["pending"], progress["done"]
    ids = set(meta["selected_ids"])
    if (len(pending) > MAX_BATCH or any(type(i) is not str for i in pending)
            or len(set(pending)) != len(pending) or not set(pending) <= ids
            or not set(done) <= ids or set(pending) & set(done)
            or (progress["closed"] and pending)):
        raise HostSessionError("invalid progress IDs")
    for i, row in done.items():
        if (type(row) is not dict or row.get("id") != i
                or row.get("question_sha256") != hashlib.sha256(questions[i].encode()).hexdigest()
                or not _hex(row.get("answer_sha256"))
                or type(row.get("earned_credit")) is not int or row["earned_credit"] != 0
                or type(row.get("documentary_credit")) is not int or row["documentary_credit"] != 0
                or row.get("generation_authenticated") is not False
                or row.get("source_fidelity") != "unverified"):
            raise HostSessionError("invalid observation record")


def _open(sdir, sec, expected_checkpoint=None, *, writing=False):
    meta = _unwrap(_read_dict(sdir / _META_FILE), sec, "meta")
    progress = _unwrap(_read_dict(sdir / _PROGRESS_FILE), sec, "progress")
    cp = _read_dict(sdir / _CHECKPOINT_FILE)
    questions, excluded, stamp = terrain_chat._bank(meta.get("bank"))
    _validate_meta(meta, sec, questions, excluded, stamp)
    _validate_progress(meta, progress, questions)
    _check_policy(meta)
    journal = GuardianJournal(sdir / _JOURNAL_FILE, secret=sec, strict=(sec is not None), checkpoint=cp)
    with journal.locked_snapshot(expected_checkpoint) as (actual_cp, tail):
        if writing and expected_checkpoint is not None and expected_checkpoint != actual_cp:
            raise HostSessionError("stale writer checkpoint")
    if (actual_cp != cp or not tail or tail["guardian"] != "host_session"
            or tail["entry_hash"] != cp["tip_hash"]
            or tail["seq"] != cp["last_seq"] or tail["policy_sha256"] != meta["policy_sha256"]):
        raise HostSessionError("journal and state checkpoint differ")
    decision = tail["decision"]
    if (decision.get("session_id") != meta["session_id"] or decision.get("meta_sha256") != _sha(meta)
            or decision.get("progress_sha256") != _sha(progress)
            or decision.get("action") not in ("init", "next", "submit", "close")):
        raise HostSessionError("journal and progress differ")
    _check_policy(meta)
    return meta, progress, journal, cp, questions, excluded


def _commit(sdir, sec, meta, progress, journal, action, previous, rows=None):
    _check_policy(meta)
    envelope = _wrap(progress, sec, "progress")
    if len(_canonical(envelope)) + 1 > MAX_INPUT_BYTES:
        raise HostSessionError("session progress too large")
    decision = {"session_id": meta["session_id"], "meta_sha256": _sha(meta),
                "progress_sha256": _sha(progress), "action": action}
    if rows is not None:
        decision["observations"] = rows
    if action == "next":
        decision["offered"] = list(progress["pending"])
    entry = journal.append("host_session", decision, expected_checkpoint=previous,
                           expected_policy_sha256=meta["policy_sha256"], with_checkpoint=True)
    _check_policy(meta)
    # Reread the appended event independently. Keep cooperating journal
    # writers out until both durable views point to this exact entry.
    with journal.locked_snapshot(entry["checkpoint"]) as (cp, tail):
        if (cp != entry["checkpoint"] or cp["policy_sha256"] != meta["policy_sha256"]
                or not tail or tail["entry_hash"] != entry["entry_hash"]):
            raise HostSessionError("journal changed during transition")
        if action == "init":
            _atomic_write(sdir / _META_FILE, _wrap(meta, sec, "meta"))
        _atomic_write(sdir / _PROGRESS_FILE, envelope)
        _atomic_write(sdir / _CHECKPOINT_FILE, cp)
    return cp


def _evaluate_batch(bank, answers, questions, excluded):
    from . import semantics
    # The documentary scorer owns the exact query/answer and its live verdict.
    # Preserve the original callback order for any external NLI implementation.
    if bank == "documentary" and semantics._NLI_BACKEND is None:
        rows = terrain_chat._score_loaded(bank, answers, questions, excluded, _diagnostics=True)
        for row in rows:
            row.setdefault("guard_reasons", [])
            row.setdefault("manhaj_aligned", None)
        return rows
    rows = terrain_chat._score_loaded(bank, answers, questions, excluded)
    for row, item in zip(rows, answers):
        row["guard_reasons"], row["manhaj_aligned"] = [], None
        if row["status"] == "observed":
            try:
                row["guard_reasons"] = list(guard.check(item["answer"], item["question"]).reasons)
                row["manhaj_aligned"] = bool(manhaj._publication_aligned(item["answer"], item["question"]))
            except Exception:
                row["diagnostic_error"] = "unavailable"
    return rows


def _summary(rows):
    return {**terrain_chat._summary(rows), "manhaj_aligned":sum(r.get("manhaj_aligned") is True for r in rows)}


def _header(meta):
    return {k:meta[k] for k in ("schema","session_id","bank","policy_version","policy_sha256",
                                 "catalogue_sha256","hmac_authenticated","production_credit",
                                 "independent_review","generation_authenticated")}


def init_session(state_dir: Union[str, Path], bank: str, *, limit=0, secret=None, allow_unsigned=False):
    sec = _secret(secret, allow_unsigned)
    with _locked(state_dir, initialize=True) as sdir:
        if any(p.name != _LOCK_FILE for p in sdir.iterdir()):
            raise HostSessionError("state directory must be empty for init")
        meta = _bank_meta(bank, limit, sec)
        progress = {"session_id":meta["session_id"],"pending":[],"done":{},"closed":False}
        journal = GuardianJournal(sdir / _JOURNAL_FILE, secret=sec, strict=(sec is not None))
        genesis = journal.export_checkpoint()
        if genesis["last_seq"] != 0:
            raise HostSessionError("journal not empty")
        cp = _commit(sdir, sec, meta, progress, journal, "init", genesis)
        return {**_header(meta), "selected":len(meta["selected_ids"]), "remaining":len(meta["selected_ids"]),
                "checkpoint":cp, "earned_credit":0}


def next_questions(state_dir, *, count=10, secret=None, allow_unsigned=False, expected_checkpoint=None):
    sec = _secret(secret, allow_unsigned)
    if type(count) is not int or not 1 <= count <= MAX_BATCH:
        raise HostSessionError("invalid count")
    with _locked(state_dir) as sdir:
        meta, progress, journal, cp, questions, _ = _open(sdir, sec, expected_checkpoint, writing=True)
        if progress["closed"]:
            raise HostSessionError("session closed")
        if not progress["pending"]:
            pending = [i for i in meta["selected_ids"] if i not in progress["done"]][:count]
            if pending:
                progress["pending"] = pending
                cp = _commit(sdir, sec, meta, progress, journal, "next", cp)
        return {**_header(meta), "questions":[{"id":i,"question":questions[i]} for i in progress["pending"]],
                "remaining":len(meta["selected_ids"])-len(progress["done"]), "checkpoint":cp, "earned_credit":0}


def submit_answers(state_dir, answers, *, secret=None, allow_unsigned=False, expected_checkpoint=None):
    sec = _secret(secret, allow_unsigned)
    with _locked(state_dir) as sdir:
        meta, progress, journal, cp, questions, excluded = _open(sdir, sec, expected_checkpoint, writing=True)
        if progress["closed"]:
            raise HostSessionError("session closed")
        ids = terrain_chat._validate(answers, questions, excluded, limit=MAX_BATCH)
        if not ids <= set(progress["pending"]) or ids & progress["done"].keys():
            raise HostSessionError("answer was not offered or already submitted")
        _check_policy(meta)
        rows = _evaluate_batch(meta["bank"], answers, questions, excluded)
        _check_policy(meta)
        progress["done"].update((r["id"], r) for r in rows)
        progress["pending"] = [i for i in progress["pending"] if i not in ids]
        _validate_progress(meta, progress, questions)
        cp = _commit(sdir, sec, meta, progress, journal, "submit", cp, rows)
        return {**_header(meta), "remaining":len(meta["selected_ids"])-len(progress["done"]),
                "results":rows, "summary":_summary(list(progress["done"].values())),
                "checkpoint":cp, "earned_credit":0}


def _report(meta, progress, cp, offset=0, limit=50):
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 100:
        raise HostSessionError("invalid report page")
    rows = [progress["done"][i] for i in meta["selected_ids"] if i in progress["done"]]
    page = rows[offset:offset+limit]
    return {**_header(meta),"journal_verified":True,"journal_status":"ok","journal_seq":cp["last_seq"],
            "selected":len(meta["selected_ids"]),"remaining":len(meta["selected_ids"])-len(rows),
            "closed":progress["closed"],"summary":_summary(rows),"checkpoint":cp,"earned_credit":0,
            "source_fidelity":"unverified","results":page,"offset":offset,
            "next_offset":offset+len(page) if offset+len(page)<len(rows) else None}


def report_session(state_dir, *, secret=None, allow_unsigned=False, expected_checkpoint=None, offset=0, limit=50):
    sec = _secret(secret, allow_unsigned)
    with _locked(state_dir) as sdir:
        meta, progress, _, cp, _, _ = _open(sdir, sec, expected_checkpoint)
        return _report(meta, progress, cp, offset, limit)


def close_session(state_dir, *, secret=None, allow_unsigned=False, expected_checkpoint=None):
    sec = _secret(secret, allow_unsigned)
    with _locked(state_dir) as sdir:
        meta, progress, journal, cp, _, _ = _open(sdir, sec, expected_checkpoint, writing=True)
        if not progress["closed"]:
            progress["closed"], progress["pending"] = True, []
            cp = _commit(sdir, sec, meta, progress, journal, "close", cp)
        return _report(meta, progress, cp)


def _rebuild_progress(meta, progress, decision, questions):
    """Rebuild at most one committed transition, never score an answer again."""
    wanted = decision.get("progress_sha256")
    if _sha(progress) == wanted:
        return progress
    action = decision["action"]
    if progress["closed"]:
        raise HostSessionError("closed session cannot advance")
    pending = progress["pending"]
    candidate = {**progress, "done": dict(progress["done"])}
    if action == "next":
        offered = decision.get("offered")
        if pending or type(offered) is not list or not 1 <= len(offered) <= MAX_BATCH:
            raise HostSessionError("missing offer evidence")
        available = [i for i in meta["selected_ids"] if i not in progress["done"]]
        if available[:len(offered)] != offered:
            raise HostSessionError("unexpected offer order")
        candidate["pending"] = offered
    elif action == "submit":
        rows = decision.get("observations")
        if type(rows) is not list or not 1 <= len(rows) <= MAX_BATCH:
            raise HostSessionError("missing observation evidence")
        for row in rows:
            ident = row.get("id") if type(row) is dict else None
            if ident not in pending or ident in candidate["done"]:
                raise HostSessionError("unexpected observation")
            candidate["done"][ident] = row
        candidate["pending"] = [i for i in pending if i not in candidate["done"]]
    elif action == "close":
        candidate.update(closed=True, pending=[])
    else:
        raise HostSessionError("unsupported transition")
    _validate_progress(meta, candidate, questions)
    if _sha(candidate) != wanted:
        raise HostSessionError("unrecoverable progress")
    return candidate


def recover_session(state_dir, *, expected_checkpoint, secret=None, allow_unsigned=False):
    """Explicit roll-forward for authenticated sessions, using a retained receipt.

    A caller must supply the most recent independent receipt. Only the exact
    tail or its direct predecessor is accepted. No journal truncation, scoring,
    credit, key migration or automatic activation takes place.
    """
    sec = _secret(secret, allow_unsigned)
    if sec is None or type(expected_checkpoint) is not dict:
        raise HostSessionError("authenticated recovery and external receipt required")
    with _locked(state_dir) as sdir:
        meta = _unwrap(_read_dict(sdir / _META_FILE), sec, "meta")
        progress = _unwrap(_read_dict(sdir / _PROGRESS_FILE), sec, "progress")
        local = _read_dict(sdir / _CHECKPOINT_FILE)
        questions, excluded, stamp = terrain_chat._bank(meta.get("bank"))
        _validate_meta(meta, sec, questions, excluded, stamp)
        _validate_progress(meta, progress, questions)
        _check_policy(meta)
        journal = GuardianJournal(sdir / _JOURNAL_FILE, secret=sec, strict=True, checkpoint=local)
        with journal.locked_snapshot(expected_checkpoint) as (current, tail):
            if (not tail or tail["guardian"] != "host_session"
                    or tail["policy_sha256"] != meta["policy_sha256"]
                    or current["policy_sha256"] != meta["policy_sha256"]):
                raise HostSessionError("missing matching journal evidence")
            for receipt in (local, expected_checkpoint):
                if receipt == current:
                    continue
                if (receipt["last_seq"] < 1 or receipt["last_seq"] != tail["seq"] - 1
                        or receipt["tip_hash"] != tail["prev_hash"]
                        or receipt["policy_sha256"] != meta["policy_sha256"]):
                    raise HostSessionError("receipt not adjacent to current head")
            decision = tail["decision"]
            if (decision.get("session_id") != meta["session_id"]
                    or decision.get("meta_sha256") != _sha(meta)
                    or decision.get("action") not in ("next", "submit", "close", "init")):
                raise HostSessionError("transition does not match session")
            restored = _rebuild_progress(meta, progress, decision, questions)
            if local == current and restored != progress:
                raise HostSessionError("unexpected progress rollback")
            _check_policy(meta)
            changed = local != current
            if changed:
                # An interrupted flush may leave an intact line in the page cache.
                fd = regular_fd(journal.path, os.O_RDWR)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
                if restored != progress:
                    _atomic_write(sdir / _PROGRESS_FILE, _wrap(restored, sec, "progress"))
                _atomic_write(sdir / _CHECKPOINT_FILE, current)
            # A retry after an uncertain directory sync must also cross a barrier.
            sync_parent(sdir / _CHECKPOINT_FILE)
        meta, progress, _, cp, _, _ = _open(sdir, sec, current)
        if cp != current:
            raise HostSessionError("journal advanced during recovery")
        return {**_report(meta, progress, cp), "recovered": changed}



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    for cmd in ("init","next","submit","report","close","recover"):
        p = subs.add_parser(cmd)
        p.add_argument("--state", required=True)
        p.add_argument("--unsigned", action="store_true", help="Explicit integrity-only mode; no authentication")
        if cmd != "init":
            p.add_argument("--expected-checkpoint", required=cmd == "recover", help="Checkpoint saved independently from the session")
        if cmd == "init":
            p.add_argument("--bank", choices=["historical","documentary"], required=True)
            p.add_argument("--limit",type=int,default=0)
        elif cmd == "next":
            p.add_argument("--count",type=int,default=10)
        elif cmd == "submit":
            p.add_argument("--input",default="-")
        elif cmd == "report":
            p.add_argument("--offset",type=int,default=0)
            p.add_argument("--limit",type=int,default=50)
    args = parser.parse_args()
    try:
        kw = {"allow_unsigned":args.unsigned}
        if args.command != "init" and args.expected_checkpoint:
            receipt = checked_path(args.expected_checkpoint)
            if args.command == "recover":
                folder = checked_path(args.state)
                if folder.resolve() in receipt.resolve().parents or receipt.samefile(folder / _CHECKPOINT_FILE):
                    raise HostSessionError("retain the receipt separately")
            kw["expected_checkpoint"] = _read_dict(receipt)
        if args.command == "init":
            result = init_session(args.state,args.bank,limit=args.limit,**kw)
        elif args.command == "next":
            result = next_questions(args.state,count=args.count,**kw)
        elif args.command == "submit":
            raw = sys.stdin.buffer.read(MAX_INPUT_BYTES+1) if args.input=="-" else read_regular(args.input,MAX_INPUT_BYTES)
            result = submit_answers(args.state,_read_json_bytes(raw),**kw)
        elif args.command == "report":
            result = report_session(args.state,offset=args.offset,limit=args.limit,**kw)
        elif args.command == "recover":
            result = recover_session(args.state, **kw)
        else:
            result = close_session(args.state,**kw)
        print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
        return 0
    except (HostSessionError,OSError,ValueError,TypeError,RuntimeError,RecursionError):
        print("host session refused: invalid, unsafe, changed or unavailable state/input",file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
