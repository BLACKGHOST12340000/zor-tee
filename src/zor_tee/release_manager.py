"""Opt-in local version promotion for independently reviewed releases.
No fetching, code generation, imports from candidate, shell or background jobs.
An atomic pointer selects a verified directory for a FUTURE process; the
present installation is never edited. MAC receipts are local attestations,
not proof of reviewer identity, test execution or religious correctness.
"""
from __future__ import annotations
import hashlib,hmac,io,json,os,re,stat,tempfile,zipfile,shutil
from pathlib import Path
from ._local_storage import checked_path,read_regular,exclusive_lock,sync_parent
from . import policy_anchor
MAX_ARCHIVE=32_000_000;MAX_FILES=3000;MAX_TOTAL=100_000_000;MAX_MEMBER=8_000_000
MAX_STATE=8_000_000;MAX_RELEASES=16
# Protect all current policy components, even if an administrator allowlists one.
PROTECTED=frozenset("src/zor_tee/"+p for p in policy_anchor._CRITICAL_MODULES+policy_anchor._CORPUS_FILES)|{"src/zor_tee/release_manager.py","pyproject.toml"}
MANIFESTS=("MANIFEST-LOCAL.sha256","MIZAN.sha256")
def _bytes(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def _sha(data):return hashlib.sha256(data).hexdigest()
def _digest(obj):return _sha(_bytes(obj))
def _hex(s):return type(s) is str and len(s)==64 and all(c in "0123456789abcdef" for c in s)
def _pairs(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate key")
        out[k]=v
    return out
def _name(n):
    if type(n) is not str or len(n)>300 or not n:return False
    for part in n.split("/"):
        if not part or part in (".","..") or part[-1] in ". " or not re.fullmatch(r"[A-Za-z0-9._ +()@-]+",part) or part.split(".")[0].upper() in {"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))}:return False
    return True
def _protected(path):return path in PROTECTED or path.startswith("resources/") or path.startswith("src/zor_tee/") and path.endswith(".json")
def _archive(path,pin):
    if not _hex(pin):raise ValueError("pin required")
    raw=read_regular(path,MAX_ARCHIVE)
    if _sha(raw)!=pin:raise ValueError("archive pin mismatch")
    found={};fold=set();total=0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if not 1<=len(z.infolist())<=MAX_FILES:raise ValueError("archive budget")
        for info in z.infolist():
            n=info.filename;mode=(info.external_attr>>16)&0xffff
            if info.is_dir() or not _name(n) or n.casefold() in fold or stat.S_IFMT(mode) not in (0,stat.S_IFREG) or info.flag_bits&1:raise ValueError("unsafe member")
            total+=info.file_size
            if total>MAX_TOTAL or info.file_size>MAX_MEMBER:raise ValueError("archive size")
            data=z.read(info)
            if len(data)!=info.file_size:raise ValueError("member size")
            found[n]=data;fold.add(n.casefold())
    for name in found:
        for i in range(1,len(name.split("/"))):
            if "/".join(name.split("/")[:i]).casefold() in fold:raise ValueError("file-directory collision")
    if not PROTECTED<=set(found):raise ValueError("missing protected component")
    for manifest in MANIFESTS:
        if manifest not in found:raise ValueError("missing manifest")
        seen=set()
        for line in found[manifest].decode("utf-8").splitlines():
            h,n=line.split("  ",1)
            if n in seen or n not in found or not _hex(h) or _sha(found[n])!=h:raise ValueError("manifest mismatch")
            seen.add(n)
        if not seen or not PROTECTED<=seen:raise ValueError("manifest coverage")
    return found
def _inventory(files):return {n:_sha(v) for n,v in sorted(files.items())}
def _mac(secret,role,payload):return hmac.new(secret,b"zor-tee-release-v1\0"+role.encode()+b"\0"+_bytes(payload),hashlib.sha256).hexdigest()
def seal_receipt(payload,*,key,role):
    """Call on reviewer/tester machine only after its own actual review."""
    if type(key) is not bytes or len(key)<32 or not _name(role) or "/" in role:raise ValueError("invalid signing configuration")
    return {"role":role,"payload":payload,"seal":_mac(key,role,payload)}
class ReleaseManager:
    def __init__(self,root,*,state_key,reviewers,tester_id,tester_key,allowed_changes,suite_sha256,reserve_sha256,min_tests=30):
        if type(reviewers) is not dict or len(reviewers)!=2 or tester_id in reviewers or tester_id=="state" or "state" in reviewers or not all(_name(i) and "/" not in i for i in (*reviewers,tester_id)):raise ValueError("two review roles and distinct tester required")
        keys=[state_key,tester_key,*reviewers.values()]
        if any(type(k) is not bytes or len(k)<32 for k in keys) or len(set(keys))!=4:raise ValueError("distinct keys required")
        if type(allowed_changes) not in (list,tuple,set,frozenset) or not allowed_changes or any(not _name(p) or _protected(p) or p not in {"src/zor_tee/mizan.py","src/zor_tee/bekko_search.py","src/zor_tee/web_fallback.py","README.md","LIRE-DABORD.md"} for p in allowed_changes):raise ValueError("invalid update allowlist")
        if not _hex(suite_sha256) or not _hex(reserve_sha256) or suite_sha256==reserve_sha256 or type(min_tests) is not int or min_tests<30:raise ValueError("test pins required")
        self.root=checked_path(root);self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.key=state_key;self.reviewers=reviewers.copy();self.tester_id=tester_id;self.tester_key=tester_key
        self.allowed=frozenset(allowed_changes)|set(MANIFESTS);self.suite=suite_sha256;self.reserve=reserve_sha256;self.min_tests=min_tests
    def _read(self):
        raw=read_regular(self.root/"release-state.json",MAX_STATE);box=json.loads(raw,object_pairs_hook=_pairs)
        if type(box) is not dict or set(box)!={"body","seal"} or not _hex(box["seal"]) or not hmac.compare_digest(box["seal"],_mac(self.key,"state",box["body"])):raise ValueError("state integrity")
        b=box["body"]
        if type(b) is not dict or set(b)!={"current","previous","blocked","releases","used_reserves"} or not _hex(b["current"]) or not isinstance(b["releases"],dict) or b["current"] not in b["releases"] or len(b["releases"])>MAX_RELEASES or (b["previous"] is not None and b["previous"] not in b["releases"]) or type(b["blocked"]) is not list or type(b["used_reserves"]) is not list:raise ValueError("state shape")
        return b
    def _save(self,b):
        p=checked_path(self.root/"release-state.json");raw=_bytes(dict(body=b,seal=_mac(self.key,"state",b)))
        if len(raw)>MAX_STATE:raise ValueError("state budget")
        fd,tmp=tempfile.mkstemp(dir=self.root,prefix=".release-")
        try:
            with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
            checked_path(p);os.replace(tmp,p);sync_parent(p)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    def _directory(self,pin):
        if not _hex(pin):raise ValueError("invalid release pin")
        return checked_path(self.root/("release-"+pin))
    def _verify_directory(self,pin,inventory):
        d=self._directory(pin)
        if not d.is_dir():raise ValueError("missing release")
        # No undeclared executable or link may be introduced in a staged tree.
        actual={}
        for p in d.rglob("*"):
            checked_path(p)
            if p.is_dir():continue
            n=p.relative_to(d).as_posix()
            if n not in inventory:raise ValueError("unexpected file")
            actual[n]=_sha(read_regular(p,MAX_MEMBER))
        if actual!=inventory:raise ValueError("release integrity")
        return d
    def _stage(self,pin,files):
        d=self._directory(pin);inventory=_inventory(files)
        if d.exists():return self._verify_directory(pin,inventory)
        tmp=Path(tempfile.mkdtemp(dir=self.root,prefix=".candidate-"))
        try:
            for n,data in files.items():
                target=tmp/n;target.parent.mkdir(parents=True,exist_ok=True)
                with target.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
            os.replace(tmp,d);sync_parent(d)
        finally:
            if tmp.exists():shutil.rmtree(tmp)
        return self._verify_directory(pin,inventory)
    def bootstrap(self,archive,*,pin):
        """One-time explicitly trusted local baseline."""
        files=_archive(archive,pin)
        with exclusive_lock(self.root/".release.lock"):
            if checked_path(self.root/"release-state.json").exists():raise ValueError("already initialized")
            self._stage(pin,files);self._save(dict(current=pin,previous=None,blocked=[],releases={pin:_inventory(files)},used_reserves=[]))
    def _plan(self,b,files,pin):
        old=b["current"];a=b["releases"][old];inv=_inventory(files)
        self._verify_directory(old,a)
        delta=[n for n in sorted(set(a)|set(inv)) if a.get(n)!=inv.get(n)]
        if not delta or pin in b["releases"] or pin in b["blocked"] or any(_protected(n) or n not in self.allowed or n not in a or n not in inv for n in delta):raise ValueError("unapproved change")
        if len(b["releases"])>=MAX_RELEASES or self.reserve in b["used_reserves"]:raise ValueError("release or reserve budget")
        return dict(schema="zor-tee-release-plan-v1",base_sha256=old,candidate_sha256=pin,changes_sha256=_digest([[n,a.get(n),inv.get(n)] for n in delta]),suite_sha256=self.suite,reserve_sha256=self.reserve)
    def plan(self,archive,*,pin):
        files=_archive(archive,pin)
        with exclusive_lock(self.root/".release.lock"):return self._plan(self._read(),files,pin)
    def activate(self,archive,*,pin,approvals,test_receipt):
        """Promote only a locally authorized and test-attested release for next launch."""
        files=_archive(archive,pin)
        with exclusive_lock(self.root/".release.lock"):
            b=self._read();plan=self._plan(b,files,pin)
            if type(approvals) is not list or len(approvals)!=2:raise ValueError("two approvals required")
            seen=set()
            for a in approvals:
                if type(a) is not dict or set(a)!={"role","payload","seal"} or a["role"] not in self.reviewers or a["role"] in seen or a["payload"]!=dict(plan,decision="approved") or not _hex(a["seal"]) or not hmac.compare_digest(a["seal"],_mac(self.reviewers[a["role"]],a["role"],a["payload"])):raise ValueError("review receipt invalid")
                seen.add(a["role"])
            t=test_receipt
            if type(t) is not dict or set(t)!={"role","payload","seal"} or t["role"]!=self.tester_id or not _hex(t["seal"]) or not hmac.compare_digest(t["seal"],_mac(self.tester_key,self.tester_id,t["payload"])):raise ValueError("test receipt invalid")
            p=t["payload"]
            if type(p) is not dict or set(p)!=set(plan)|{"passed","failed","regressions"} or any(p.get(k)!=v for k,v in plan.items()) or type(p["passed"]) is not int or p["passed"]<self.min_tests or type(p["failed"]) is not int or p["failed"]!=0 or type(p["regressions"]) is not int or p["regressions"]!=0:raise ValueError("test gate refused")
            self._stage(pin,files);b["previous"]=b["current"];b["current"]=pin;b["releases"][pin]=_inventory(files);b["used_reserves"].append(self.reserve);self._save(b)
            return self._directory(pin)
    def active_path(self):
        with exclusive_lock(self.root/".release.lock"):
            b=self._read();return self._verify_directory(b["current"],b["releases"][b["current"]])
    def rollback(self):
        """Explicit operator rollback; never execute candidate. A known-bad release is blocked."""
        with exclusive_lock(self.root/".release.lock"):
            b=self._read();prev=b["previous"]
            if prev is None:raise ValueError("no prior release")
            d=self._verify_directory(prev,b["releases"][prev]);b["blocked"].append(b["current"]);b["current"]=prev;b["previous"]=None;self._save(b);return d
