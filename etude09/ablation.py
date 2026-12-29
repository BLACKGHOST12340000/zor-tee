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
            if not batches:
                q,gt=batch('reserve',0,40)
                batches[0]=([v.transform(z) for z in q],gt)
            matrices,gt=batches[0]
            a,b=[model.predict_proba(z) for z in matrices]
            key=f'{name}-{bits}'
            check(t==previous[str(seed)][key]['temperature'] and meta['weight_id']==previous[str(seed)][key]['weight'],'training changed')
            obs={}
            for axis,p,temp in [('raw',a,1),('temp',a,t),('norm',b,1),('both',b,t)]:
                obs[axis]=[float(score(p,temp,gt).mean()),int(sum(p.argmax(1)==gt))]
            check(abs(obs['both'][0]-obs['raw'][0]-previous[str(seed)][key]['history'][0]['delta'])<1e-8,'delta')
            result[key]=obs
    return result
if __name__=='__main__':
    previous=json.loads(Path(__file__).with_name('essais.json').read_text())
    data={s:run(s) for s in range(91000,91100)}
    m.write(Path(sys.argv[1]),data)
    for name in ('logit','mlp',''):
        for axis in ['raw','temp','norm','both']:
            z=[r[axis] for v in data.values() for k,r in v.items() if k.startswith(name)]
            print(name,axis,np.mean(z,axis=0),sum(x[1] for x in z),len(z)*120)
