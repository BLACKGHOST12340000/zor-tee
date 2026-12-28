"""Paired selection and confirmation. Null hypothesis and two real-effect sizes."""
import random,json
from mizan_auto import compare,summary,pareto
def make(v):
    return dict(score=100*int(v),ms=1,tokens=1,critical=False,claim_ok=v,source_ok=v,format_ok=True)
ok,bad=make(True),make(False)
for ref,alt in ((.94,.94),(.90,.97),(.80,.98)):
    for deep in [False,True]:
        counts=dict(screened=0,signal=0,right=0,early=0)
        n,m=(96,192) if deep else (48,48)
        for seed in range(500):
            def rows(k,v,size):
                rng=random.Random(f'fresh/{seed}/{k}')
                return {i:(ok if rng.random()<v else bad) for i in range(size)}
            data=[rows(i,v,n) for i,v in enumerate((ref,alt,ref,ref))]
            table={i:summary(v) for i,v in enumerate(data)}
            options=[i for i in pareto(table) if i and set(compare(data[0],data[i],'quality',.01)['reasons'])<={'noise'}]
            if not options:continue
            counts['screened']+=1
            chosen=max(options,key=lambda k:table[k]['quality'])
            a=rows('R0',ref,2*m);b=rows('R'+str(chosen),alt if chosen==1 else ref,2*m)
            for stop in (m,2*m):
                test=compare({i:a[i] for i in range(stop)},{i:b[i] for i in range(stop)},'quality',.005)
                if test['signal'] and all(sum(b[i]['score']-a[i]['score'] for i in range(stop) if i//12%2==j)>=0 for j in (0,1)):
                    counts['signal']+=1
                    counts['early']+=stop==m
                    counts['right']+=chosen==1 and alt>ref
                    break
        print(json.dumps(dict(ref=ref,alt=alt,deep=deep,runs=500,**counts)),flush=True)
