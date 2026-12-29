"""Sensitivity across random structural splits, not independent replications of the corpus."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import cpu as c
from protocole import *
import numpy as np
from collections import Counter
def run(seed):
    split=portions(seed)
    def batch(phase,start=0,end=None):
        rows=[r for i,struct in enumerate(split[phase][start:end],start) for r in task(seed,phase,i,struct)]
        return [c.features(r['prompt'])[0] for r in rows],np.array(['YNU'.index(r['expected'][0]) for r in rows])
    tr,y=batch('train')
    v=c.CountVectorizer(ngram_range=(1,3),token_pattern=r'(?u)\b\w+\b',binary=True)
    x=v.fit_transform(tr)
    sel,ys=batch('selection');xs=v.transform(sel)
    engines={'logit':c.LogisticRegression(C=1.,max_iter=400),
             'mlp':c.MLPClassifier((48,),max_iter=400,batch_size=48,random_state=912,tol=.00005)}
    result={}
    def score(p,t,gold):
        z=np.maximum(p,1e-14)**(1/t)
        z/=z.sum(1,keepdims=True)
        return 100-50*((z-np.eye(3)[gold])**2).sum(1)
    for name,e in engines.items():
        e.fit(x,y)
        for bits in (64,8,4):
            model,_=c.quantized(e,bits)
            p=model.predict_proba(xs)
            means={t:float(score(p,t,ys).mean()) for t in c.TEMPS}
            t=max(c.TEMPS[1:],key=means.get)
            r=result[f'{name}-{bits}']=dict(temperature=t,n=0,history=[],reason='screen')
            if means[t]-means[1.]<1:continue
            groups=[];all_d=[]
            for j in (0,40,80):
                q,gt=batch('reserve',j,j+40)
                prob=model.predict_proba(v.transform(q))
                d=(score(prob,t,gt)-score(prob,1.,gt)).reshape(-1,3)
                all_d.extend(d.tolist())
                groups.extend(d.mean(1).tolist())
                test=verdict(groups,.05/18,1)
                r.update(n=len(groups),reason='uncertain')
                r['history'].append(test)
                if test['signal']:
                    r['reason']='language_review' if np.min(np.mean(all_d,axis=0))<0 else 'signal'
                    break
                left=120-len(groups)
                if left and sign(groups+[1]*left)['p']>.05/18:
                    r['reason']='futility'
                    break
    return result
if __name__=='__main__':
    data={s:run(s) for s in range(83000,83060)}
    rows=[r for v in data.values() for r in v.values()]
    print(Counter(r['n'] for r in rows),Counter(r['reason'] for r in rows),Counter(r['temperature'] for r in rows))
    print(sum(r['n'] for r in rows),len(rows)*120)
    m.write(Path(sys.argv[1]),data)
