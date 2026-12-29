"""One fixed destination, many evidence snapshots. No cache across graphs."""
from collections import defaultdict,Counter
from pathlib import Path
import math,random,runpy,time,statistics,json,sys
m=runpy.run_path(str(Path(__file__).resolve().parents[1]/'profondeur13/Mizan-13-Profondeur.py'))
def batch(t,days):
    reverse=defaultdict(list)
    for x,y,w in t['edges']:
        if w not in (-1,1):raise ValueError('sign')
        reverse[y].append((x,w))
    stack=[(t['depth'],1)]
    reachable=defaultdict(set)
    while stack:
        y,v=stack.pop()
        if v in reachable[y]:continue
        reachable[y].add(v)
        for x,w in reverse[y]:stack.append((x,w*v))
    out=[]
    for day in days:
        r={1:set(),-1:set()}
        for uid,_,node,_,value in m['active'](dict(t,asof=day)):
            for sign in reachable.get(node,()):r[value*sign].add(uid)
        out.append(m['finish'](r))
    return out
def forward(t,days):
    return [m['indexed'](dict(t,asof=d)) for d in days]
def run():
    days=['2025-12-29','2025-12-30','2025-12-31','2026-01-01','2026-01-02','2026-01-03','2026-01-04','2026-01-05']
    counts=Counter()
    for n in (10,25,50,100,500,1000,2500,5000,10000):
        times=[[],[]]
        for i in range(24):
            rng=random.Random(n*100+i)
            s=rng.choices([-1,1],k=n)
            a=n//4;b=3*n//4
            edges=[(j,j+1,w) for j,w in enumerate(s) if i%4!=3 or j!=n//2]
            if i%4 in (1,2):edges.append((b,a,math.prod(s[a:b])*(1 if i%4==1 else -1)))
            records=[('A','s1',0,days[1],1),('B','s2',0,days[2],-1),('C','s1',0,days[3],-1),('D','s2',0,days[4],0),('E','s1',0,days[5],1),('F','s1',0,days[5],-1),('G','s1',b+1,days[6],1),('H','s1',0,days[7],0)]
            rng.shuffle(records);rng.shuffle(edges)
            t=dict(depth=n,edges=edges,records=records)
            result=[None,None]
            for k in ((0,1) if i%2 else (1,0)):
                start=time.perf_counter_ns()
                result[k]=(forward,batch)[k](t,days)
                times[k].append(time.perf_counter_ns()-start)
            if result[0]!=result[1]:raise ValueError((n,i))
            for j,active in enumerate(('','A','AB','BC','C','EF','EFG','G')):
                def expected(sign):
                    return sorted(k for k in active if (math.prod(s[b+1:])==sign if k=='G' else i%4!=3 and (i%4==2 or math.prod(s)*(1 if k in 'AE' else -1)==sign)))
                pos,neg=expected(1),expected(-1)
                v='C' if pos and neg else 'Y' if pos else 'N' if neg else 'M'
                if result[1][j]!=dict(positive=pos,negative=neg,verdict=v):raise ValueError((n,i,j))
                counts[v]+=1
                print(json.dumps([n,i,days[j],v,pos,neg]))
        x,y=map(statistics.median,times)
        print(n,x/1e6,y/1e6,round(x/y,2),file=sys.stderr,flush=True)
    print(counts,file=sys.stderr)
if __name__=='__main__':run()
