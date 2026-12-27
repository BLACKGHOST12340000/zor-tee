"""Offline local.6 qualification. Run in a disposable working copy, with pytest installed."""
from pathlib import Path
from dataclasses import replace
import sys, os, tempfile, subprocess, secrets, threading, json
from concurrent.futures import ThreadPoolExecutor

here=Path(__file__).resolve()
root=here.parents[2]
sys.path[:0]=[str(root/"src"),str(root/"tests")]
os.environ["ZOR_DIFFUSE"]="0"
from zor_tee import mizan as m
engine,grid=m.decode_plan((root/"mizan/universel.json").read_bytes())
if len(sys.argv)==3:
    # Ephemeral test key supplied through a pipe, never a command-line argument.
    key=sys.stdin.buffer.read(32)
    folder=Path(sys.argv[1])
    for n in range(4):
        p=grid[(int(sys.argv[2])+n)%2]
        receipt=m.save(folder,engine,p,key=key)
        assert m.restore(folder,engine,receipt,key=key)==p
    sys.exit(0)

with tempfile.TemporaryDirectory() as d:
    key=secrets.token_bytes(32)
    children=[subprocess.Popen([sys.executable,"-B","-I","-S",str(here),d,str(i)],
                               stdin=subprocess.PIPE) for i in range(4)]
    for child in children:
        child.stdin.write(key)
        child.stdin.close()
    assert [c.wait(timeout=300) for c in children]==[0]*4
    assert len(list(Path(d).glob("*.json")))==2 and not list(Path(d).glob(".mizan-*"))
    print("4 workers, 16 round trips, 2 profiles, no temporary files",flush=True)

import test_host_publication as t
opts=dict(manifest=t.SAMPLES["declared_all"],outline_reviewer=t.outline,
          resolve_passage=t.PASSAGES.get,judge=t.judge,propose=t.forbidden,
          coverage_review=lambda q,a:(q,a)==(t.Q,t.EXPECTED),
          language_review=lambda q,a,lang:lang=="fr")
def valid(req):
    return m.Completion(t.EXPECTED,90,"stop",req.request_id)
def run(gen):
    return gate.respond(engine,grid[0],t.Q,count_tokens=lambda *_:500,review=opts,
                        enabled=True,generate=gen)
for capacity in (1,3):
    gate=m.HostGate(capacity)
    ready=threading.Barrier(capacity+1,timeout=240)
    release=threading.Event()
    def held(req):
        ready.wait()
        assert release.wait(240)
        return valid(req)
    with ThreadPoolExecutor(16) as pool:
        pending=[pool.submit(run,held) for _ in range(capacity)]
        try:
            ready.wait()
            busy=list(pool.map(run,[valid]*64))
            assert all(r.status=="host_busy" and r.text is None for r in busy)
        finally:release.set()
        results=[f.result() for f in pending]
        assert all(r.action=="kept" and r.text==t.EXPECTED for r in results)
    assert run(valid).action=="kept"
    print("capacity",capacity,"busy",len(busy),"kept",len(results),"recovery OK",flush=True)
# Verify corpus aliases separately from the semantic Guard.
for i in range(10000):
    label=f"نص {i}"
    assert m._case_id(label)==m._case_id(f"« نَـصّ\u200b {i} ؟ »")
    assert m._case_id(label)!=m._case_id(f"نص {i+1}")
print("10000 groups matched, 10000 adjacent identifiers distinguished")

