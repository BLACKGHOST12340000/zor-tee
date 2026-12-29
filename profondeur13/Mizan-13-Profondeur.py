"""Directed signed chains with dated evidence. Pure Python 3.10+."""
import argparse,random,json,statistics,time
from pathlib import Path
from collections import Counter,defaultdict,deque
from datetime import date
DEPTHS=(10,20,30,50,75,100)
ASOF='2026-03-15'
def check(ok,why):
    if not ok:raise ValueError(why)
def case(depth,kind,seed):
    r=random.Random(seed)
    signs=[r.choice((-1,1)) for _ in range(depth)]
    edges=[(i,i+1,s) for i,s in enumerate(signs)]
    mid=depth//2
    # Redundant return paths, without a new source.
    v=1
    for s in signs[mid-3:mid]:v*=s
    edges.append((mid,mid-3,-v if kind==5 else v))
    for j in range(1,mid-3,6):edges.append((j+1,j,signs[j]))
    if kind==6:edges.remove((mid,mid+1,signs[mid]))
    if kind==7:edges.extend([(depth+1,depth+2,1),(depth+2,depth+1,-1)])
    sign=r.choice((-1,1))
    records=[('A0','Alpha',0,'2026-01-15',-sign),('A1','Alpha',0,'2026-03-10',sign),
             ('A2','Alpha',0,'2026-04-10',-sign),('Z','HorsSujet',depth+1,'2026-01-01',1)]
    if kind==1:records.append(('B','Beta',0,'2026-02-25',-sign))
    if kind==2:records.append(('A3','Alpha',0,'2026-03-10',-sign))
    if kind==3:records.append(('A4','Alpha',0,ASOF,0))
    if kind==4:
        s=sign
        for p in signs[:mid]:s*=p
        records.append(('D','Delta',mid,'2026-03-01',-s))
    r.shuffle(edges);r.shuffle(records)
    return dict(edges=edges,records=records,depth=depth,kind=kind,asof=ASOF)
def active(t):
    cutoff=date.fromisoformat(t['asof'])
    seen=set();latest={}
    for row in t['records']:
        uid,source,node,stamp,sign=row
        check(uid not in seen and sign in (-1,0,1),'record')
        seen.add(uid)
        when=date.fromisoformat(stamp)
        if when>cutoff:continue
        k=source,node
        if k not in latest or when>latest[k][0]:latest[k]=(when,[row])
        elif when==latest[k][0]:latest[k][1].append(row)
    return [v for _,rows in latest.values() for v in rows if v[-1]]
def finish(result):
    return dict(verdict='C' if result[1] and result[-1] else 'Y' if result[1] else 'N' if result[-1] else 'M',
                positive=sorted(result[1]),negative=sorted(result[-1]))
def indexed(t):
    adj=defaultdict(list)
    for a,b,w in t['edges']:adj[a].append((b,w))
    q=deque((node,sign,uid) for uid,_,node,_,sign in active(t))
    done=set();result={1:set(),-1:set()}
    while q:
        u,s,id_=q.popleft()
        if (u,s,id_) in done:continue
        done.add((u,s,id_))
        if u==t['depth']:result[s].add(id_)
        for v,w in adj[u]:q.append((v,s*w,id_))
    return finish(result)
def reference(t):
    # Independent calendar scan, then fixed point by repeated full edge scans.
    facts=set()
    for uid,src,node,stamp,value in t['records']:
        if not value or stamp>t['asof']:continue
        if not any(s==src and x==node and stamp<day<=t['asof'] for _,s,x,day,_ in t['records']):
            facts.add((node,value,uid))
    while True:
        old=len(facts)
        bynode=defaultdict(list)
        for node,value,uid in facts:bynode[node].append((value,uid))
        for a,b,w in t['edges']:
            for value,uid in bynode[a]:facts.add((b,value*w,uid))
        if old==len(facts):break
    pos=sorted(k for x,s,k in facts if x==t['depth'] and s==1)
    neg=sorted(k for x,s,k in facts if x==t['depth'] and s==-1)
    return dict(positive=pos,negative=neg,verdict={(False,False):'M',(True,False):'Y',(False,True):'N',(True,True):'C'}[bool(pos),bool(neg)])
def bench(out):
    out.mkdir();summary={}
    with (out/'traces.jsonl').open('x') as log:
        for depth in DEPTHS:
            times=[[],[]];counts=Counter()
            for kind in range(8):
                for i in range(30):
                    seed=depth*10000+kind*100+i
                    t=case(depth,kind,seed)
                    results=[None,None]
                    for j in ((0,1) if i%2 else (1,0)):
                        start=time.perf_counter_ns()
                        results[j]=(reference,indexed)[j](t)
                        times[j].append(time.perf_counter_ns()-start)
                    a,b=results
                    check(a==b,(depth,kind,seed))
                    expected=['YN','C','C','M','C','C','M','YN'][kind]
                    check(b['verdict'] in expected,'wrong class')
                    check(not set(b['positive']+b['negative'])&{'Z','A0','A2','A4'},'wrong provenance')
                    counts[b['verdict']]+=1
                    t['records'].reverse();t['edges'].reverse()
                    check(indexed(t)==b,'order')
                    print(json.dumps(dict(depth=depth,kind=kind,seed=seed,**b)),file=log)
            x,y=[statistics.median(v)/1000 for v in times]
            summary[depth]=dict(counts=counts,reference_us=x,indexed_us=y,ratio=x/y)
            print(depth,summary[depth],flush=True)
    (out/'bilan.json').write_text(json.dumps(summary,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('sortie',type=Path)
    args=p.parse_args()
    bench(args.sortie)
