"""Exploratory equal-cost replay on independent binary outputs, old sign test."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import ancien,intermediaire as derive,numpy as np
def replay(r,p,k):
    rng=np.random.default_rng(r['seed'])
    nold=nnew=cost=0
    for start in range(0,r['N'],100):
        v=rng.random((100,2,98,24,3))<p
        v[:,1,:,:k]=~v[:,1,:,:k]
        v=v.reshape(100,2,98,72).astype(np.int32)
        d=v[:,1,2:]-v[:,0,2:]
        for n in (4,8,16,32,96):
            s=(d[:,n//2:n]*d[:,:n//2].sum(1)[:,None,:]).reshape(100,n//2,24,3).sum(3)
            for i,(a,b) in enumerate(v):
                if derive.budget(a[0],a[1])!=n:continue
                cost+=n
                if n<=16:
                    ref=ancien.guarded(a[2:2+n].tolist(),b[2:2+n].tolist())
                    nold+=ref['alert'];nnew+=ref['alert']
                    continue
                if any(np.any(np.all(o[2:n+1]==o[3:n+2],axis=1)) for o in (a,b)):continue
                w=int((s[i]>0).sum());l=int((s[i]<0).sum())
                prob=ancien.prob(w,l)
                nold+=prob<=.005;nnew+=prob<=.001
    return dict(mean_rounds=cost/r['N'],old_extended=nold,old_strict=nnew,pilot11=r['candidate'])
if __name__=='__main__':
    data=json.loads(Path(__file__).with_name('validation.json').read_text())
    for name,r in data.items():
        if name.startswith('iid'):
            _,p,k=name.split('-')
            print(name,replay(r,float(p),int(k)),flush=True)
