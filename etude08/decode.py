"""Instrumented categorical sampler. Reuses CPU probabilities. No new model calls."""
import json,sys,random,itertools,collections,math
from pathlib import Path
def applied(p,temp,k,cut):
    if not (math.isfinite(temp) and temp>0 and 1<=k<=3 and 0<cut<=1):raise ValueError('settings')
    w=[x**(1/temp) for x in p]
    order=sorted(range(3),key=lambda j:-w[j])[:k]
    limit=cut*sum(w[j] for j in order)
    keep=[0.]*3
    for j in order:
        keep[j]=w[j]
        if sum(keep)>=limit:break
    return [x/sum(keep) for x in keep]
def pick(p,u):
    total=0
    for i,x in enumerate(p):
        total+=x
        if u<total:return i
    return max(i for i,x in enumerate(p) if x)
def run():
    data=Path(__file__).resolve().parent/'preuves/cpu/mesures.jsonl'
    output=collections.defaultdict(collections.Counter)
    for line in data.read_text().splitlines():
        r=json.loads(line)
        if r['phase']!='reserve' or r['temp']!=1:continue
        p=r['prob']
        rng=random.Random('decode/'+r['id'])
        draws=[rng.random() for _ in range(32)]
        for label,settings in [('temperature_0.7',(.7,3,1)),('top_k_2',(1,2,1)),('top_p_0.9',(1,3,.9)),('top_k_1',(1,1,1)),('control',(1,3,1))]:
            q=applied(p,*settings)
            row=output[label]
            row['vectors']+=1
            row['distribution_changed']+=int(max(abs(x-y) for x,y in zip(p,q))>1e-9)
            row['paired_draws']+=len(draws)
            row['output_changed']+=sum(pick(p,u)!=pick(q,u) for u in draws)
    if output['control']['output_changed']:raise ValueError('unstable sampler')
    return output
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
