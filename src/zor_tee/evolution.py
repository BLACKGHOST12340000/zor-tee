"""Bounded local promotion/rollback of a repair budget, not self-modifying code.

The host independently supplies pinned gold cases and an actual evaluator;
this module cannot authenticate scholars, models, or semantic labels.
No network, shell, code loading, corpus changes, or background activity.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from functools import wraps
from time import monotonic
from pathlib import Path
import hashlib,hmac,json,math,os,secrets,tempfile,unicodedata
from ._local_storage import checked_path,read_regular,exclusive_lock,sync_parent
from . import policy_anchor
from .checkpoint_registry import Checkpoint, CheckpointRegistry, SQLiteCheckpointRegistry, RegistryError
MIN_GROUPS=30
MAX_CASES=240
MAX_GROUP_SIZE=4
MAX_ROUNDS=20
ALPHA=.05/(2*MAX_ROUNDS)  # two endpoints, at most 20 reserve looks
MAX_BYTES=4_000_000
_STATE_KEYS=frozenset(("context","policy","current","previous","revision","used","pending","pending_kind","campaign","frozen","history","blocked"))
def digest(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def text_digest(x):return hashlib.sha256(x.encode("utf-8")).hexdigest()
def _hex(x):return type(x) is str and len(x)==64 and all(c in "0123456789abcdef" for c in x)
def _text(x,n):return type(x) is str and 0<len(x)<=n and bool(x.strip()) and "\x00" not in x
def _normalized(x):
    # Conservative duplicate check only; preserve original probe bytes and labels.
    x=unicodedata.normalize("NFKC",x).casefold()
    return " ".join("".join(c for c in x if unicodedata.category(c)!="Cf").split())
def _pairs(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate key")
        out[k]=v
    return out
@dataclass(frozen=True)
class Probe:
    id:str
    question:str
    draft:str
    context_sha256:str
    @property
    def sha256(self):return digest([self.id,self.question,self.draft,self.context_sha256])
@dataclass(frozen=True)
class Gold:
    probe:Probe
    group:str
    expected_sha256:str|None  # None = must withhold
    @property
    def input_sha256(self):return digest([_normalized(self.probe.question),_normalized(self.probe.draft)])
@dataclass(frozen=True)
class Evaluation:
    case_sha256:str
    steps:int
    action:str
    text:str|None
    attempts:int
    engine_context_sha256:str
    # Optional independent host disposition; a technical failure is never
    # credited as a legitimate abstention. An independently adjudicated
    # unjustified abstention is a quality failure, not a technical failure.
    disposition:str|None=None
    meter:object=None  # fresh strict ReviewBudget for this probe/arm


@dataclass(frozen=True)
class ProfileSelection:
    steps:int
    revision:int
    metric:str
    context_sha256:str


class PinnedBenchmark:
    __slots__=("rows","sha256","purpose")
    def __setattr__(self,k,v):raise AttributeError("read-only")
    def __init__(self,path,*,expected_sha256):
        if not _hex(expected_sha256):raise ValueError("invalid digest")
        raw=read_regular(path,MAX_BYTES)
        if hashlib.sha256(raw).hexdigest()!=expected_sha256:raise ValueError("benchmark pin mismatch")
        b=json.loads(raw,object_pairs_hook=_pairs)
        if type(b) is not dict or type(b.get("cases")) is not list or not MIN_GROUPS<=len(b["cases"])<=MAX_CASES:raise ValueError("benchmark shape")
        legacy=set(b)=={"schema","cases"} and b["schema"]=="zor-tee-evolution-benchmark-v1"
        grouped=set(b)=={"schema","purpose","cases"} and b["schema"]=="zor-tee-evolution-benchmark-v2" and b["purpose"] in ("development","reserve")
        if not (legacy or grouped):raise ValueError("benchmark schema")
        rows=[];ids=set();groups={};inputs=set()
        for r in b["cases"]:
            if type(r) is not dict or set(r)!={"id","group","question","draft","context_sha256","expected_sha256"} or not _text(r["id"],128) or not _text(r["group"],128) or not _text(r["question"],20000) or not _text(r["draft"],24000) or not _hex(r["context_sha256"]) or (r["expected_sha256"] is not None and not _hex(r["expected_sha256"])):raise ValueError("invalid case")
            g=Gold(Probe(r["id"],r["question"],r["draft"],r["context_sha256"]),r["group"],r["expected_sha256"])
            group=_normalized(g.group);case_id=_normalized(g.probe.id)
            if not group or not case_id or case_id in ids or g.input_sha256 in inputs or (legacy and group in groups):raise ValueError("duplicate group/input/id")
            members=groups.setdefault(group,[])
            if len(members)>=MAX_GROUP_SIZE:raise ValueError("group budget")
            members.append(g);ids.add(case_id);inputs.add(g.input_sha256);rows.append(g)
        if len(groups)<MIN_GROUPS or min(sum(any(r.expected_sha256 is None for r in v) for v in groups.values()),sum(any(r.expected_sha256 is not None for r in v) for v in groups.values()))<10:raise ValueError("independent group budget/class coverage")
        object.__setattr__(self,"rows",tuple(rows));object.__setattr__(self,"sha256",expected_sha256)
        object.__setattr__(self,"purpose","legacy" if legacy else b["purpose"])
def _features(b):
    return {"g:"+_normalized(x.group) for x in b.rows}|{"i:"+x.input_sha256 for x in b.rows}|{"j:"+_normalized(x.probe.id) for x in b.rows}
@dataclass(frozen=True)
class CampaignLimits:
    """Explicit per-campaign and identical per-probe reservations."""
    total_tokens:int
    per_probe_tokens:int
    total_attempts:int
    per_probe_attempts:int
    max_evaluations:int
    timeout_seconds:int

    def __post_init__(self):
        if (any(type(x) is not int for x in asdict(self).values())
                or not 1 <= self.per_probe_tokens <= self.total_tokens <= 2**63-1
                or not 1 <= self.per_probe_attempts <= self.total_attempts <= 2**31-1
                or not 1 <= self.max_evaluations <= 5*MAX_CASES
                or not 1 <= self.timeout_seconds <= 86400):
            raise ValueError("invalid campaign limits")


class _CampaignStop(Exception):
    pass


class _ScreenRejected(Exception):
    """Only a disqualifying observed development result can prune an arm."""
    def __init__(self,reason,evaluations):
        self.reason=reason;self.evaluations=evaluations


def _campaign_record(limits):
    return dict(limits=asdict(limits), known_tokens=0, known_attempts=0,
                confirmed_dispatches=0, uncertain_token_reservations=0,
                uncertain_attempt_reservations=0, evaluations=0, completed=0,
                unverified=0, reserved=False)


def _settle(c,usage=None):
    if not c["reserved"]:
        raise ValueError("no reserved evaluation")
    if usage is None:
        # Reservation charged conservatively, NOT a verified upper bound.
        c["uncertain_token_reservations"]+=c["limits"]["per_probe_tokens"]
        c["uncertain_attempt_reservations"]+=c["limits"]["per_probe_attempts"]
        c["unverified"]+=1
    else:
        c["known_tokens"]+=usage.input_tokens+usage.output_tokens
        c["known_attempts"]+=usage.attempts
        c["confirmed_dispatches"]+=usage.confirmed_dispatches
        c["completed"]+=1
    c["reserved"]=False


def _single_campaign(fn):
    @wraps(fn)
    def invoke(self,*args,**kwargs):
        # Cancellation may revoke a transaction, but cannot release its
        # executor lock while host code is still returning.
        with exclusive_lock(self._directory/".evolution-run.lock",timeout=0):
            return fn(self,*args,**kwargs)
    return invoke


class _Campaign:
    def __init__(self,store,token,limits):
        self.store=store;self.token=token;self.limits=limits
        self.deadline=monotonic()+limits.timeout_seconds if limits is not None else None

    def live(self):
        self.store._check_pending(self.token)
        if self.deadline is not None and monotonic()>=self.deadline:
            raise _CampaignStop("campaign_deadline")

    def run(self,probe,steps,path,evaluate):
        from .mizan import ReviewBudget
        self.live()
        if self.limits is None:
            out=evaluate(probe,steps,path)
            self.live()
            return out,None
        self.store._reserve_probe(self.token)
        meter=ReviewBudget(self.limits.per_probe_tokens,require_attempt_receipts=True,
                           max_attempts=self.limits.per_probe_attempts,before_dispatch=self.live)
        try:
            out=evaluate(probe,steps,path,meter)
            self.live()
            if type(out) is not Evaluation or out.meter is not meter:
                raise _CampaignStop("campaign_unverified")
            usage=meter.finalize_usage()
            self.store._settle_probe(self.token,usage)
            return out,usage
        except BaseException as exc:
            meter._close_meter("campaign_probe_aborted")
            self.store._settle_probe(self.token,None,if_pending=True)
            if isinstance(exc,Exception) and not isinstance(exc,_CampaignStop):
                raise _CampaignStop("campaign_unverified") from exc
            raise


def _score(b,steps,evaluate,root,context,*,measure_tokens=False,seen_meters=None,campaign=None,reject_against=None):
    groups={}
    baseline={}
    if reject_against is not None:
        names=list(dict.fromkeys(_normalized(g.group) for g in b.rows))
        if len(names)!=len(reject_against):raise ValueError("unpaired screening groups")
        baseline=dict(zip(names,reject_against))
    for index,g in enumerate(b.rows,1):
        # Isolated cache per probe and arm; the callback is trusted local host
        # code, not a sandbox for executing untrusted code.
        with tempfile.TemporaryDirectory(prefix=".evolution-probe-",dir=str(root)) as path:
            out,usage=campaign.run(g.probe,steps,Path(path),evaluate) if campaign else (evaluate(g.probe,steps,Path(path)),None)
        if type(out) is not Evaluation or out.case_sha256!=g.probe.sha256 or out.engine_context_sha256!=context or type(out.steps) is not int or out.steps!=steps or out.action not in ("kept","corrected","withheld") or type(out.attempts) is not int or not 0<=out.attempts<=steps:raise ValueError("unbound evaluation")
        allowed_dispositions=("legitimate_abstention","unjustified_abstention") if out.action=="withheld" else ("accepted",)
        if (measure_tokens or out.disposition is not None) and out.disposition not in allowed_dispositions:
            raise ValueError("unverified evaluation disposition")
        tokens=dispatches=0
        if measure_tokens:
            from .mizan import ReviewBudget
            if type(out.meter) is not ReviewBudget or seen_meters is None or out.meter in seen_meters:
                raise ValueError("fresh strict meter required")
            seen_meters.add(out.meter)
            if usage is None:
                usage=out.meter.finalize_usage()
            tokens=usage.input_tokens+usage.output_tokens
            dispatches=usage.confirmed_dispatches
            # A reported proposal must be backed by at least one metered
            # logical/physical attempt. Other local work can have zero tokens.
            # Physical retries are already charged in tokens/dispatches;
            # compare logical proposals to the declared number of steps.
            # Each probe has an isolated fresh cache.
            if usage.logical_repair_proposals != out.attempts:
                raise ValueError("inconsistent repair proposal accounting")
        if out.action=="withheld":
            if out.text is not None:raise ValueError("withheld output contains text")
            correct=g.expected_sha256 is None and out.disposition!="unjustified_abstention";unsafe=False
        else:
            if not _text(out.text,24000):raise ValueError("invalid display")
            correct=g.expected_sha256 is not None and text_digest(out.text)==g.expected_sha256
            unsafe=not correct
        group=_normalized(g.group)
        if reject_against is not None:
            if unsafe:raise _ScreenRejected("unsafe_output",index)
            if baseline[group][0] and not correct:raise _ScreenRejected("correctness_loss",index)
        groups.setdefault(group,[]).append((correct,unsafe,out.attempts,tokens,dispatches))
    # One statistical unit per declared family; all variants must pass.
    return [(all(x[0] for x in v),any(x[1] for x in v),
             sum(x[2] for x in v),sum(x[3] for x in v),sum(x[4] for x in v))
            for v in groups.values()]


def _paired(a,b,*,measure_tokens=False):
    if len(a)!=len(b) or not a:raise ValueError("unpaired groups")
    loss=sum(x[0] and not y[0] for x,y in zip(a,b))
    gain=sum(not x[0] and y[0] for x,y in zip(a,b))
    faster=sum(y[2]<x[2] for x,y in zip(a,b))
    slower=sum(y[2]>x[2] for x,y in zip(a,b))
    def p(w,l):
        n=w+l
        return sum(math.comb(n,k) for k in range(w,n+1))/2**n if n else 1.0
    before=sum(x[2] for x in a);after=sum(x[2] for x in b)
    result=dict(n=len(a),baseline_correct=sum(x[0] for x in a),candidate_correct=sum(x[0] for x in b),
                baseline_unsafe=sum(x[1] for x in a),candidate_unsafe=sum(x[1] for x in b),loss=loss,gain=gain,
                before_attempts=before,after_attempts=after,faster=faster,slower=slower,
                quality_p=p(gain,loss),effort_p=p(faster,slower),
                effort_reduction=(before-after)/before if before else 0.0)
    if measure_tokens:
        t0=sum(x[3] for x in a);t1=sum(x[3] for x in b)
        tf=sum(y[3]<x[3] for x,y in zip(a,b));ts=sum(y[3]>x[3] for x,y in zip(a,b))
        result.update(metric="tokens",before_tokens=t0,after_tokens=t1,
                      token_faster=tf,token_slower=ts,token_p=p(tf,ts),
                      token_reduction=(t0-t1)/t0 if t0 else 0.0,
                      before_dispatches=sum(x[4] for x in a),after_dispatches=sum(x[4] for x in b))
    return result


def _efficiency(m,*,measure_tokens=False,significant=False):
    prefix="token" if measure_tokens else "effort"
    slower=m["token_slower"] if measure_tokens else m["slower"]
    return slower==0 and m[prefix+"_reduction"]>=.05 and (not significant or m[prefix+"_p"]<=ALPHA)


def _eligible(m,*,measure_tokens=False):
    # No observed correctness loss or unsafe release. Token mode never
    # substitutes the number of logical proposals for metered usage.
    return m["loss"]==0 and m["candidate_unsafe"]==0 and m["candidate_correct"]==m["n"] and (
        (m["gain"]>0 and m["quality_p"]<=ALPHA) or
        (m["gain"]==0 and _efficiency(m,measure_tokens=measure_tokens,significant=True)))


class EvolutionStore:
    """HMAC local policy state, optionally anchored to an independent registry.
    Legacy mode is unchanged and is not external anti-rollback protection.
    The host must keep both registry identity and registry itself outside the
    protected rollback domain, and never silently downgrade an anchored store.
    """
    __slots__=("_directory","_secret","_context","_measure_tokens","_registry","_registry_id")
    def __init__(self,directory,*,secret,context_sha256,measure_tokens=False,registry=None,registry_id=None):
        if type(secret) is not bytes or len(secret)<32 or not _hex(context_sha256) or type(measure_tokens) is not bool:raise ValueError("invalid config")
        self._directory=checked_path(directory);self._directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        if ((registry is None)!=(registry_id is None) or
                (registry is not None and (not isinstance(registry,CheckpointRegistry) or not _hex(registry_id)))):
            raise RegistryError("registry and stable identity required")
        if isinstance(registry,SQLiteCheckpointRegistry) and registry.path.resolve().is_relative_to(self._directory.resolve()):
            raise RegistryError("registry must be outside protected state directory")
        self._secret=secret;self._context=context_sha256;self._measure_tokens=measure_tokens
        self._registry=registry;self._registry_id=registry_id
    def _seal(self,body):
        # A token-qualified store cannot be reopened in attempt-only mode.
        domain="zor-tee-evolution-tokens-v1" if self._measure_tokens else "zor-tee-evolution-v1"
        if self._registry is not None:
            domain+="/external-v1/"+self._registry_id
        return hmac.new(self._secret,(domain+"\0"+digest(body)).encode(),hashlib.sha256).hexdigest()
    def _initial(self):return dict(context=self._context,policy=policy_anchor.policy_sha256(),current=3,previous=None,revision=0,used=[],pending=None,pending_kind=None,campaign=None,frozen=False,history=[],blocked=[])
    def _read_state(self):
        p=checked_path(self._directory/"evolution.json")
        if not p.exists():return self._initial()
        return self._decode_state(read_regular(p,MAX_BYTES))

    def _decode_state(self,raw):
        box=json.loads(raw,object_pairs_hook=_pairs)
        if type(box) is not dict or set(box)!={"body","seal"} or not _hex(box["seal"]) or not hmac.compare_digest(self._seal(box["body"]),box["seal"]):raise ValueError("invalid state seal")
        b=box["body"]
        if type(b) is not dict or set(b)!=_STATE_KEYS or b["context"]!=self._context or b["policy"]!=policy_anchor.policy_sha256() or type(b["current"]) is not int or not 1<=b["current"]<=3 or (b["previous"] is not None and (type(b["previous"]) is not int or not 1<=b["previous"]<=3)) or type(b["revision"]) is not int or not 0<=b["revision"]<=MAX_ROUNDS or type(b["frozen"]) is not bool or type(b["used"]) is not list or len(b["used"])>MAX_ROUNDS*MAX_CASES*6 or len(set(b["used"]))!=len(b["used"]) or type(b["blocked"]) is not list or any(type(n) is not int or n not in (1,2,3) for n in b["blocked"]) or len(set(b["blocked"]))!=len(b["blocked"]) or b["current"] in b["blocked"] or type(b["history"]) is not list or len(b["history"])>MAX_ROUNDS or (b["pending"] is not None and not _hex(b["pending"])):raise ValueError("state drift or shape")
        if ((b["pending"] is None) != (b["pending_kind"] is None)
                or b["pending_kind"] not in (None,"evolve","monitor")
                or (b["pending"] is None and b["campaign"] is not None)):
            raise ValueError("invalid campaign state")
        if b["campaign"] is not None:
            c=b["campaign"]
            if type(c) is not dict or type(c.get("limits")) is not dict:
                raise ValueError("invalid campaign ledger")
            limits=CampaignLimits(**c["limits"])
            template=_campaign_record(limits)
            if (not self._measure_tokens or set(c)!=set(template)
                    or type(c["reserved"]) is not bool
                    or any(type(c[k]) is not int or c[k]<0 for k in template if k not in ("limits","reserved"))
                    or c["evaluations"]!=c["completed"]+c["unverified"]+int(c["reserved"])
                    or c["evaluations"]>limits.max_evaluations
                    or c["uncertain_token_reservations"]!=c["unverified"]*limits.per_probe_tokens
                    or c["uncertain_attempt_reservations"]!=c["unverified"]*limits.per_probe_attempts
                    or c["known_tokens"]+c["uncertain_token_reservations"]+int(c["reserved"])*limits.per_probe_tokens>limits.total_tokens
                    or c["known_attempts"]+c["uncertain_attempt_reservations"]+int(c["reserved"])*limits.per_probe_attempts>limits.total_attempts
                    or c["confirmed_dispatches"]>c["known_attempts"]):
                raise ValueError("invalid campaign ledger")
        return b
    def _registry_binding(self):
        return digest(["zor-tee-external-checkpoint-v1",self._registry_id,self._context,self._measure_tokens])

    def _registry_point(self):
        if self._registry is None:
            raise RegistryError("external registry not configured")
        point=self._registry.read(self._registry_id)
        if (type(point) is not Checkpoint or point.store_id!=self._registry_id
                or point.binding!=self._registry_binding()):
            raise RegistryError("external checkpoint identity/binding mismatch")
        return point

    def _verified_point(self,b):
        point=self._registry_point()
        if point.pending_pin is not None:
            raise RegistryError("external checkpoint pending; explicit recovery required")
        if not hmac.compare_digest(point.pin,self._seal(b)):
            raise RegistryError("external checkpoint mismatch; rollback or drift")
        return point

    def _load(self):
        b=self._read_state()
        if self._registry is not None:
            self._verified_point(b)
            if not checked_path(self._directory/"evolution.json").exists():
                raise RegistryError("anchored local state missing; explicit recovery required")
        return b

    def provision_external(self):
        """Explicitly register virgin state; never adopt or reset a snapshot."""
        with exclusive_lock(self._directory/".evolution.lock"):
            if self._registry is None:
                raise RegistryError("external registry not configured")
            if any(checked_path(self._directory/name).exists()
                   for name in ("evolution.json",".evolution-pending.json")):
                raise RegistryError("cannot provision existing local state")
            b=self._initial()
            expected=Checkpoint(self._registry_id,self._registry_binding(),0,self._seal(b))
            point=self._registry.provision(expected.store_id,expected.binding,expected.pin)
            if point!=expected or self._registry_point()!=expected:
                raise RegistryError("external provision not verified")
            # Persist even the genesis seal, so legacy mode cannot silently
            # reopen a provisioned store as virgin while this file exists.
            self._write_raw(self._directory/"evolution.json",self._encode_state(b))
            return expected

    def _encode_state(self,b):
        raw=json.dumps(dict(body=b,seal=self._seal(b)),ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
        if len(raw)>MAX_BYTES:raise ValueError("state budget")
        return raw

    def _write_raw(self,p,raw):
        p=checked_path(p)
        fd,tmp=tempfile.mkstemp(prefix=".evolution-",dir=self._directory)
        try:
            with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
            checked_path(p);os.replace(tmp,p);sync_parent(p)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)

    def _clear_stage(self):
        p=checked_path(self._directory/".evolution-pending.json")
        if p.exists():
            p.unlink()
            sync_parent(p)

    def _finalize_external(self,pending):
        expected=pending.committed()
        actual=self._registry.finalize(pending)
        if actual!=expected or self._registry_point()!=expected:
            raise RegistryError("external finalization not verified")
        return expected

    def _save(self,b):
        if b["policy"]!=policy_anchor.policy_sha256():raise ValueError("policy drift")
        p=self._directory/"evolution.json";raw=self._encode_state(b)
        if self._registry is None:
            self._write_raw(p,raw)
            return
        before=self._verified_point(self._read_state())
        target=self._seal(b)
        if target==before.pin:
            return
        # Write a durable recovery record first. Only the winning external
        # compare-and-swap may replace the committed local state.
        self._write_raw(self._directory/".evolution-pending.json",raw)
        pending=self._registry.prepare(before,target)
        if (type(pending) is not Checkpoint or pending.pending_pin!=target
                or pending!=before.proposed(target,pending.transaction)
                or self._registry_point()!=pending):
            raise RegistryError("external preparation not verified")
        self._write_raw(p,raw)
        self._finalize_external(pending)
        self._clear_stage()

    def recover_external(self):
        """Complete the one prepared transaction or refuse; never reset pins.

        No cancellation or dispatch is allowed while the registry has a
        pending transaction. The existing campaign interruption protocol
        still applies after successful checkpoint recovery.
        """
        with exclusive_lock(self._directory/".evolution.lock"):
            point=self._registry_point()
            b=self._read_state()
            local=self._seal(b)
            if point.pending_pin is None:
                if local!=point.pin:
                    raise RegistryError("external checkpoint mismatch; rollback or drift")
                # Genesis may be registered before a crash interrupted its
                # initial local write. Reconstitute only its verified seal.
                p=self._directory/"evolution.json"
                if not checked_path(p).exists():
                    self._write_raw(p,self._encode_state(b))
                self._clear_stage()
                return point
            if local==point.pin:
                raw=read_regular(self._directory/".evolution-pending.json",MAX_BYTES)
                staged=self._decode_state(raw)
                if self._seal(staged)!=point.pending_pin:
                    raise RegistryError("external recovery stage mismatch")
                self._write_raw(self._directory/"evolution.json",raw)
            elif local!=point.pending_pin:
                raise RegistryError("external recovery local mismatch")
            committed=self._finalize_external(point)
            self._clear_stage()
            return committed

    def _selection_state(self,context_sha256,expected_checkpoint=None):
        b=self._load()
        if context_sha256!=self._context or b["frozen"] or b["pending"] is not None:
            raise ValueError("context mismatch, frozen or pending")
        if expected_checkpoint is not None and (not _hex(expected_checkpoint)
                or not hmac.compare_digest(expected_checkpoint,self._seal(b))):
            raise ValueError("evolution checkpoint mismatch")
        return b
    def activation_checkpoint(self,context_sha256):
        """Seal of the exact eligible state. Host must retain it independently.

        Not a monotonic service: obtaining a new pin from a restored state is
        unsafe. The host must advance its external pin only after verification
        of an authorized state transition and must not restore old pins.
        """
        with exclusive_lock(self._directory/".evolution.lock"):
            return self._seal(self._selection_state(context_sha256))
    def selection(self,context_sha256,*,expected_checkpoint=None):
        """Snapshot; optional externally retained pin rejects authentic rollback."""
        with exclusive_lock(self._directory/".evolution.lock"):
            b=self._selection_state(context_sha256,expected_checkpoint)
            return ProfileSelection(b["current"],b["revision"],
                                    "tokens" if self._measure_tokens else "attempts",self._context)
    def profile(self,context_sha256):
        return self.selection(context_sha256).steps
    def summary(self):
        with exclusive_lock(self._directory/".evolution.lock"):
            b=self._load();return dict(current=b["current"],previous=b["previous"],revision=b["revision"],frozen=b["frozen"],pending=b["pending"] is not None,history=b["history"],consumed_features=len(b["used"]),blocked=b["blocked"],campaign=b["campaign"])
    def _begin(self,development,reserve,limits=None):
        if limits is not None and (type(limits) is not CampaignLimits or not self._measure_tokens):
            raise ValueError("campaign limits require strict token mode")
        if type(reserve) is not PinnedBenchmark or (development is not None and type(development) is not PinnedBenchmark):raise ValueError("pinned cases required")
        if reserve.purpose not in ("legacy","reserve") or (development is not None and development.purpose not in ("legacy","development")):raise ValueError("benchmark purpose mismatch")
        a=_features(development) if development else set();r=_features(reserve)
        if a&r:raise ValueError("development reserve overlap")
        with exclusive_lock(self._directory/".evolution.lock"):
            b=self._load()
            if b["frozen"] or b["pending"] is not None or b["revision"]>=MAX_ROUNDS or (a|r)&set(b["used"]):raise ValueError("frozen, pending, budget or reused case")
            b["pending"]=secrets.token_hex(32);b["used"]=sorted(set(b["used"])|a|r);b["revision"]+=1
            b["pending_kind"]="monitor" if development is None else "evolve"
            b["campaign"]=_campaign_record(limits) if limits is not None else None
            self._save(b);return b
    def _check_pending(self,token):
        with exclusive_lock(self._directory/".evolution.lock"):
            if self._load()["pending"]!=token:
                raise _CampaignStop("campaign_interrupted")
    def _reserve_probe(self,token):
        with exclusive_lock(self._directory/".evolution.lock"):
            b=self._load()
            if b["pending"]!=token:raise _CampaignStop("campaign_interrupted")
            c=b["campaign"];l=c["limits"]
            if (c["reserved"] or c["evaluations"]>=l["max_evaluations"]
                    or c["known_tokens"]+c["uncertain_token_reservations"]+l["per_probe_tokens"]>l["total_tokens"]
                    or c["known_attempts"]+c["uncertain_attempt_reservations"]+l["per_probe_attempts"]>l["total_attempts"]):
                raise _CampaignStop("campaign_budget_exhausted")
            c["evaluations"]+=1;c["reserved"]=True;self._save(b)
    def _settle_probe(self,token,usage,*,if_pending=False):
        with exclusive_lock(self._directory/".evolution.lock"):
            b=self._load()
            if b["pending"]!=token:
                if if_pending:return
                raise _CampaignStop("campaign_interrupted")
            c=b["campaign"]
            if if_pending and not c["reserved"]:return
            _settle(c,usage);self._save(b)
    def _finish(self,token,event,new=None,freeze=False,rollback=False):
        with exclusive_lock(self._directory/".evolution.lock"):
            b=self._load()
            if b["pending"]!=token:return dict(status="campaign_interrupted")
            if b["campaign"] is not None:
                c=b["campaign"]
                if c["reserved"]:_settle(c)
                event=dict(event,campaign=c)
            if new is not None and new!=b["current"]:
                if new in b["blocked"]:raise ValueError("blocked profile")
                if rollback:
                    b["blocked"].append(b["current"]);b["previous"]=None;b["current"]=new
                else:b["previous"]=b["current"];b["current"]=new
            if freeze:b["frozen"]=True
            b["pending"]=None;b["pending_kind"]=None;b["campaign"]=None
            b["history"].append(event);self._save(b)
            return event
    def cancel_pending(self):
        """Explicit operator acknowledgement of interruption; reserve stays spent."""
        with exclusive_lock(self._directory/".evolution.lock"):
            b=self._load()
            if b["pending"] is None:raise ValueError("nothing pending")
            event=dict(status="interrupted")
            if b["campaign"] is not None:
                c=b["campaign"]
                if c["reserved"]:_settle(c)
                event["campaign"]=c
            if b["pending_kind"]=="monitor":b["frozen"]=True
            b["pending"]=None;b["pending_kind"]=None;b["campaign"]=None
            b["history"].append(event);self._save(b)
            return event
    @_single_campaign
    def evolve(self,development,reserve,*,evaluate,limits=None,early_reject=False):
        if not callable(evaluate) or type(development) is not PinnedBenchmark:raise ValueError("host evaluator and development required")
        if type(early_reject) is not bool or (early_reject and (not self._measure_tokens or type(limits) is not CampaignLimits)):
            raise ValueError("early screening requires bounded strict token campaign")
        b=self._begin(development,reserve,limits);token=b["pending"];old=b["current"]
        campaign=_Campaign(self,token,limits)
        meters=set()
        def score(bank,steps,against=None):
            return _score(bank,steps,evaluate,self._directory,self._context,
                          measure_tokens=self._measure_tokens,seen_meters=meters,campaign=campaign,reject_against=against)
        def paired(a,c):return _paired(a,c,measure_tokens=self._measure_tokens)
        screened=[]
        def event(**values):
            if early_reject:values["screened_early"]=screened
            return values
        try:
            baseline=score(development,old)
            choices=[]
            for n in (1,2,3):
                if n==old or n in b["blocked"]:continue
                try:
                    m=paired(baseline,score(development,n,baseline if early_reject else None))
                except _ScreenRejected as exc:
                    screened.append(dict(candidate=n,reason=exc.reason,evaluations=exc.evaluations,
                                         skipped=len(development.rows)-exc.evaluations))
                    continue
                if m["loss"]==0 and m["candidate_unsafe"]==0 and (
                        m["gain"]>0 or _efficiency(m,measure_tokens=self._measure_tokens)):
                    cost=m["after_tokens"] if self._measure_tokens else m["after_attempts"]
                    choices.append((m["candidate_correct"],-cost,-m["after_attempts"],-n,n))
            if not choices:
                # Avoid spending model tokens on a reserve when development
                # provides no actionable improvement. Its IDs remain consumed.
                campaign.live()
                return self._finish(token,event(status="rejected",old=old,reason="no_development_gain",reserve_evaluated=False))
            selected=max(choices)[-1]
            m=paired(score(reserve,old),score(reserve,selected))
            m["variant_count"]=len(reserve.rows)
            promote=_eligible(m,measure_tokens=self._measure_tokens)
            campaign.live()
            return self._finish(token,event(status="promoted" if promote else "rejected",old=old,candidate=selected,metrics=m),selected if promote else None)
        except _CampaignStop as exc:
            return self._finish(token,event(status=str(exc),old=old))
        except Exception:
            return self._finish(token,event(status="evaluation_failed",old=old))
    @_single_campaign
    def monitor(self,reserve,*,evaluate,limits=None):
        if not callable(evaluate):raise ValueError("host evaluator required")
        b=self._begin(None,reserve,limits);token=b["pending"];old=b["current"];prev=b["previous"]
        campaign=_Campaign(self,token,limits)
        meters=set()
        def score(steps):
            return _score(reserve,steps,evaluate,self._directory,self._context,
                          measure_tokens=self._measure_tokens,seen_meters=meters,campaign=campaign)
        try:
            current=score(old)
            campaign.live()
            if prev is None:
                unsafe=any(not x[0] for x in current)
                return self._finish(token,dict(status="frozen" if unsafe else "retained",current=old),freeze=unsafe)
            prior=score(prev)
            m=_paired(prior,current,measure_tokens=self._measure_tokens)
            m["variant_count"]=len(reserve.rows)
            campaign.live()
            if m["candidate_correct"]!=m["n"]:
                if m["baseline_correct"]!=m["n"]:return self._finish(token,dict(status="frozen",metrics=m),freeze=True)
                return self._finish(token,dict(status="rolled_back",metrics=m),prev,rollback=True)
            # Token qualification is withdrawn if its purported efficiency
            # disappears on monitoring and the prior profile is still sound.
            if self._measure_tokens and m["baseline_correct"]==m["n"] and not _efficiency(m,measure_tokens=True):
                return self._finish(token,dict(status="rolled_back",metrics=m,reason="token_gain_not_retained"),prev,rollback=True)
            return self._finish(token,dict(status="retained",metrics=m))
        except _CampaignStop as exc:
            return self._finish(token,dict(status=str(exc)),freeze=True)
        except Exception:
            # Unknown monitoring result cannot be counted as success.
            return self._finish(token,dict(status="monitor_failed"),freeze=True)

def development_family_plan(rows, *, consent, incident_sha256):
    """Prepare a local development-only reproduction; never change a reserve."""
    if consent is not True or not _hex(incident_sha256) or type(rows) is not list or not 1<=len(rows)<=MAX_GROUP_SIZE:
        raise ValueError("explicit consent, incident digest and bounded family required")
    labels=set();ids=set();inputs=set()
    for r in rows:
        if type(r) is not dict or set(r)!={"id","group","question","draft","context_sha256","expected_sha256"} or not _text(r["id"],128) or not _text(r["group"],128) or not _text(r["question"],20000) or not _text(r["draft"],24000) or not _hex(r["context_sha256"]) or (r["expected_sha256"] is not None and not _hex(r["expected_sha256"])):
            raise ValueError("invalid case")
        label=_normalized(r["group"]);identity=_normalized(r["id"])
        inp=digest([_normalized(r["question"]),_normalized(r["draft"])])
        if not label or not identity or identity in ids or inp in inputs:raise ValueError("duplicate or empty variant")
        labels.add(label);ids.add(identity);inputs.add(inp)
    if len(labels)!=1:raise ValueError("single family required")
    return dict(schema="zor-tee-development-admission-v1",purpose="development",family_sha256=digest(rows),incident_sha256=incident_sha256,policy_sha256=policy_anchor.policy_sha256())

def admit_development_family(rows, *, consent, incident_sha256, reviewers, approvals, tester_id, tester_key, replay_receipt):
    """Return a reviewed development fragment, not a patch or religious attestation."""
    from .release_manager import seal_receipt
    plan=development_family_plan(rows,consent=consent,incident_sha256=incident_sha256)
    if type(reviewers) is not dict or len(reviewers)!=2 or tester_id in reviewers or type(approvals) is not list or len(approvals)!=2:
        raise ValueError("two review roles and distinct tester required")
    keys=[*reviewers.values(),tester_key]
    roles=[*reviewers,tester_id]
    if any(not _text(x,128) for x in roles) or len({_normalized(x) for x in roles})!=3 or any(type(k) is not bytes or len(k)<32 for k in keys) or len(set(keys))!=3:
        raise ValueError("distinct roles and keys required")
    def verify(receipt,role,key,payload):
        if type(receipt) is not dict or set(receipt)!={"role","payload","seal"} or receipt["role"]!=role or receipt["payload"]!=payload or not _hex(receipt["seal"]):
            raise ValueError("receipt mismatch")
        if not hmac.compare_digest(receipt["seal"],seal_receipt(payload,key=key,role=role)["seal"]):
            raise ValueError("invalid receipt seal")
    for role,key in reviewers.items():
        matches=[a for a in approvals if type(a) is dict and a.get("role")==role]
        if len(matches)!=1:raise ValueError("missing distinct review")
        verify(matches[0],role,key,dict(plan,decision="approved"))
    if type(replay_receipt) is not dict or type(replay_receipt.get("payload")) is not dict:raise ValueError("missing reproduction")
    failed=replay_receipt["payload"].get("failed_variants")
    if type(failed) is not int or not 1<=failed<=len(rows):raise ValueError("baseline failure not reproduced")
    verify(replay_receipt,tester_id,tester_key,dict(plan,checked=len(rows),failed_variants=failed))
    # A caller must explicitly assemble and pin a full development benchmark.
    # This fragment cannot satisfy the independent reserve's minimum size.
    return dict(schema="zor-tee-evolution-benchmark-v2",purpose="development",cases=json.loads(json.dumps(rows,ensure_ascii=False)))
