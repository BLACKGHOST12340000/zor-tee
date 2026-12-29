"""Measured CPU experiment on actual learned classifiers. Not chat inference."""
import os
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[k]='1'
import sys,json,time,copy,random,statistics as st
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from protocole import *
import numpy as np, sklearn
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
import entrainer
SEED=81703
TEMPS=[1.,.4,.7,1.4,2.,3.]
def features(prompt):
    # Existing parser resolves subject. Preserve the signed numeric distance.
    desc,letter=entrainer.parse(prompt)
    lines=prompt.splitlines()[1:]
    vals={l.split(' | ')[0]:int(l.rsplit(' ',1)[1]) for l in lines}
    return desc+' signed '+str(vals['?']-vals[letter]).replace('-','neg'),letter

def quantized(model,bits):
    replica=copy.deepcopy(model)
    tensors=replica.coefs_ if hasattr(replica,'coefs_') else [replica.coef_]
    biases=replica.intercepts_ if hasattr(replica,'intercepts_') else [replica.intercept_]
    before=[t.copy() for t in tensors]
    if bits<64:
        for t in tensors:
            levels=2**(bits-1)-1
            scale=float(abs(t).max())/levels
            if scale:t[:]=np.clip(np.rint(t/scale),-levels,levels).astype(np.int8)*scale
    return replica,dict(bits=bits,weight_id=digest([t.tolist() for t in tensors+biases]),
                  changed=sum(int((t!=u).sum()) for t,u in zip(before,tensors)),
                  max_levels=max(len(np.unique(t)) for t in tensors))
def temperature(p,t):
    v=np.power(np.maximum(p,1e-14),1/t)
    return v/v.sum()
def study(folder):
    folder.mkdir(exist_ok=False,parents=True)
    split=portions(SEED)
    m.write(folder/'plan.json',dict(seed=SEED,split=split,temps=TEMPS,looks=[40,80,120],
         alpha=.05/18,min_delta=1,sklearn=sklearn.__version__,numpy=np.__version__,activated=False))
    def items(part,shift=False):
        for i,k in enumerate(split[part]):
            yield from task(SEED,part,i,k,shift)
    train=list(items('train'))
    vec=CountVectorizer(ngram_range=(1,3),token_pattern=r'(?u)\b\w+\b',binary=True)
    x=vec.fit_transform(features(r['prompt'])[0] for r in train)
    y=['YNU'.index(r['expected'][0]) for r in train]
    models={'logit':LogisticRegression(C=1.,max_iter=400),
            'mlp':MLPClassifier((48,),max_iter=400,batch_size=48,random_state=912,tol=.00005)}
    engines={};meta={}
    for name,obj in models.items():
        obj.fit(x,y)
        check(list(obj.classes_)==[0,1,2],'classes')
        for bits in (64,8,4):
            k=f'{name}-{bits}'
            engines[k],meta[k]=quantized(obj,bits)
    m.write(folder/'identites.json',meta)
    records={k:[] for k in engines}
    log=(folder/'mesures.jsonl').open('x',encoding='utf8')
    def collect(part,temps,shift=False):
        order=list(engines)
        rng=random.Random(6320)
        for row in items(part,shift):
            desc,letter=features(row['prompt'])
            check(letter==row['expected'][-1],'subject')
            v=vec.transform([desc]); target='YNU'.index(row['expected'][0])
            rng.shuffle(order)
            for name in order:
                tests=list(temps[name]);rng.shuffle(tests)
                for t in tests:
                    tic=time.perf_counter_ns()
                    raw=engines[name].predict_proba(v)[0]
                    p=temperature(raw,t)
                    elapsed=(time.perf_counter_ns()-tic)/1e6
                    score=100*(1-float(np.square(p-np.eye(3)[target]).sum())/2)
                    data=dict(id=row['id'],lang=row['lang'],phase='shift' if shift else part,
                        temp=t,score=score,correct=int(p.argmax()==target),label=int(p.argmax()),
                        delta=float(np.abs(p-raw).max()),ms=elapsed,prob=p.tolist())
                    records[name].append(data)
                    print(json.dumps(dict(engine=name,**data)),file=log)
        log.flush()
    def data(k,phase,t):
        return [r for r in records[k] if r['phase']==phase and r['temp']==t]
    collect('selection',{k:TEMPS for k in engines})
    frozen={}
    for name in engines:
        scores={t:st.mean(r['score'] for r in data(name,'selection',t)) for t in TEMPS}
        best=max(TEMPS[1:],key=scores.get)
        frozen[name]=dict(scores=scores,candidate=best,eligible=scores[best]-scores[1.]>=1.)
    m.write(folder/'choix.json',frozen)
    grid={k:[1.,r['candidate']] for k,r in frozen.items()}
    collect('reserve',grid)
    collect('reserve',grid,True)
    log.close()
    report={}
    for name,rows in records.items():
        cand=frozen[name]['candidate']
        out=dict(candidate=cand,eligible=frozen[name]['eligible'],calls=len(rows),median_ms=st.median(r['ms'] for r in rows),
                 probability_changed=sum(r['delta']>1e-9 for r in rows if r['temp']!=1))
        for phase in ('reserve','shift'):
            b=data(name,phase,1);a=data(name,phase,cand)
            check([r['id'] for r in a]==[r['id'] for r in b],'pairing')
            diffs=[v['score']-u['score'] for u,v in zip(b,a)]
            groups=[st.mean(diffs[i:i+3]) for i in range(0,len(diffs),3)]
            ref=data(name.rsplit('-',1)[0]+'-64',phase,1)
            out[phase]=dict(base_score=st.mean(r['score'] for r in b),candidate_score=st.mean(r['score'] for r in a),
                 accuracy=st.mean(r['correct'] for r in b),temp_flips=sum(u['label']!=v['label'] for u,v in zip(b,a)),
                 weight_flips=sum(u['label']!=v['label'] for u,v in zip(b,ref)),
                 mean_tv=st.mean(.5*sum(abs(x-y) for x,y in zip(u['prob'],v['prob'])) for u,v in zip(b,ref)),
                 languages={l:st.mean(diffs[i::3]) for i,l in enumerate(LANG)},
                 history=[verdict(groups[:n],.05/18,1.) for n in (40,80,120)])
        out['review_only']=bool(out['eligible'] and out['reserve']['history'][-1]['signal'] and
            min(v for phase in ('reserve','shift') for v in out[phase]['languages'].values())>=0)
        out['activated']=False
        report[name]=out
    m.write(folder/'resultats.json',report)
    for k,r in report.items():print(k,r['candidate'],r['eligible'],r['reserve']['accuracy'],r['reserve']['history'][-1],r['reserve']['weight_flips'],r['review_only'])
if __name__=='__main__':study(Path(sys.argv[1]))
