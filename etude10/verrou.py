"""CPU experiment with globally disjoint holdout and two evaluation wordings."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import cpu as c
from protocole import *
import numpy as np
from collections import Counter
NEW=[['précisément','pas moins de','pas plus de','strictement plus de','strictement moins de'],
     ['precisely','not less than','not greater than','strictly greater than','strictly below'],
     ['تحديدا','ليس أقل من','ليس أكثر من','أكبر من','أصغر من']]
pool=sum(original_split(101032).values(),[])
held=pool[:60]
grid=c.TEMPS+[4.,6.,9.,12.]
def rowset(seed,phase,items,novel=False):
    xx=[];yy=[]
    for i,k in enumerate(items):
        for j,q in enumerate(task(seed,phase,i,k)):
            lines=q['prompt'].splitlines()
            if novel:
                for h in range(1,len(lines)):
                    prefix,cond=lines[h].split(' : ')
                    op,n=cond.rsplit(' ',1)
                    lines[h]=prefix+' : '+NEW[j][m.OPS[j].index(op)]+' '+n
            text='\n'.join(lines)
            desc,letter=c.features(text)
            check(letter==q['expected'][-1],'subject')
            xx.append(desc);yy.append('YNU'.index(q['expected'][0]))
    return xx,np.array(yy)
def score(p,y,t):
    z=np.maximum(p,1e-14)**(1/t)
    z/=z.sum(1,keepdims=True)
    check(np.array_equal(z.argmax(1),p.argmax(1)),'rank')
    return 100-50*((z-np.eye(3)[y])**2).sum(1)
def train(seed):
    items=pool[60:].copy()
    random.Random(seed).shuffle(items)
    check(len(set(items+held))==225,'split')
    x,y=rowset(seed,'train',items[:117])
    s,g=rowset(seed,'selection',items[117:])
    vec=c.CountVectorizer(ngram_range=(1,3),token_pattern=r'(?u)\b\w+\b',binary=True)
    X=vec.fit_transform(x);S=vec.transform(s)
    models={'logit':c.LogisticRegression(max_iter=400),'mlp':c.MLPClassifier((48,),max_iter=400,batch_size=48,random_state=seed,tol=.00005)}
    fitted=[]
    for name,e in models.items():
        e.fit(X,y)
        for bits in (64,8,4):
            obj,meta=c.quantized(e,bits)
            p=obj.predict_proba(S)
            means=[float(score(p,g,t).mean()) for t in grid]
            fitted.append((dict(seed=seed,engine=name,bits=bits,identity=meta['weight_id'],scores=means,
                    old=grid[np.argmax(means[:6])],new=grid[np.argmax(means)]),obj))
    return vec,fitted
def run(out):
    out.mkdir()
    m.write(out/'plan.json',dict(held=held,pool=pool[60:],grid=grid,seeds=[101100,101199],novel=NEW))
    trained=[train(i) for i in range(101100,101200)]
    m.write(out/'choices.json',[r for _,models in trained for r,_ in models])
    rows=[]
    for novel in (False,True):
        x,y=rowset(101032,'reserve',held,novel)
        for v,models in trained:
            X=v.transform(x)
            for r,obj in models:
                p=obj.predict_proba(X)
                label=p.argmax(1)
                if r['bits']==64:ref=label
                scores=[score(p,y,t) for t in (1.,r['old'],r['new'])]
                d=(scores[2]-scores[1]).reshape(-1,3).mean(1).tolist()
                rows.append(dict(**r,novel=novel,correct=int(sum(label==y)),changes=int(sum(label!=ref)),
                    means=[float(a.mean()) for a in scores],groups=d,test=verdict(d,.05/1200,1.)))
    m.write(out/'results.json',rows)
    for novel in (False,True):
        for engine in ('logit','mlp','all'):
            z=[r for r in rows if r['novel']==novel and engine in (r['engine'],'all')]
            print(novel,engine,len(z),Counter(r['new'] for r in z),sum(r['new']!=r['old'] for r in z))
            print('accuracy',sum(r['correct'] for r in z),len(z)*180,'means',np.mean([r['means'] for r in z],axis=0),'signals',sum(r['test']['signal'] for r in z),'loss',sum(r['test']['delta']<0 for r in z),'switches',[sum(r['changes'] for r in z if r['bits']==b) for b in (8,4)])
if __name__=='__main__':run(Path(sys.argv[1]))
