import hashlib,zipfile,json,pytest
from pathlib import Path
from zor_tee import release_manager as r
def sha(x):return hashlib.sha256(x).hexdigest()
STATE=b"s"*32;R1=b"a"*32;R2=b"b"*32;TEST=b"t"*32
SUITE="a"*64;RES="b"*64
MOD="src/zor_tee/mizan.py"
def archive(tmp,name,value=b"old",mutate=None):
    files={p:b"protected-fixture" for p in r.PROTECTED};files[MOD]=value
    if mutate:mutate(files)
    manifest="".join(sha(v)+"  "+k+"\n" for k,v in sorted(files.items())).encode()
    for m in r.MANIFESTS:files[m]=manifest
    p=tmp/(name+".zip")
    with zipfile.ZipFile(p,"w",zipfile.ZIP_DEFLATED) as z:
        for n,b in files.items():z.writestr(n,b)
    return p,sha(p.read_bytes())
def manager(tmp,**kw):
    opts=dict(state_key=STATE,reviewers={"reviewer-a":R1,"reviewer-b":R2},tester_id="tester",tester_key=TEST,allowed_changes=[MOD],suite_sha256=SUITE,reserve_sha256=RES)
    opts.update(kw);return r.ReleaseManager(tmp/"install",**opts)
def receipts(plan,failed=0,regressions=0):
    approvals=[r.seal_receipt(dict(plan,decision="approved"),role=x,key=k) for x,k in [("reviewer-a",R1),("reviewer-b",R2)]]
    test=r.seal_receipt(dict(plan,passed=40,failed=failed,regressions=regressions),role="tester",key=TEST)
    return approvals,test
@pytest.fixture
def setup(tmp_path):
    base,b=archive(tmp_path,"base");candidate,c=archive(tmp_path,"new",b"new")
    m=manager(tmp_path);m.bootstrap(base,pin=b);return m,base,b,candidate,c
def test_promote_and_rollback(setup):
    m,base,b,candidate,c=setup
    plan=m.plan(candidate,pin=c);a,t=receipts(plan)
    d=m.activate(candidate,pin=c,approvals=a,test_receipt=t)
    assert d==m.active_path() and (d/MOD).read_bytes()==b"new"
    assert (m.rollback()/MOD).read_bytes()==b"old"
    with pytest.raises(ValueError):m.activate(candidate,pin=c,approvals=a,test_receipt=t)
def test_wrong_or_duplicate_approval(setup):
    m,base,b,candidate,c=setup;a,t=receipts(m.plan(candidate,pin=c))
    for aa in ([a[0],a[0]],[a[0],dict(a[1],seal="0"*64)],[a[0]]):
        with pytest.raises(ValueError):m.activate(candidate,pin=c,approvals=aa,test_receipt=t)
    assert (m.active_path()/MOD).read_bytes()==b"old"
def test_test_failure(setup):
    m,base,b,candidate,c=setup;plan=m.plan(candidate,pin=c)
    for failed,regressions in [(1,0),(0,1)]:
        a,t=receipts(plan,failed,regressions)
        with pytest.raises(ValueError):m.activate(candidate,pin=c,approvals=a,test_receipt=t)
def test_protected_and_unlisted(setup,tmp_path):
    m,*_=setup
    for name in ("src/zor_tee/tawhid.py","src/zor_tee/evolution.py","src/zor_tee/evil.py"):
        x,h=archive(tmp_path,"bad",b"new",lambda f:f.update({name:b"changed"}))
        with pytest.raises(ValueError):m.plan(x,pin=h)
def test_pin_and_traversal(setup,tmp_path):
    m,_,_,candidate,_=setup
    with pytest.raises(ValueError):m.plan(candidate,pin="0"*64)
    x,h=archive(tmp_path,"bad",b"new",lambda f:f.update({"../escape":b"bad"}))
    with pytest.raises(ValueError):m.plan(x,pin=h)
    assert not (tmp_path/"escape").exists()
def test_active_integrity_and_rollback(setup):
    m,_,_,candidate,c=setup;a,t=receipts(m.plan(candidate,pin=c))
    d=m.activate(candidate,pin=c,approvals=a,test_receipt=t)
    (d/MOD).write_bytes(b"tamper")
    with pytest.raises(ValueError):m.active_path()
    assert (m.rollback()/MOD).read_bytes()==b"old"
def test_wrong_candidate_receipt(setup,tmp_path):
    m,_,_,candidate,c=setup;a,t=receipts(m.plan(candidate,pin=c))
    other,h=archive(tmp_path,"other",b"other")
    with pytest.raises(ValueError):m.activate(other,pin=h,approvals=a,test_receipt=t)
def test_state_tamper(setup):
    m,*_=setup;p=m.root/"release-state.json";x=json.loads(p.read_bytes());x["body"]["blocked"].append("f"*64);p.write_text(json.dumps(x))
    with pytest.raises(ValueError):m.active_path()
def test_distinct_keys(tmp_path):
    with pytest.raises(ValueError):manager(tmp_path,tester_key=R1)
def test_reserve_reuse(setup,tmp_path):
    m,_,_,candidate,c=setup;a,t=receipts(m.plan(candidate,pin=c));m.activate(candidate,pin=c,approvals=a,test_receipt=t)
    other,h=archive(tmp_path,"other",b"other")
    with pytest.raises(ValueError):m.plan(other,pin=h)
def test_no_auto_code_execution(setup,tmp_path):
    m,_,_,_,_=setup
    candidate,c=archive(tmp_path,"trap",b"raise RuntimeError('must never execute')")
    a,t=receipts(m.plan(candidate,pin=c));m.activate(candidate,pin=c,approvals=a,test_receipt=t)
    assert b"raise RuntimeError" in (m.active_path()/MOD).read_bytes()
