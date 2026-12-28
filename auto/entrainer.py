"""Two genuine CPU classifiers on controlled synthetic prompts. No Ollama calls."""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
import numpy as np,sklearn
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from mizan_auto import case,tail,write
import json,time,sys
from pathlib import Path

def parse(text):
    cards={}
    for line in text.splitlines()[1:]:
        label,desc=line.split(' | ')
        subj,cond=desc.split(' : ')
        op,n=cond.rsplit(' ',1)
        if label=='?':query=subj,op,int(n)
        else:cards[subj]=(label,op,int(n))
    subject,right,m=query
    if subject not in cards:return 'missing','-'
    key,left,n=cards[subject]
    return 'left '+left+' right '+right+' delta '+['less','equal','greater'][(n>m)-(n<m)+1]+' gap '+str(min(abs(n-m),2)),key

def main(folder):
    out=Path(folder)
    out.mkdir(parents=True,exist_ok=False)
    seed=687342
    profiles={'base':1.,'low':.55,'mid':.8,'high':1.25}
    config=dict(seed=seed,training=9600,selection=360,reserve=600,profiles=profiles,
        alpha=.005,minimum=.1,sklearn=sklearn.__version__,numpy=np.__version__)
    write(out/'plan.json',config)
    def sample(phase,n):
        items=[case(seed,phase,i) for i in range(n)]
        parsed=[parse(x['prompt']) for x in items]
        return items,[u for u,v in parsed],[v for u,v in parsed]
    cases,train,keys=sample('T',9600)
    vec=CountVectorizer(ngram_range=(1,3),token_pattern=r'(?u)\b\w+\b',binary=True)
    x=vec.fit_transform(train)
    models={'logistique':LogisticRegression(C=1,max_iter=200),
            'neuronal':MLPClassifier((40,),batch_size=128,max_iter=80,random_state=301,early_stopping=True)}
    for model in models.values():model.fit(x,['YNU'.index(v['expected'][0]) for v in cases])
    trace=(out/'mesures.jsonl').open('x')
    def run(phase,n,engine,names):
        model=models[engine]
        questions,inputs,keys=sample(phase,n)
        matrix=vec.transform(inputs)
        targets=np.array(['YNU'.index(c['expected'][0]) for c in questions])
        rows={}
        assert list(model.classes_)==[0,1,2]
        t0=time.perf_counter_ns()
        raw=model.predict_proba(matrix).clip(1e-12,1)
        elapsed=(time.perf_counter_ns()-t0)/1e6
        for k in names:
            t=profiles[k]
            p=raw**(1/t)
            p/=p.sum(axis=1,keepdims=True)
            if t!=1 and np.allclose(p,raw):raise ValueError('temperature_ignored')
            quality=100*(1-((p-np.eye(3)[targets])**2).sum(axis=1)/2)
            predictions=p.argmax(axis=1)
            grouped={}
            hit=0
            for i,c in enumerate(questions):
                reply='YNU'[predictions[i]]+':'+keys[i]
                hit+=int(reply==c['expected'])
                grouped.setdefault(inputs[i],[]).append(float(quality[i]))
                print(json.dumps([phase,engine,k,c['id'],c['lang'],c['expected'],reply,float(quality[i]),p[i].tolist()]),file=trace)
            rows[k]={v:float(np.mean(z)) for v,z in grouped.items()}
            audit.setdefault(engine,{}).setdefault(phase,{})[k]=dict(top1=hit/n,batch_raw_ms=elapsed,temperature=t,
                mean_probability_shift=float(abs(p-raw).mean()),quality=float(quality.mean()),groups=len(grouped))
        trace.flush()
        return rows
    audit={};frozen={}
    for name in models:
        grid=run('S',360,name,list(profiles))
        means={k:float(np.mean(list(v.values()))) for k,v in grid.items()}
        best=max(list(profiles)[1:],key=means.get)
        frozen[name]=dict(means=means,challenger=best,eligible=means[best]>=means['base']+.1)
    write(out/'frozen.json',frozen)
    for name,item in frozen.items():
        k=item['challenger']
        pair=run('R',600,name,['base',k])
        diffs=[pair[k][i]-v for i,v in pair['base'].items()]
        w=sum(x>1e-9 for x in diffs);l=sum(x< -1e-9 for x in diffs)
        p=tail(w,l)
        audit[name]['test']=dict(candidate=k,p=p,wins=w,losses=l,delta=float(np.mean(diffs)))
        audit[name]['confirmed']=bool(item['eligible'] and p<=.005 and np.mean(diffs)>=.1)
    trace.close()
    write(out/'result.json',audit)
if __name__=='__main__':main(sys.argv[1])
