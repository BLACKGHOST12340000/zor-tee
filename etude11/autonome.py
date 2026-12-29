"""Standard-library-only benchmark. Learned categorical classifier, no LLM."""
import sys,json,random,math,bisect
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import ancien,derive
from protocole import *
from collections import Counter,defaultdict
SEED=801116
ROOT=Path(__file__).resolve().parent
def parse(text):
    cards={}
    for line in text.splitlines()[1:]:
        key,desc=line.split(' | ')
        subject,cond=desc.split(' : ')
        op,n=cond.rsplit(' ',1)
        if key=='?':query=subject,op,int(n)
        else:cards[subject]=key,op,int(n)
    subject,right,y=query
    key,left,x=cards[subject]
    delta=max(-2,min(2,y-x))
    return key,[left+'|'+right,left+str(delta),right+str(delta),str(delta)]
def samples(phase,structs):
    return [q for i,k in enumerate(structs) for q in task(SEED,phase,i,k)]
def fit(data):
    counts=defaultdict(Counter)
    for q in data:
        _,feats=parse(q['prompt'])
        for f in feats:counts[f][q['expected'][0]]+=1
    return counts
def logits(model,q):
    key,feats=parse(q['prompt'])
    return key,[sum(math.log(1+model.get(f,{}).get(y,0)) for f in feats) for y in 'YNU']
def profile(raw,t,k,p,bits):
    key,values=raw
    check(t>0 and 1<=k<=3 and 0<p<=1,'profile')
    if bits<64:
        scale=max(values)/(2**bits-1)
        if scale:values=[round(x/scale)*scale for x in values]
    ids=sorted(range(3),key=lambda j:-values[j])[:k]
    w=[math.exp((values[j]-values[ids[0]])/t) for j in ids]
    total=sum(w)
    cut=next((i+1 for i in range(len(w)) if sum(w[:i+1])>=p*total),len(w))
    w=w[:cut];total=sum(w)
    return (['YNU'[j]+':'+key for j in ids[:cut]],[sum(w[:i+1])/total for i in range(cut)])
def draw(table,rng):
    return [labels[bisect.bisect_right(cdf,rng.random())] for labels,cdf in table]
def evaluate(table,gold):
    return sum(sum((cdf[j]-(cdf[j-1] if j else 0)) for j,y in enumerate(labels) if y==target) for (labels,cdf),target in zip(table,gold))/len(gold)
def compare_models(count):
    pool=sum(original_split(SEED).values(),[])
    split=dict(train=pool[:117],selection=pool[117:141],anchor=pool[141:165],reserve=pool[165:])
    check(len(set(sum(split.values(),[])))==225,'partition')
    model=fit(samples('train',split['train']))
    profiles={'reference':(1.,3,1.,64),'temperature':(3.,3,1.,64),'top_k':(1.,1,1.,64),'top_p':(1.,3,.7,64),'logits4':(1.,3,1.,4)}
    def tables(phase):
        qs=samples(phase,split[phase]);raw=[logits(model,q) for q in qs]
        return {key:[profile(r,*opt) for r in raw] for key,opt in profiles.items()},[q['expected'] for q in qs]
    sel,y=tables('selection')
    scores={k:evaluate(v,y) for k,v in sel.items()}
    chosen=max(scores,key=scores.get)
    reserve,y=tables('reserve')
    perf={k:evaluate(reserve[k],y) for k in ('reference',chosen)}
    data,_=tables('anchor')
    result={}
    for key in profiles:
        stats=Counter()
        for i in range(count):
            rng=random.Random(SEED+100000*i)
            ref=data['reference']
            x,y=draw(ref,rng),draw(ref,rng)
            n=derive.budget(x,y);t=ancien.budget(x,y)
            a=[draw(ref,rng) for _ in range(n)]
            b=[draw(data[key],rng) for _ in range(n)]
            prev=ancien.guarded(a[:t],b[:t]);now=derive.guarded(a,b)
            stats['p10']+=prev['alert'];stats['p11']+=now['alert']
            stats['unusable']+=now['p'] is None
            stats['generations']+=72*(2+2*n)
        result[key]=dict(stats)
        print(key,dict(stats),flush=True)
    return dict(seed=SEED,replications=count,split=split,profiles=profiles,selection=scores,chosen=chosen,reserve=perf,drift=result,publication_ready=False)
if __name__=='__main__':
    report=compare_models(int(sys.argv[2]) if len(sys.argv)>2 else 300)
    out=Path(sys.argv[1])
    with out.open('x',encoding='utf8') as f:json.dump(report,f,indent=2)
    print(report['reserve'])
