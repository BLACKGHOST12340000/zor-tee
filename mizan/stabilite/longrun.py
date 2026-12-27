"""Isolate long output processing in a new interpreter after one warm-up."""
from zor_tee import guard
import time,json,resource,hashlib,dataclasses
def sample(i):
    text=''.join(f'La notice du dossier numéro {k+i} se situe dans la bibliothèque. ' for k in range(500))[:24000]
    assert len(text)==24000
    start=time.perf_counter_ns()
    cpu=time.process_time_ns()
    v=guard.check(text,"Où est le dossier ?")
    elapsed=(time.perf_counter_ns()-start)/1e6
    cpu=(time.process_time_ns()-cpu)/1e6
    assert v.allowed and not v.blocked
    return dict(index=i,ms=elapsed,cpu_ms=cpu,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                fingerprint=hashlib.sha256(json.dumps(dataclasses.asdict(v),sort_keys=True).encode()).hexdigest())
warm=sample(0)
for i in range(12):
    for j in ([0,500*(i+1)] if i%2==0 else [500*(i+1),0]):
        row=sample(j)
        if not j: assert row['fingerprint']==warm['fingerprint']
        print(json.dumps(row),flush=True)

