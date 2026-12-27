"""Core latency and determinism, no LLM and no network."""
import time,json,statistics,math,dataclasses,hashlib
from zor_tee import guard,m10,local_quran as lq
refs=list(m10.documentary_library()['references'])[:30]+['bukhari:900001','muslim:900002']
qrefs=['quran:112:1','quran:49:6','quran:60:8','quran:27:65']
p=root/'resources/tanzil/tanzil-uthmani-v1.1-original.txt'
def text(n):
    s=''.join(f'La notice du dossier numéro {i} se situe dans la bibliothèque. ' for i in range(500))
    return s[:n]
tests={'M10 x32':lambda:m10.documentary_evidence_many(refs),
       'Tanzil x4':lambda:lq.read_many(p,qrefs)}
for n in [128,512,2048,8192,24000]:
    tests['guard '+str(n)]=lambda x=text(n):dataclasses.asdict(guard.check(x,'Où est le dossier ?'))
def measure(f):
    t=time.perf_counter_ns()
    value=f()
    ms=(time.perf_counter_ns()-t)/1e6
    return round(ms,4),hashlib.sha256(json.dumps(value,sort_keys=True,default=lambda x:dataclasses.asdict(x)).encode()).hexdigest(),value.get("allowed") if isinstance(value,dict) else None
print(json.dumps({'caps':[guard._max_input_chars(),guard._max_clauses()]}),flush=True)
data={}
for k,f in tests.items():
    t,d,ok=measure(f)
    data[k]=dict(first_ms=t,hash=d,allowed=ok,ms=[])
    print(json.dumps([k,t,ok]),flush=True)
for i in range(32):
    for k in (list(tests) if i%2 else list(tests)[::-1]):
        t,d,ok=measure(tests[k])
        assert d==data[k]['hash']
        data[k]['ms'].append(t)
    if i%4==3:print('cycle',i+1,flush=True)
for k,v in data.items():
    a=v['ms']
    print(k,statistics.median(a),sorted(a)[math.ceil(.95*len(a))-1],statistics.median(a[:8]),statistics.median(a[-8:]),flush=True)
(out/'core.json').write_text(json.dumps(data,indent=2))

