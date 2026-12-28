"""Synthetic paired binary correctness. Evaluate false signals and sensitivity."""
import random,json
from mizan_auto import compare,summary,pareto

def samples(n,rng,rate):
    rows={}
    for i in range(n):
        ok=rng.random()<rate
        rows[i]=dict(score=100*ok,ms=1,tokens=1,critical=False,claim_ok=ok,source_ok=ok,format_ok=True)
    return rows

for ref,alt in ((.94,.94),(.90,.97),(.80,.98)):
    counts=dict(screened=0,signal=0,right=0,early=0)
    for seed in range(500):
        rng=random.Random(55000+seed)
        data=[samples(48,rng,r) for r in (ref,alt,ref,ref)]
        table={i:summary(v) for i,v in enumerate(data)}
        options=[i for i in pareto(table) if i and set(compare(data[0],data[i],'quality',.01)['reasons'])<={'noise'}]
        if not options:continue
        counts['screened']+=1
        chosen=max(options,key=lambda k:table[k]['quality'])
        a=samples(96,rng,ref)
        b=samples(96,rng,alt if chosen==1 else ref)
        for stop in (48,96):
            if compare({i:a[i] for i in range(stop)},{i:b[i] for i in range(stop)},'quality',.005)['signal']:
                counts['signal']+=1
                counts['early']+=stop==48
                counts['right']+=chosen==1 and alt>ref
                break
    print(json.dumps(dict(reference=ref,alternative=alt,runs=500,**counts)),flush=True)
