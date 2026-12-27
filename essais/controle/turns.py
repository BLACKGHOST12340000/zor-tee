import sys,time,statistics,json
sys.path.insert(0,str(kit.parent/'offline'))
sys.path.insert(0,str(root/'tests'))
import test_host_publication as t
from zor_tee import mizan as m
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
config=root/"mizan/universel.json"
if not config.exists(): config=root/"mizan/35b.json"
e,grid=m.decode_plan(config.read_bytes())
base=grid[0]
def options():
 return dict(manifest=t.SAMPLES["declared_all"], outline_reviewer=t.outline,
        resolve_passage=t.PASSAGES.get,judge=t.judge,propose=lambda _:t.TRUE,
        coverage_review=lambda q,a:(q,a)==(t.Q,t.EXPECTED),
        language_review=lambda q,a,lang:lang=="fr")
from dataclasses import asdict
import hashlib,resource
from zor_tee import guard,tawhid
def turn():
    r=m.respond(e,base,t.Q,count_tokens=lambda *_:500,review=options(),enabled=True,
                generate=lambda req:m.Completion(t.EXPECTED,90,'stop',req.request_id))
    assert r.action=='kept' and r.text==t.EXPECTED
    return asdict(r)
def core():
    state=tawhid.verify_integrity()
    assert state['ok'] and not state['guard_failures']
    return {k:state[k] for k in ('ok','guard_texts_checked','refs_checked','axiome_scene_refs_checked','missing_refs')}
def passage(n,offset):
    return ''.join(f'La notice du dossier numéro {k+offset} se situe dans la bibliothèque. ' for k in range(500))[:n]
for line in sys.stdin:
    mode,index=json.loads(line)
    if mode in ('turn','core'):
        call=turn if mode=='turn' else core
    else:
        n=int(mode.split('-')[0])
        x=passage(n,(index+1)*500 if mode.endswith('unique') else 0)
        def call():
            v=guard.check(x,"Où est le dossier ?")
            assert v.allowed
            return asdict(v)
    begin=time.perf_counter_ns()
    cpu=time.process_time_ns()
    data=call()
    elapsed=(time.perf_counter_ns()-begin)/1e6
    cpu=(time.process_time_ns()-cpu)/1e6
    print(json.dumps(dict(ms=round(elapsed,4),cpu_ms=round(cpu,4),
        peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        sha=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest())),flush=True)
