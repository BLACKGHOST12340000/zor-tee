"""Paired simulations. Fast binary path cross-checked against the launcher."""
import sys,json,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import derive,ancien,numpy as np
from collections import Counter
def run(seed,N,mode,p,k):
    rng=np.random.default_rng(seed)
    old=new=equal=blocked=0
    sizes=Counter()
    for start in range(0,N,100):
        z=min(100,N-start)
        dims=(z,2,98,24,1 if mode=='shared' else 3)
        v=rng.random(dims)<p
        if mode=='shared':v=np.repeat(v,3,axis=-1)
        if mode in ('sticky','weak'):
            for j in range(1,98):
                v[:,:,j]=np.where(rng.random((z,2,24,3))<(.65 if mode=="sticky" else .25),v[:,:,j-1],v[:,:,j])
        if mode=='block':
            v[:,:,2:]=np.repeat(v[:,:,2::2],2,axis=2)
        v[:,1,:,:k]=~v[:,1,:,:k]
        v=v.reshape(z,2,98,72).astype(np.int32)
        d=v[:,1,2:]-v[:,0,2:]
        def weighted(n):
            h=n//2
            score=(d[:,h:n]*d[:,:h].sum(1)[:,None,:]).reshape(z,h,24,3).sum(3)
            return list(zip((score>0).sum((1,2)),(score<0).sum((1,2))))
        vals={n:weighted(n) for n in (16,32,96)}
        serial={}
        for n in (32,96):
            u=v[:,:,2:2+n]
            close=(u[:,:,1:]!=u[:,:,:-1]).mean((1,2,3))
            far=(u[:,:,n//2:]!=u[:,:,:n//2]).mean((1,2,3))
            serial[n]=[derive.dependent(x,y) for x,y in zip(close,far)]
        for i in range(z):
            a,b=v[i]
            n=derive.budget(a[0],a[1]);m=ancien.budget(a[0],a[1])
            sizes[n]+=1
            def reference(t,engine):
                return engine.guarded(a[2:2+t].tolist(),b[2:2+t].tolist())['alert']
            old+=reference(m,ancien)
            if n<=16:
                ans=reference(n,derive)
                blocked+=derive.serial(a[2:2+n].tolist(),b[2:2+n].tolist())
            else:
                dup=any(len({q.tobytes() for q in r[2:2+n]})!=n for r in (a,b))
                blocked+=int(dup or serial[n][i])
                ans=not dup and not serial[n][i] and derive.result(*map(int,vals[n][i]),n)['alert']
                if i<2:assert ans==reference(n,derive)
            new+=ans
            equal+=reference(m,derive)
    return dict(N=N,baseline=old,same_budget=equal,candidate=new,blocked=blocked,rounds=dict(sizes))
if __name__=='__main__':
    cases=[('iid',p,k) for p in (.3,.4,.45,.48,.5) for k in (0,12)]+[(s,.4,k) for s in ('shared','sticky','weak','block') for k in (0,12)]+[('iid',.1,5),('iid',.4,4),('iid',.1,0),('iid',.2,0)]
    out={}
    for i,(mode,p,k) in enumerate(cases):
        seed=int(sys.argv[1])+i
        r=run(seed,int(sys.argv[2]),mode,p,k)
        key=f'{mode}-{p}-{k}'
        out[key]=dict(seed=seed,**r)
        print(key,r,flush=True)
    Path(sys.argv[3]).write_text(json.dumps(out,indent=2))
