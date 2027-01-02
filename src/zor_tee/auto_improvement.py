"""Opt-in bounded local repair loop. Never edits code, policy, source catalogues,
model weights or settings. Learned replacements are untrusted cache hints:
every use passes the unchanged strict host gate again. No network or import
side effects. External review and independence remain host responsibilities.
"""
from __future__ import annotations
import hashlib,hmac,json,os,tempfile,unicodedata
from dataclasses import dataclass, replace
from contextvars import ContextVar
from functools import wraps
import errno
from pathlib import Path
from . import host_publication as pub,policy_anchor,reviewed_proof,source_quorum
from ._local_storage import checked_path,exclusive_lock,read_regular,sync_parent
MAX_BYTES=4_000_000;MAX_RECORDS=256;MAX_QUARANTINES=128;MAX_REMEDY_BYTES=512_000;MAX_TEXT=24000;MAX_STEPS=3
# Only content errors are eligible. Configuration, provenance, source conflict,
# policy refusals, ambiguous scopes and callback failures never trigger repair.
CONFIRMED_REPORT_ERRORS=frozenset(("proposition_reviewed_graph_contradicted","proposition_independent_source_contradicted","proposition_reviewed_graph_text_contradicted"))
SEMANTIC_ERRORS=frozenset(("contradicted","manual_revision_required","invalid_replacement","proposition_reviewed_graph_contradicted","proposition_independent_source_contradicted","proposition_reviewed_graph_text_contradicted"))
def _canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")
def _hash(x):return hashlib.sha256(_canonical(x)).hexdigest()
def _hex(s):return type(s) is str and len(s)==64 and all(c in "0123456789abcdef" for c in s)
def _text(x):return type(x) is str and 0<len(x)<=MAX_TEXT and bool(x.strip()) and all(c in "\r\n\t" or unicodedata.category(c) not in ("Cc","Cs","Cf") for c in x)
def _unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate key")
        out[k]=v
    return out
@dataclass(frozen=True)
class RepairRequest:
    question:str
    draft:str
    reason:str
    attempt:int
@dataclass(frozen=True)
class RepairOutcome:
    decision:pub.DisplayDecision
    status:str
    attempts:int=0
    learned:bool=False
