"""Exploratory transfer to alternate forms. Uses the frozen original settings."""
import entrainer as e
import numpy as np, json
from pathlib import Path
root=Path(__file__).resolve().parent
frozen=json.loads((root/'preuves/modeles/frozen.json').read_text())
other=[['ni plus ni moins que','au minimum','au maximum','davantage que','en dessous de'],
       ['equal to','no fewer than','no more than','above','below'],
       ['ما يساوي','ما لا يقل عن','ما لا يزيد على','ما يزيد على','ما دون']]
from mizan_auto import OPS
train=[e.case(687342,'T',i) for i in range(9600)]
vec=e.CountVectorizer(ngram_range=(1,3),token_pattern=r'(?u)\b\w+\b',binary=True)
x=vec.fit_transform(e.parse(c['prompt'])[0] for c in train)
y=['YNU'.index(c['expected'][0]) for c in train]
cases=[e.case(23946,'D',i) for i in range(600)]
def reform(c):
    l=['fr','en','ar'].index(c['lang'])
    v=c['prompt']
    for a,b in sorted(zip(OPS[l],other[l]),key=lambda p:-len(p[0])):
        v=v.replace(' : '+a+' ',' : '+b+' ')
    return v
for k,model in [('logistique',e.LogisticRegression(C=1,max_iter=200)),
        ('neuronal',e.MLPClassifier((40,),batch_size=128,max_iter=80,random_state=301,early_stopping=True))]:
    model.fit(x,y)
    for alt in [False,True]:
        inputs=[e.parse(reform(c) if alt else c['prompt'])[0] for c in cases]
        probs=model.predict_proba(vec.transform(inputs)).clip(1e-12,1)
        labels=np.array(['YNU'.index(c['expected'][0]) for c in cases])
        for t in [1.,{'mid':.8,'low':.55,'high':1.25}[frozen[k]['challenger']]]:
            p=probs**(1/t);p/=p.sum(1,keepdims=True)
            print(json.dumps(dict(engine=k,paraphrase=alt,temperature=t,
                accuracy=float((p.argmax(axis=1)==labels).mean()),
                score=float(100*(1-((p-np.eye(3)[labels])**2).sum(1).mean()/2)))))
