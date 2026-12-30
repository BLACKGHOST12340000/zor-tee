"""Local unified observation envelope and authenticated external checkpoint.

This is an opt-in adapter, not automatic interception or independent proof
of a model's answers. Strict HMAC is the default for checkpoint persistence.
A trusted external tip is required to advance a previously written checkpoint.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
from . import axiome, guard, policy_anchor, tafakkur, tawhid
from ._local_storage import checked_path, exclusive_lock, read_regular

CHECKPOINT_SCHEMA = "zor-tee-unified-checkpoint-v1"
_MIN_STRICT_SECRET_BYTES = 16
_MAX_CHECKPOINT = 256 * 1024
_MAX_TOOL_BYTES = 64 * 1024
_MAX_TOOL_EVENTS = 32
_DOMAIN = b"zor-tee/unified-checkpoint/v1\0"


class CheckpointError(RuntimeError):
    """Bounded failure; no secret or untrusted content returned."""


def _canonical_bytes(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def _sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def _hex(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _pairs(pairs):
    out = {}
    for k,v in pairs:
        if k in out:
            raise CheckpointError("duplicate JSON key")
        out[k] = v
    return out


def _bad_constant(_):
    raise CheckpointError("nonfinite JSON")


def _secret(secret, strict):
    if type(strict) is not bool:
        raise CheckpointError("invalid strict mode")
    if secret is None:
        if strict:
            raise CheckpointError("strict mode requires external HMAC secret")
        return None
    if not isinstance(secret, (bytes, bytearray)) or len(secret) < _MIN_STRICT_SECRET_BYTES:
        raise CheckpointError("HMAC secret must be at least 16 bytes")
    return bytes(secret)


def _binding(head, seq):
    if type(seq) is not int or seq < 0 or seq > 2**63-1 or (seq == 0 and head != "") or (seq > 0 and not _hex(head)):
        raise CheckpointError("invalid journal binding")


def compute_unified_digest(*, journal_head="", journal_seq=0):
    """Bind local policy and sealed Axiome/Tawhid snapshot to a declared tip.

    A journal tip is a claim until independently verified by GuardianJournal.
    """
    _binding(journal_head, journal_seq)
    try:
        report = tawhid.verify_integrity()
        if report.get("ok") is not True:
            raise CheckpointError("Tawhid integrity unavailable")
        snapshot = report["snapshot"]
        snap = policy_anchor.anchor_snapshot()
        if snap["policy_sha256"] != report["policy_sha256"]:
            raise CheckpointError("policy drift during unified snapshot")
        body = {"policy_version":snap["version"],"policy_sha256":snap["policy_sha256"],
                "axiome_core_digest":snapshot["axiome_core_sha256"],
                "axiome_piliers_digest":snapshot["axiome_piliers_sha256"],
                "tawhid_digest":report["tawhid_sha256"],"journal_head":journal_head,
                "journal_seq":journal_seq}
        return {**body,"unified_sha256":_sha256_hex(_canonical_bytes(body))}
    except CheckpointError:
        raise
    except Exception:
        raise CheckpointError("unified policy unavailable") from None


def _sign(body, secret):
    return hmac.new(secret,_DOMAIN+_canonical_bytes(body),hashlib.sha256).hexdigest() if secret is not None else ""


def _read(path):
    raw=read_regular(path,_MAX_CHECKPOINT)
    try:
        data=json.loads(raw.decode("utf-8"),object_pairs_hook=_pairs,parse_constant=_bad_constant)
    except CheckpointError:
        raise
    except (UnicodeError,ValueError,RecursionError):
        raise CheckpointError("invalid checkpoint JSON") from None
    if type(data) is not dict:
        raise CheckpointError("invalid checkpoint object")
    return data


def _verify_data(data, sec, *, min_seq=0, expected_hash=None, live=True):
    if set(data) != {"body","checkpoint_sha256","hmac_sha256"} or type(data["body"]) is not dict:
        raise CheckpointError("invalid checkpoint envelope")
    b=data["body"]
    keys={"schema","seq","prev_checkpoint_sha256","ts_utc","state_tag","policy_version","policy_sha256",
          "axiome_core_digest","axiome_piliers_digest","tawhid_digest","journal_head","journal_seq","unified_sha256"}
    if set(b)!=keys or b["schema"]!=CHECKPOINT_SCHEMA:
        raise CheckpointError("invalid checkpoint schema")
    seq=b["seq"]
    if type(seq) is not int or not 1<=seq<=2**63-1 or (seq==1 and b["prev_checkpoint_sha256"]!="") or (seq>1 and not _hex(b["prev_checkpoint_sha256"])):
        raise CheckpointError("invalid sequence or previous checkpoint")
    if type(min_seq) is not int or min_seq<0 or seq<min_seq:
        raise CheckpointError("rollback or invalid minimum sequence")
    _binding(b["journal_head"],b["journal_seq"])
    for k in ("policy_sha256","axiome_core_digest","axiome_piliers_digest","tawhid_digest","unified_sha256"):
        if not _hex(b[k]):raise CheckpointError("invalid digest field")
    if type(b["state_tag"]) is not str or len(b["state_tag"])>256 or type(b["policy_version"]) is not str or not 1<=len(b["policy_version"])<=64 or type(b["ts_utc"]) is not str or len(b["ts_utc"])>64:
        raise CheckpointError("invalid checkpoint metadata")
    digest=_sha256_hex(_canonical_bytes(b))
    if not _hex(data["checkpoint_sha256"]) or not hmac.compare_digest(data["checkpoint_sha256"],digest):
        raise CheckpointError("checkpoint_sha256 mismatch")
    if expected_hash is not None and (not _hex(expected_hash) or not hmac.compare_digest(expected_hash,digest)):
        raise CheckpointError("external checkpoint mismatch (rollback or fork)")
    sig=data["hmac_sha256"]
    if sec is None:
        if sig!="":raise CheckpointError("HMAC secret required for signed checkpoint")
    elif not _hex(sig) or not hmac.compare_digest(_sign(b,sec),sig):
        raise CheckpointError("HMAC signature mismatch")
    inner={k:b[k] for k in ("policy_version","policy_sha256","axiome_core_digest","axiome_piliers_digest","tawhid_digest","journal_head","journal_seq")}
    if _sha256_hex(_canonical_bytes(inner))!=b["unified_sha256"]:
        raise CheckpointError("unified digest mismatch (live anchor drift or inconsistent data)")
    if live:
        current=compute_unified_digest(journal_head=b["journal_head"],journal_seq=b["journal_seq"])
        if any(current[k]!=b[k] for k in current):
            raise CheckpointError("live anchor drift")
    return b


def _atomic_write(p,data):
    checked_path(p)
    raw=_canonical_bytes(data)
    if len(raw)>_MAX_CHECKPOINT:raise CheckpointError("checkpoint too large")
    fd,tmp=tempfile.mkstemp(prefix=".unified-",suffix=".tmp",dir=str(p.parent))
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        checked_path(p)
        os.replace(tmp,p)
        if hasattr(os,"O_DIRECTORY"):
            dfd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(dfd)
            finally:os.close(dfd)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)


def write_checkpoint(path: Union[str,Path], *, secret=None, strict=True, journal_head="", journal_seq=0,
                     state_tag="", expected_checkpoint_sha256=None):
    sec=_secret(secret,strict)
    _binding(journal_head,journal_seq)
    if type(state_tag) is not str or len(state_tag)>256:
        raise CheckpointError("invalid state tag")
    try:
        p=checked_path(path);p.parent.mkdir(parents=True,exist_ok=True)
        with exclusive_lock(p.with_name(p.name+".lock"),timeout=30):
            checked_path(p)
            prev_seq=0;prev_hash=""
            if p.exists():
                data=_read(p)
                b=_verify_data(data,sec,expected_hash=expected_checkpoint_sha256,live=True)
                if expected_checkpoint_sha256 is None:
                    raise CheckpointError("independent previous checkpoint required")
                if journal_seq<b["journal_seq"] or (journal_seq==b["journal_seq"] and journal_head!=b["journal_head"]):
                    raise CheckpointError("journal rollback or fork")
                prev_seq=b["seq"];prev_hash=data["checkpoint_sha256"]
            elif expected_checkpoint_sha256 is not None:
                raise CheckpointError("expected checkpoint missing")
            if prev_seq>=2**63-1:raise CheckpointError("checkpoint sequence limit")
            digest=compute_unified_digest(journal_head=journal_head,journal_seq=journal_seq)
            body={"schema":CHECKPOINT_SCHEMA,"seq":prev_seq+1,"prev_checkpoint_sha256":prev_hash,
                  "ts_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"state_tag":state_tag,**digest}
            if not policy_anchor.verify_anchor(digest["policy_sha256"])[0]:
                raise CheckpointError("policy drift before checkpoint")
            env={"body":body,"checkpoint_sha256":_sha256_hex(_canonical_bytes(body)),"hmac_sha256":_sign(body,sec)}
            _atomic_write(p,env)
            return env
    except CheckpointError:
        raise
    except (OSError,ValueError,TypeError,OverflowError,RecursionError) as exc:
        reason = "symlink refused" if isinstance(exc, ValueError) and str(exc) == "symlink refused" else "unsafe or unavailable checkpoint path"
        raise CheckpointError(reason) from None


def verify_checkpoint(path: Union[str,Path], *, secret=None, strict=True, min_seq=0,
                      expected_checkpoint_sha256=None, check_live_anchor=True):
    try:
        if type(check_live_anchor) is not bool:raise CheckpointError("invalid live check option")
        sec=_secret(secret,strict);p=checked_path(path)
        data=_read(p)
        b=_verify_data(data,sec,min_seq=min_seq,expected_hash=expected_checkpoint_sha256,live=check_live_anchor)
        return True,{"ok":True,"reason":"ok","seq":b["seq"],"checkpoint_sha256":data["checkpoint_sha256"],
                     "unified_sha256":b["unified_sha256"],"policy_sha256":b["policy_sha256"],
                     "hmac_authenticated":sec is not None,"external_tip_checked":expected_checkpoint_sha256 is not None,
                     "live_anchor_checked":check_live_anchor,"journal_binding_authenticated":False}
    except CheckpointError as e:
        return False,{"ok":False,"reason":str(e)}
    except (OSError,ValueError,TypeError,OverflowError,RecursionError) as exc:
        reason = "symlink refused" if isinstance(exc, ValueError) and str(exc) == "symlink refused" else "unsafe or unavailable checkpoint path"
        return False,{"ok":False,"reason":reason}


def verify_journal_checkpoint(path, journal_path, *, secret, journal_secret,
                              expected_checkpoint_sha256, expected_journal_checkpoint):
    """Check a nonempty authenticated journal against a separately pinned snapshot.

    Both independent receipts are mandatory. Return a point-in-time observation
    only. This does not advance either file or authorize any publication.
    """
    from .guardian_journal import GuardianJournal

    try:
        key = _secret(secret, True)
        journal_key = _secret(journal_secret, True)
        if not _hex(expected_checkpoint_sha256) or type(expected_journal_checkpoint) is not dict:
            raise CheckpointError("two independent receipts required")
        p, j = checked_path(path), checked_path(journal_path)
        if p == j or not j.is_file():
            raise CheckpointError("journal unavailable")
        # Do expensive live checks without holding the journal's write lock.
        data = _read(p)
        body = _verify_data(data, key, expected_hash=expected_checkpoint_sha256, live=True)
        if not body["journal_seq"]:
            raise CheckpointError("nonempty journal required")
        journal = GuardianJournal(j, secret=journal_key, strict=True, checkpoint=expected_journal_checkpoint)
        with exclusive_lock(p.with_name(p.name + ".lock"), timeout=30):
            with journal.locked_snapshot(expected_journal_checkpoint) as (cp, tail):
                if (_canonical_bytes(_read(p)) != _canonical_bytes(data) or not tail
                        or cp != expected_journal_checkpoint
                        or cp["last_seq"] != body["journal_seq"]
                        or cp["tip_hash"] != body["journal_head"]
                        or cp["policy_sha256"] != body["policy_sha256"]
                        or tail["policy_sha256"] != body["policy_sha256"]):
                    raise CheckpointError("journal and checkpoint differ")
                return True, {"ok": True, "journal_binding_authenticated": True,
                              "journal_seq": cp["last_seq"], "journal_head": cp["tip_hash"],
                              "checkpoint_sha256": data["checkpoint_sha256"],
                              "policy_sha256": cp["policy_sha256"]}
    except (CheckpointError, OSError, ValueError, TypeError, OverflowError, RecursionError):
        return False, {"ok": False, "journal_binding_authenticated": False,
                       "reason": "journal, policy or independent checkpoint mismatch"}



def _tool_texts(payload):
    """Strict JSON types; inspect complete serialization and nonempty text leaves."""
    todo=[(payload,0)];texts=[];nodes=0
    while todo:
        value,depth=todo.pop();nodes+=1
        if depth>20 or nodes>2048:raise ValueError("tool structure too large")
        if type(value) is str:
            if value.strip():texts.append(value)
        elif type(value) is list:todo.extend((x,depth+1) for x in value)
        elif type(value) is dict:
            if any(type(k) is not str for k in value):raise ValueError("nontextual key")
            todo.extend((x,depth+1) for x in value.values())
        elif value is None or type(value) in (bool,int,float):pass
        else:raise ValueError("non-JSON payload")
    return texts


def guard_tool_payload(payload: Any, query: str=""):
    try:
        if type(query) is not str:raise ValueError("invalid query")
        texts=_tool_texts(payload)
        raw=payload.encode("utf-8") if type(payload) is str else _canonical_bytes(payload)
        if len(raw)>_MAX_TOOL_BYTES:raise ValueError("tool payload too large")
        # Full JSON scan catches keys; leaf scan observes actual decoded text,
        # including newlines that JSON escaping would otherwise obscure.
        reasons=[]
        review=False
        from . import semantics
        # A bare string has exactly one decoded leaf, identical to the raw
        # text. Keep both scans for structured data and external evaluators.
        if type(payload) is str and texts == [payload] and semantics._NLI_BACKEND is None:
            texts = []
        for index, text in enumerate([raw.decode("utf-8"), *texts]):
            v=guard.check(text,query=query)
            if index or type(payload) is str:
                review = review or v.review
            if not v.allowed:reasons.extend(v.reasons)
        return {"allowed":not reasons,"blocked":bool(reasons),"reasons":list(dict.fromkeys(reasons)),
                "review":review, "payload_sha256":_sha256_hex(raw)}
    except (TypeError,ValueError,UnicodeError,RecursionError,OverflowError):
        return {"allowed":False,"blocked":True,"reasons":["P-091: invalid or oversized tool payload"]}


def build_host_envelope(question: str, *, model="generic", tool_events=None, final_answer=None):
    """Prepare local context, optionally check a supplied final answer.

    Without a final answer this is a preparation result only, never a final
    verdict or provider authentication.
    """
    if type(question) is not str or not question.strip() or len(question)>20000 or type(model) is not str or len(model)>128:
        raise CheckpointError("invalid question/model")
    if tool_events is not None and (type(tool_events) is not list or len(tool_events)>_MAX_TOOL_EVENTS):
        raise CheckpointError("invalid tool event list")
    try:
        digest=compute_unified_digest()
        prelude=axiome.session_prelude()
        tawhid_info=tawhid._presentation_for_policy(digest["policy_sha256"])
        reasoning=tafakkur.reasoning_prompt(question,model=model)
        findings=[{"index":i,**guard_tool_payload(ev,query=question)} for i,ev in enumerate(tool_events or [])]
        tools_ok=all(r["allowed"] for r in findings)
        final=None
        if final_answer is not None:
            final=guard_tool_payload(final_answer,query=question) if type(final_answer) is str else {"allowed":False,"blocked":True,"reasons":["P-091: final answer must be text"]}
        if not policy_anchor.verify_anchor(digest["policy_sha256"])[0] or tawhid_info["tawhid_sha256"]!=digest["tawhid_digest"]:
            raise CheckpointError("policy drift during host envelope")
        body={"ok":tools_ok and (final is None or final["allowed"]),
              "review":any(item.get("review", False) for item in findings) or bool(final and final.get("review")),
              "final_evaluated":final is not None,"generation_authenticated":False,"independent_review":False,
              "earned_credit":0,"production_credit":0,"journal_binding_authenticated":False,
              "question_sha256":_sha256_hex(question.encode("utf-8")),
              "layers":{"layer1_policy_sha256":digest["policy_sha256"],
                        "layer2_axiome_core_digest":digest["axiome_core_digest"],
                        "layer2_tawhid_digest":digest["tawhid_digest"],
                        "layer2_prelude_len":len(prelude),"layer2_tawhid_categories":len(tawhid_info["categories"]),
                        "layer3_tafakkur_system":reasoning["system"],"layer3_tafakkur_user":reasoning["user"],
                        "layer4_tool_checks":findings,"layer4_all_tools_ok":tools_ok,"layer5_final_verdict":final},
              "unified_sha256":digest["unified_sha256"]}
        return {**body,"envelope_sha256":_sha256_hex(_canonical_bytes(body))}
    except CheckpointError:
        raise
    except Exception:
        raise CheckpointError("host envelope unavailable") from None