class RepairStore:
    """Explicit local directory containing only hashed keys, counters and,
    if persist_text=True, reviewed candidate text. HMAC detects tampering;
    it is not encryption or external anti-rollback protection."""
    __slots__=("_directory","_secret","_persist_text")
    def __init__(self,directory,*,secret,persist_text=False):
        if type(secret) is not bytes or len(secret)<32 or type(persist_text) is not bool:raise ValueError("invalid store configuration")
        self._directory=checked_path(directory);self._directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        self._secret=secret;self._persist_text=persist_text
    def _seal(self,body):return hmac.new(self._secret,b"zor-tee-local-repair-v1\0"+_canonical(body),hashlib.sha256).hexdigest()
    def _load(self):
        path=checked_path(self._directory/"repairs.json")
        if not path.exists():return {}
        envelope=json.loads(read_regular(path,MAX_BYTES),object_pairs_hook=_unique)
        if type(envelope) is not dict or set(envelope)!={"records","seal"} or type(envelope["records"]) is not dict or not _hex(envelope["seal"]) or not hmac.compare_digest(self._seal(envelope["records"]),envelope["seal"]):raise ValueError("invalid store")
        rows=envelope["records"]
        if len(rows)>MAX_RECORDS+MAX_QUARANTINES:raise ValueError("store budget")
        for k,r in rows.items():
            if not _hex(k) or type(r) is not dict or set(r)!={"seen","failures","learned","quarantined","replacement"} or any(type(r[n]) is not int or not 0<=r[n]<=1_000_000 for n in ("seen","failures","learned")) or type(r["quarantined"]) is not bool or (r["replacement"] is not None and not _text(r["replacement"])):raise ValueError("invalid record")
        return rows
    def _save(self,rows,*,keep=None):
        p=checked_path(self._directory/"repairs.json");blob=_canonical(dict(records=rows,seal=self._seal(rows)))
        while len(blob)>MAX_BYTES:
            self._evict_cache(rows,keep=keep)
            blob=_canonical(dict(records=rows,seal=self._seal(rows)))
        fd,tmp=tempfile.mkstemp(dir=str(self._directory),prefix=".repair-")
        try:
            with os.fdopen(fd,"wb") as f:f.write(blob);f.flush();os.fsync(f.fileno())
            checked_path(p);os.replace(tmp,p);sync_parent(p)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    @staticmethod
    def _evict_cache(rows,*,keep=None):
        candidates=[(v["seen"],-v["failures"],k) for k,v in rows.items() if not v["quarantined"] and k!=keep]
        if not candidates:raise ValueError("store byte budget")
        del rows[min(candidates)[2]]
    def _transaction(self,key,operation,*,veto=None,quarantine=False):
        if not _hex(key) or (veto is not None and not _hex(veto)):raise ValueError("invalid key")
        with exclusive_lock(self._directory/".repair.lock"):
            rows=self._load()
            if veto is not None and rows.get(veto,{}).get("quarantined") is True:return None
            # Separate bounded quarantine from disposable, untrusted cache.
            if quarantine and not rows.get(key,{}).get("quarantined") and sum(v["quarantined"] for v in rows.values())>=MAX_QUARANTINES:
                raise ValueError("quarantine capacity reached; operator review required")
            if key not in rows:
                if not quarantine and sum(not v["quarantined"] for v in rows.values())>=MAX_RECORDS:self._evict_cache(rows)
                rows[key]=dict(seen=0,failures=0,learned=0,quarantined=False,replacement=None)
            r=rows[key];result=operation(r);self._save(rows,keep=key);return result
    def is_quarantined(self,key):
        with exclusive_lock(self._directory/".repair.lock"):
            return self._load().get(key,{}).get("quarantined") is True
    def observe(self,key):
        def op(r):
            r["seen"]=min(r["seen"]+1,1_000_000)
            return (r["replacement"] if self._persist_text and not r["quarantined"] else None,r["quarantined"])
        return self._transaction(key,op)
    def fail(self,key,*,quarantine=False):
        def op(r):
            r["failures"]=min(r["failures"]+1,1_000_000)
            if quarantine:r["quarantined"]=True;r["replacement"]=None
        self._transaction(key,op,quarantine=quarantine)
    def learn(self,key,replacement,*,candidate_key=None):
        if not _text(replacement):raise ValueError("invalid replacement")
        def op(r):
            if r["quarantined"]:return None
            r["learned"]=min(r["learned"]+1,1_000_000)
            if self._persist_text:r["replacement"]=replacement
            return self._persist_text
        return self._transaction(key,op,veto=candidate_key)
    def report_snapshot(self,key):
        """Read only; cache hints of quarantined originals never authorize release."""
        with exclusive_lock(self._directory/".repair.lock"):
            r=self._load().get(key)
            if r is None or not r["quarantined"]:return None
            return r["failures"],r["replacement"] if self._persist_text else None
    def record_remedy(self,key,candidate_key,replacement,*,expected_failures):
        """Commit a reviewed alternative without lifting the original quarantine.
        Any intervening report of the original or candidate vetoes this commit.
        """
        if not _hex(key) or not _hex(candidate_key) or key==candidate_key or not _text(replacement) or type(expected_failures) is not int or not 0<=expected_failures<1_000_000:raise ValueError("invalid remedy")
        with exclusive_lock(self._directory/".repair.lock"):
            rows=self._load();r=rows.get(key)
            if r is None or not r["quarantined"] or r["failures"]!=expected_failures or rows.get(candidate_key,{}).get("quarantined") is True:return None
            r["learned"]=min(r["learned"]+1,1_000_000)
            retained=False
            if self._persist_text:
                # A reported original's optional remedy hint is disposable;
                # the quarantine marker itself is not. Keep its own byte budget.
                size=len(_canonical(replacement))
                r["replacement"]=None
                if size<=MAX_REMEDY_BYTES:
                    hints=[(v["learned"],k,len(_canonical(v["replacement"]))) for k,v in rows.items() if v["quarantined"] and v["replacement"] is not None]
                    total=sum(n for _,_,n in hints)
                    for _,k,n in sorted(hints):
                        if total+size<=MAX_REMEDY_BYTES:break
                        rows[k]["replacement"]=None;total-=n
                    r["replacement"]=replacement;retained=True
            self._save(rows,keep=key)
            return retained
    def discard_hint(self,key,replacement):
        """Revoke only this stale hint. A report is never lifted or invented."""
        if not _hex(key) or not _text(replacement):raise ValueError("invalid hint")
        with exclusive_lock(self._directory/".repair.lock"):
            rows=self._load();r=rows.get(key)
            if r is None or r["replacement"]!=replacement:return False
            r["replacement"]=None
            r["failures"]=min(r["failures"]+1,1_000_000)
            self._save(rows,keep=key)
            return True

    def _load_budget(self):
        path=checked_path(self._directory/"repair-budget.json")
        if not path.exists():return {}
        obj=json.loads(read_regular(path,65536),object_pairs_hook=_unique)
        if type(obj) is not dict or set(obj)!={"attempts","seal"} or not _hex(obj["seal"]):
            raise ValueError("invalid repair budget")
        rows=obj["attempts"]
        if (type(rows) is not dict or len(rows)>512
                or not all(_hex(k) and type(n) is int and 1<=n<=MAX_STEPS for k,n in rows.items())
                or not hmac.compare_digest(obj["seal"],self._seal(["budget-v1",rows]))):
            raise ValueError("invalid repair budget")
        return rows

    def preflight(self):
        """Read-only integrity/busy check before generation; recheck at use."""
        with exclusive_lock(self._directory/"repair-run.lock",timeout=0):
            with exclusive_lock(self._directory/"repair.lock"):
                self._load()
            self._load_budget()

    def _budget(self, key, *, resolved=False, limit=MAX_STEPS):
        """Called under repair-run.lock; debit before entering host code.
        Respect the selected depth across restarts, not just in one loop.
        """
        if not _hex(key) or type(resolved) is not bool or type(limit) is not int or not 1<=limit<=MAX_STEPS:
            raise ValueError("invalid repair budget configuration")
        path=checked_path(self._directory/"repair-budget.json")
        rows=self._load_budget()
        if resolved:
            if key not in rows:
                return True
            del rows[key]
        else:
            if rows.get(key, 0) >= limit or (key not in rows and len(rows) >= 512):
                return False
            rows[key] = rows.get(key, 0) + 1
        blob = _canonical(dict(attempts=rows, seal=self._seal(["budget-v1", rows])))
        fd, tmp = tempfile.mkstemp(dir=str(self._directory), prefix=".budget-")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(blob)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
            sync_parent(path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        return True

    def summary(self):
        with exclusive_lock(self._directory/".repair.lock"):
            return {k:{n:v for n,v in r.items() if n!="replacement"} for k,r in self._load().items()}
def _closed(reason):
    return pub.DisplayDecision("withheld",None,reason)
def _accepted(decision,candidate):
    # The base gate may make its own independently reviewed correction. It is
    # not cached by this loop unless the reviewed bytes equal the proposal.
    return type(decision) is pub.DisplayDecision and decision.action in ("kept","corrected") and decision.text==candidate
def _binding(question,draft,review,context_sha256,policy):
    proof=review.get("proof_catalogue");verifier=review.get("source_verifier")
    if type(proof) is not reviewed_proof.DualProofCatalogue:raise ValueError("strict graph required")
    if not _text(question) or not _text(draft) or not _hex(context_sha256):raise ValueError("invalid scope")
    return _hash([policy,context_sha256,proof.sha256,getattr(verifier,"sha256",None),review.get("manifest"),review.get("language","fr"),review.get("mode","review"),question,draft])
def _cycle_key(text):
    # Never use this key for acceptance, source matching or cache lookup.
    return _hash(unicodedata.normalize("NFC", text.strip()).replace("\r\n", "\n"))


def report_error(question,draft,*,review,context_sha256,store):
    """Explicit local user report. Quarantine exact turn context; not a truth label.
    No source, policy or code changes. Administrator must inspect the report."""
    if type(store) is not RepairStore or type(review) is not dict or review.get("require_reviewed_graph") is not True:raise ValueError("strict report configuration required")
    key=_binding(question,draft,review,context_sha256,policy_anchor.policy_sha256())
    store.fail(key,quarantine=True)
    return key
_active = ContextVar("repair_active", default=False)


def _single_repair(fn):
    @wraps(fn)
    def run(*args, **kwargs):
        if _active.get():
            return RepairOutcome(_closed("repair_reentrant"), "reentrant")
        store = kwargs.get("store")
        if type(store) is not RepairStore:
            return fn(*args, **kwargs)
        token = _active.set(True)
        try:
            # Separate from the data lock: reporting remains possible during review.
            with exclusive_lock(store._directory / "repair-run.lock", timeout=0):
                return fn(*args, **kwargs)
        except OSError as exc:
            if exc.errno in (errno.EAGAIN, errno.EACCES, errno.EDEADLK):
                return RepairOutcome(_closed("repair_busy"), "busy")
            return RepairOutcome(_closed("repair_error"), "error")
        except Exception:
            return RepairOutcome(_closed("repair_error"), "error")
        finally:
            _active.reset(token)
    return run


@_single_repair
def improve_display(question,draft,*,review,context_sha256,store,proposer=None,max_steps=MAX_STEPS,
                    candidate_accept=None,repair_reported=False,candidate_precheck=None,review_budget=None):
    """Run base strict gate then bounded repair. Only a trusted host opts in.
    proposer is a candidate generator, never a validator. No arbitrary code,
    patch, new religious premise or source promotion is installed. The optional
    meter covers enrolled external hooks; candidate_precheck/candidate_accept
    are trusted local vetoes (Mizan supplies its own), never token services.
    """
    attempts=0
    from .mizan import ReviewBudget, Refusal
    try:
        if not _text(question) or not _text(draft) or type(review) is not dict or "enabled" in review or not _hex(context_sha256) or type(store) is not RepairStore or type(repair_reported) is not bool or type(max_steps) is not int or not 1<=max_steps<=MAX_STEPS or (proposer is not None and not callable(proposer)) or (candidate_accept is not None and not callable(candidate_accept)):
            return RepairOutcome(_closed("repair_config_invalid"),"invalid")
        if candidate_precheck is not None and not callable(candidate_precheck):
            return RepairOutcome(_closed("repair_config_invalid"),"invalid")
        if review_budget is not None:
            if type(review_budget) is not ReviewBudget:
                return RepairOutcome(_closed("review_meter_config"),"invalid")
            try:
                review_budget._validate(review, repair=True, proposer=proposer)
            except Refusal as exc:
                return RepairOutcome(_closed(str(exc)),"meter_refused")
        def meter_fault():
            if review_budget is None:
                return None
            status=review_budget.status
            return None if status=="ok" else status
        def meter_refusal():
            return RepairOutcome(_closed(meter_fault() or "review_usage_unverified"),"meter_refused",attempts)
        opts=review.copy()
        proof=opts.get("proof_catalogue")
        if type(proof) is not reviewed_proof.DualProofCatalogue or opts.get("require_reviewed_graph") is not True:
            return RepairOutcome(_closed("repair_strict_graph_required"),"invalid")
        verifier=opts.get("source_verifier")
        if verifier is not None and type(verifier) is not source_quorum.PinnedCatalogue:
            return RepairOutcome(_closed("repair_pinned_provenance_required"),"invalid")
        # No nested native proposal during a recursive repair.
        opts["propose"]=lambda _:None
        preflight=pub.review_preflight(question,opts)
        if preflight is not None:return RepairOutcome(_closed(preflight),"invalid")
        policy=policy_anchor.policy_sha256()
        binding=_binding(question,draft,opts,context_sha256,policy)
        report=store.report_snapshot(binding)
        if report is not None and (not repair_reported or candidate_accept is None or report[0]>=1_000_000):
            return RepairOutcome(_closed("repair_report_pending"),"recorded_not_repairable")
        def gate(text):
            if policy_anchor.policy_sha256()!=policy:return _closed("policy_drift")
            value=pub.decide_display(question,text,enabled=True,**opts)
            if policy_anchor.policy_sha256()!=policy:return _closed("policy_drift")
            return value
        initial=gate(draft)
        if meter_fault():return meter_refusal()
        if _binding(question,draft,opts,context_sha256,policy)!=binding:
            return RepairOutcome(_closed("context_drift"),"recorded_not_repairable")
        if initial.action in ("kept","corrected"):
            if store.is_quarantined(binding) or (initial.text is not None and store.is_quarantined(_binding(question,initial.text,opts,context_sha256,policy))):return RepairOutcome(_closed("repair_report_pending"),"recorded_not_repairable")
            return RepairOutcome(initial,"unchanged")
        if initial.action!="withheld":return RepairOutcome(_closed("repair_unavailable"),"unavailable")
        if initial.review_status not in SEMANTIC_ERRORS:return RepairOutcome(initial,"recorded_not_repairable")
        if report is not None:
            if initial.review_status not in CONFIRMED_REPORT_ERRORS:return RepairOutcome(_closed("repair_report_pending"),"recorded_not_repairable")
            cached=report[1]
        else:
            cached,quarantined=store.observe(binding)
            if quarantined:return RepairOutcome(initial,"recorded_not_repairable")
        current=draft;reason=initial.review_status;seen={_cycle_key(draft)}
        while attempts<max_steps:
            if cached is not None:
                candidate=cached;cached=None;from_cache=True;attempts+=1
            elif proposer is not None:
                from_cache=False
                if policy_anchor.policy_sha256()!=policy or _binding(question,draft,opts,context_sha256,policy)!=binding:
                    return RepairOutcome(_closed("policy_drift"),"recorded_not_repairable",attempts)
                if review_budget is not None and not review_budget._can_invoke(proposer):
                    return meter_refusal()
                if not store._budget(binding,limit=max_steps):
                    return RepairOutcome(_closed("repair_budget_exhausted"),"budget_exhausted",attempts)
                # Count a debited proposal even if the callback throws or cancels.
                attempts+=1
                candidate=proposer(RepairRequest(question,current,reason,attempts))
            else:break
            if meter_fault():return meter_refusal()
            if not _text(candidate) or _cycle_key(candidate) in seen:
                store.fail(binding,quarantine=from_cache or report is not None)
                return RepairOutcome(initial,"invalid_or_cycle",attempts)
            seen.add(_cycle_key(candidate))
            if _binding(question,draft,opts,context_sha256,policy)!=binding:
                return RepairOutcome(_closed("context_drift"),"recorded_not_repairable",attempts)
            candidate_key=_binding(question,candidate,opts,context_sha256,policy)
            if store.is_quarantined(candidate_key):
                store.fail(binding,quarantine=from_cache or report is not None)
                return RepairOutcome(initial,"candidate_report_pending",attempts)
            # A host-owned, local veto cannot confer approval. A candidate
            # that fails it cannot be published, hence no external review
            # is needed. The full gate and final check still run on passing text.
            if candidate_precheck is not None and candidate_precheck(candidate) is not True:
                if from_cache:store.discard_hint(binding,candidate)
                return RepairOutcome(_closed("candidate_precheck_refused"),"candidate_withheld",attempts)
            if meter_fault():return meter_refusal()
            decision=gate(candidate)
            if meter_fault():return meter_refusal()
            if _accepted(decision,candidate) and (candidate_accept is None or candidate_accept(candidate) is True):
                if meter_fault():return meter_refusal()
                if policy_anchor.policy_sha256()!=policy:return RepairOutcome(_closed("policy_drift"),"recorded_not_repairable",attempts)
                if _binding(question,draft,opts,context_sha256,policy)!=binding:
                    return RepairOutcome(_closed("context_drift"),"recorded_not_repairable",attempts)
                if report is not None:
                    learned=store.record_remedy(binding,candidate_key,candidate,expected_failures=report[0])
                    status="reported_revalidated_cache" if from_cache else "reported_repaired"
                else:
                    learned=store.learn(binding,candidate,candidate_key=candidate_key)
                    status="revalidated_cache" if from_cache else "repaired"
                if learned is None:return RepairOutcome(initial,"recorded_not_repairable",attempts)
                store._budget(binding, resolved=True)
                return RepairOutcome(replace(decision, action="corrected"),status,attempts,learned)
            if meter_fault():return meter_refusal()
            if report is not None:
                # A bad cached remedy must be revoked. For a fresh proposal,
                # leave the original report revision unchanged for a later try.
                if from_cache:store.fail(binding,quarantine=True)
            else:store.fail(binding,quarantine=from_cache)
            if from_cache:return RepairOutcome(initial,"cache_quarantined",attempts)
            if decision.action!="withheld" or decision.review_status not in SEMANTIC_ERRORS:return RepairOutcome(initial,"candidate_withheld",attempts)
            current=candidate;reason=decision.review_status
        return RepairOutcome(initial,"no_verified_repair",attempts)
    except Exception:
        if review_budget is not None and type(review_budget) is ReviewBudget and review_budget.status!="ok":
            return RepairOutcome(_closed(review_budget.status),"meter_refused",attempts)
        return RepairOutcome(_closed("repair_error"),"error",attempts)
