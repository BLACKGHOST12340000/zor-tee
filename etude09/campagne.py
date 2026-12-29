"""100 resplits, paired wording, 6 model configurations. CPU only."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import cpu as c
from protocole import *
import numpy as np
from collections import Counter
ALPHA=.05/(600*3)
def run(seed):
    # No anchors used by CPU. Random training pool across all 225 structures.
    split=original_split(seed)
    def batch(phase,start=0,end=None):
        def rows(shift):
            return [r for i,s in enumerate(split[phase][start:end],start) for r in task(seed,phase,i,s,shift)]
        a,b=rows(False),rows(True)
        norm=[normalize(x['prompt'],x['lang']) for x in b]
        check(norm==[x['prompt'] for x in a],'normalisation')
        return [[c.features(x['prompt'])[0] for x in b],[c.features(x)[0] for x in norm]],np.array(['YNU'.index(r['expected'][0]) for r in a])
    tr,y=batch('train')
    v=c.CountVectorizer(ngram_range=(1,3),token_pattern=r'(?u)\b\w+\b',binary=True)
    x=v.fit_transform(tr[1])
    sel,ys=batch('selection')
    xs=[v.transform(a) for a in sel]
    engines={'logit':c.LogisticRegression(max_iter=400),'mlp':c.MLPClassifier((48,),max_iter=400,batch_size=48,random_state=912,tol=.00005)}
    result={};batches={};ref={}
    def score(p,t,gold):
        z=np.maximum(p,1e-14)**(1/t)
        z/=z.sum(1,keepdims=True)
        return 100-50*((z-np.eye(3)[gold])**2).sum(1)
    for name,e in engines.items():
        e.fit(x,y)
        for bits in (64,8,4):
            model,meta=c.quantized(e,bits)
            base,norm=[model.predict_proba(z) for z in xs]
            if bits==64:ref[name]=norm.argmax(1)
            means={t:float(score(norm,t,ys).mean()) for t in c.TEMPS}
            t=max(means,key=means.get)
            gain=means[t]-float(score(base,1,ys).mean())
            r=result[f'{name}-{bits}']=dict(temperature=t,gain=gain,n=0,reason='screen',history=[],weight=meta['weight_id'],
                switches=int(sum(norm.argmax(1)!=ref[name])),changed_prob=int(sum(np.abs(norm-base).max(1)>1e-10)))
            if gain<1:continue
            groups=[];correct=[];raw=[]
            for j in (0,40,80):
                if j not in batches:
                    q,gt=batch('reserve',j,j+40)
                    batches[j]=([v.transform(z) for z in q],gt)
                matrices,gt=batches[j]
                a,b=[model.predict_proba(z) for z in matrices]
                d=(score(b,t,gt)-score(a,1,gt)).reshape(-1,3)
                groups.extend(d.mean(1).tolist())
                correct.extend((b.argmax(1)==gt).tolist());raw.extend((a.argmax(1)==gt).tolist())
                test=verdict(groups,ALPHA,1)
                test.update(raw=sum(raw),normalized=sum(correct),only_norm=float((score(b,1,gt)-score(a,1,gt)).mean()))
                r.update(n=len(groups),reason='uncertain')
                r['history'].append(test)
                if test['signal']:
                    r['reason']='signal';break
                left=120-len(groups)
                if left and sign(groups+[1]*left)['p']>ALPHA:
                    r['reason']='futility';break
            r['groups']=groups
    return result
def summary(data):
    for k in ['all',*next(iter(data.values()))]:
        rows=[r for v in data.values() for key,r in v.items() if k in ('all',key)]
        n=sum(r['n'] for r in rows)
        print(k,n,Counter(r['reason'] for r in rows),Counter(r['n'] for r in rows),Counter(r['temperature'] for r in rows))
        print('changes selection',sum(r['switches'] for r in rows),'reserve',*[sum(r['history'][-1][f] for r in rows if r['n']) for f in ('raw','normalized')],3*n)
if __name__=='__main__':
    data={s:run(s) for s in range(91000,91100)}
    m.write(Path(sys.argv[1]),data)
    summary(data)
