"""Opt-in, offline exchange of reports about PUBLIC fixture cases only.

Reports are untrusted observations, never gold labels, votes, or instructions.
No network, raw conversations, installation IDs, local policy/tuning hashes,
arbitrary code, or automatic modifications. The host chooses public pins and
a trusted replay evaluator; approval and releases are separate workflows.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib,hmac,json,os,tempfile
from pathlib import Path
from types import MappingProxyType
from ._local_storage import checked_path,read_regular,exclusive_lock,SnapshotWriter,flush_file
MAX_BANK=2_000_000;MAX_FIXTURES=512;MAX_PACKET=1024;MAX_REPORTS=256;MAX_STATE=512_000
STATES=frozenset(("supported","contradicted","unclear","withheld"))
OBSERVED=STATES|{"error"}
FAMILIES=frozenset(("llama","qwen","mistral","gemma","deepseek","gpt","claude","other","unknown"))
def _bytes(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")
def _sha(data):return hashlib.sha256(data).hexdigest()
def _hex(s):return type(s) is str and len(s)==64 and all(c in "0123456789abcdef" for c in s)
def _pairs(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate key")
        out[k]=v
    return out
def _constant(_):raise ValueError("nonfinite JSON")
def _parse(raw,limit):
    if type(raw) is not bytes or not 1<=len(raw)<=limit:raise ValueError("packet budget")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=_pairs,parse_constant=_constant)
def _text(x,n):return type(x) is str and 0<len(x)<=n and bool(x.strip()) and "\x00" not in x
@dataclass(frozen=True)
class PublicFixture:
    index:int
    context:str
    proposition:str
    expected:str
    language:str
    @property
    def sha256(self):return _sha(_bytes([self.index,self.context,self.proposition,self.expected,self.language]))
class PublicFixtureBank:
    __slots__=("cases","sha256")
    def __setattr__(self,k,v):raise AttributeError("bank read-only")
    def __init__(self,path,*,expected_sha256):
        raw=read_regular(path,MAX_BANK)
        if not _hex(expected_sha256) or _sha(raw)!=expected_sha256:raise ValueError("public fixture pin mismatch")
        b=_parse(raw,MAX_BANK)
        if type(b) is not dict or set(b)!={"schema","cases"} or b["schema"]!="zor-tee-public-incident-bank-v1" or type(b["cases"]) is not list or not 1<=len(b["cases"])<=MAX_FIXTURES:raise ValueError("fixture schema")
        cases=[];seen=set()
        for i,r in enumerate(b["cases"]):
            if type(r) is not dict or set(r)!={"context","proposition","expected","language"} or not _text(r["context"],6000) or not _text(r["proposition"],2000) or type(r["expected"]) is not str or r["expected"] not in STATES or type(r["language"]) is not str or r["language"] not in ("fr","en","ar"):raise ValueError("invalid fixture")
            key=(r["context"],r["proposition"])
            if key in seen:raise ValueError("duplicate fixture")
            seen.add(key);cases.append(PublicFixture(i,**r))
        object.__setattr__(self,"cases",tuple(cases));object.__setattr__(self,"sha256",expected_sha256)
    def get(self,index):
        if type(index) is not int or not 0<=index<len(self.cases):raise ValueError("unknown fixture")
        return self.cases[index]
@dataclass(frozen=True)
class ReplayResult:
    status:str
    observed:str|None=None
class IncidentExchange:
    """Only public fixture and RELEASE pins, explicitly approved by the host."""
    __slots__=("bank","releases")
    def __setattr__(self,k,v):raise AttributeError("exchange read-only")
    def __init__(self,bank,*,public_releases):
        if type(bank) is not PublicFixtureBank or type(public_releases) not in (tuple,list,frozenset,set) or not 1<=len(public_releases)<=32 or not all(_hex(v) for v in public_releases):raise ValueError("public release pins required")
        object.__setattr__(self,"bank",bank);object.__setattr__(self,"releases",frozenset(public_releases))
    def _validate(self,p):
        if type(p) is not dict or set(p)!={"schema","bank","release","fixture","family","observed"} or p["schema"]!="zor-tee-incident-v1" or p["bank"]!=self.bank.sha256 or not _hex(p["release"]) or p["release"] not in self.releases or type(p["family"]) is not str or p["family"] not in FAMILIES or type(p["observed"]) is not str or p["observed"] not in OBSERVED:raise ValueError("invalid incident")
        fixture=self.bank.get(p["fixture"])
        if p["observed"]==fixture.expected:raise ValueError("no mismatch")
        return p
    def export(self,*,fixture,release,family="unknown",observed,consent=False):
        if consent is not True:raise ValueError("explicit export consent required")
        packet=dict(schema="zor-tee-incident-v1",bank=self.bank.sha256,release=release,fixture=fixture,family=family,observed=observed)
        return _bytes(self._validate(packet))
    def parse(self,raw):
        return MappingProxyType(self._validate(_parse(raw,MAX_PACKET)))
    def replay(self,raw,*,evaluate):
        """Reproduce with a trusted host callback, not code from the packet.
        No caller-provided expected answer or source mutation. Reports are
        hypotheses; even reproduced errors need independent expert review.
        """
        p=self.parse(raw)
        if not callable(evaluate):raise ValueError("trusted evaluator required")
        f=self.bank.get(p["fixture"])
        # The callback never receives the expected label or the reported state.
        try:
            actual=evaluate(f.index,f.context,f.proposition,f.language,p["release"],p["family"])
            if type(actual) is not str or actual not in OBSERVED or actual=="error":return ReplayResult("inconclusive")
        except Exception:return ReplayResult("inconclusive")
        if actual==f.expected:return ReplayResult("not_reproduced",actual)
        return ReplayResult("reproduced" if actual==p["observed"] else "different_failure",actual)
class IncidentInbox:
    """Bounded quarantined report store, unrelated to MIZAN learning state.
    No votes, ranks, or automatic actions. HMAC detects local tampering, not
    sender identity, honest reports, encryption or rollback of signed state.
    """
    def __init__(self,directory,*,exchange,secret):
        if type(exchange) is not IncidentExchange or type(secret) is not bytes or len(secret)<32:raise ValueError("invalid inbox configuration")
        self.directory=checked_path(directory);self.directory.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.exchange=exchange;self.secret=secret;self.writer=SnapshotWriter()
    def _seal(self,rows):return hmac.new(self.secret,b"zor-tee-incident-inbox-v1\0"+_bytes(rows),hashlib.sha256).hexdigest()
    def _load(self):
        p=checked_path(self.directory/"inbox.json")
        if not p.exists():return {}
        box=_parse(read_regular(p,MAX_STATE),MAX_STATE)
        if type(box) is not dict or set(box)!={"reports","seal"} or type(box["reports"]) is not dict or len(box["reports"])>MAX_REPORTS or not _hex(box["seal"]) or not hmac.compare_digest(self._seal(box["reports"]),box["seal"]):raise ValueError("inbox integrity")
        for k,r in box["reports"].items():
            if not _hex(k) or _sha(_bytes(self.exchange._validate(r)))!=k:raise ValueError("invalid stored report")
        return box["reports"]
    def _save(self,rows):
        p=checked_path(self.directory/"inbox.json");raw=_bytes(dict(reports=rows,seal=self._seal(rows)))
        if len(raw)>MAX_STATE:raise ValueError("inbox size")
        self.writer.require_ready()
        fd,tmp=tempfile.mkstemp(prefix=".inbox-",dir=self.directory)
        try:
            with os.fdopen(fd,"wb") as stream:stream.write(raw);flush_file(stream)
            self.writer.replace(tmp,p)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    def ingest(self,raw):
        p=dict(self.exchange.parse(raw));key=_sha(_bytes(p))
        with exclusive_lock(self.directory/".inbox.lock"):
            rows=self._load()
            if key in rows:return "duplicate",key
            if len(rows)>=MAX_REPORTS:raise ValueError("inbox full; operator review required")
            rows[key]=p;self._save(rows)
            return "quarantined",key
    def packet(self,key):
        if not _hex(key):raise ValueError("invalid report key")
        with exclusive_lock(self.directory/".inbox.lock"):
            return _bytes(self._load()[key])
    def summary(self):
        with exclusive_lock(self.directory/".inbox.lock"):
            return {"unique_unverified_reports":len(self._load())}
