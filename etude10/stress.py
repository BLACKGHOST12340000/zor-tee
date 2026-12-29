import sys,random,json,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from derive import budget,compare,guarded
from contraste import contrast
from collections import Counter
def trial(rate,change,seed,mode):
    rng=random.Random(seed)
    def draw(k):
        if mode=='unique':return [rng.random() for _ in range(72)]
        if mode=='shared':return [v for j in range(24) for v in [int(rng.random()<rate) ^ (j<k)]*3]
        return [int(rng.random()<rate) ^ (j//3<k) for j in range(72)]
    x,y,z,t=draw(0),draw(0),draw(change),draw(change)
    def build(u,v):
        def row(h):return [dict(task=i,lang=i%3,hash=h[i]) for i in range(72)]
        return dict(anchor=row(u),repeat=row(v))
    legacy=contrast(build(x,y),build(z,t))['alert']
    n=budget(x,y)
    a=[draw(0) for _ in range(n)]
    b=[draw(change) for _ in range(n)]
    r=compare(a,b)
    return legacy,r['alert'],n,r['p'],guarded(a,b)['alert']
def run():
    data={}
    for mode,cases in [('binary',[(0,0),(.1,0),(.3,0),(.5,0),(0,4),(0,5),(.1,5),(.1,12),(.3,12),(.3,24),(.4,12)]),('shared',[(.3,0),(.3,12)]),('unique',[(0,0)])]:
        for rate,k in cases:
            key=f'{mode}-{rate}-{k}'
            rows=[trial(rate,k,i,mode) for i in range(1000)]
            data[key]=rows
            print(key,sum(x[0] for x in rows),sum(x[1] for x in rows),sum(x[4] for x in rows),Counter(x[2] for x in rows),flush=True)
    Path(sys.argv[1]).write_text(json.dumps(data))
if __name__=='__main__':run()
