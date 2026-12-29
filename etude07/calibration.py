"""Read-only comparison on independently reviewed, paired FR/EN/AR trials."""
from math import ceil,comb,isfinite
from statistics import median
import json,sys
LANG=('fr','en','ar')
AXES=('unsupported','incomplete','imprecise','unjustified','error')
KEYS={'profile','family','lang','intent','answerable','action','ms','tokens','faithful','complete','precise'}
def check(ok):
    if not ok:raise ValueError('incomplete or inconsistent paired observations')
def index(rows):
    out={}
    for v in rows:
        check(type(v)==dict and set(v)==KEYS)
        check(all(type(v[k]) is str and v[k].strip() for k in ('profile','family','lang','intent','action')))
        check(v['lang'] in LANG and v['intent'] in ('exact','threshold','both'))
        check(v['action'] in ('kept','corrected','withheld','error'))
        check(all(type(v[k]) is bool for k in ('answerable','faithful','complete','precise')))
        check(type(v['ms']) in (int,float) and 0<v['ms']<1e10 and isfinite(v['ms']))
        check(type(v['tokens']) is int and 0<=v['tokens']<=10**9)
        shown=v['action'] in ('kept','corrected')
        if not shown:check(not any(v[k] for k in ('faithful','complete','precise')))
        else:check(v['tokens']>0)
        key=(v['family'],v['lang'])
        block=out.setdefault(v['profile'],{})
        check(key not in block)
        block[key]=dict(v,unsupported=shown and (not v['faithful'] or not v['answerable']),
              incomplete=shown and not v['complete'],imprecise=shown and not v['precise'],
              unjustified=v['action']=='withheld' and v['answerable'],error=v['action']=='error',
              useful=shown and v['answerable'] and v['faithful'] and v['complete'] and v['precise'])
    check('base' in out and len(out)>=2)
    ref=out['base']
    for group in out.values():
        check(group.keys()==ref.keys())
        for (f,l),v in group.items():
            check((f,'fr') in ref)
            for k in ('intent','answerable'):check(v[k]==ref[f,'fr'][k])
    check(len(ref)==3*len({f for f,l in ref}))
    return out

def plan(group):
    # Fail on a missing stratum even when every profile omitted it.
    check(len(group)==180)
    for intent in ('exact','threshold','both'):
        for answerable in (True,False):
            check(any(x['intent']==intent and x['answerable']==answerable for x in group.values()))

def summary(group):
    vals=[group[k] for k in sorted(group)]
    times=sorted(v['ms'] for v in vals)
    answered=sum(v['answerable'] for v in vals)
    useful=sum(v['useful'] for v in vals)
    return dict(n=len(vals),answerable=answered,useful=useful,
         correct_abstention=sum(not v['answerable'] and v['action']=='withheld' for v in vals),
         repairs=sum(v['action']=='corrected' for v in vals),
         **{k:sum(v[k] for v in vals) for k in AXES},
         median_ms=median(times),p95_ms=times[ceil(.95*len(times))-1],
         ms_per_useful=sum(times)/useful if useful else None,
         tokens_per_useful=sum(v['tokens'] for v in vals)/useful if useful else None)

def diagnostics(a,b):
    reasons=[]
    for label,select in [('global',lambda v:True)]+[(l,lambda v,l=l:v['lang']==l) for l in LANG]+[
            (l+'/'+i,lambda v,l=l,i=i:v['lang']==l and v['intent']==i)
            for l in LANG for i in ('exact','threshold','both')]:
        k=[k for k in a if select(a[k])]
        if not k:continue
        for axis in AXES+('useful',):
            delta=sum(b[i][axis]-a[i][axis] for i in k)
            if (delta<0 if axis=='useful' else delta>0):reasons.append(label+'/'+axis)
        if label in LANG:
            x,y=[summary({i:g[i] for i in k}) for g in (a,b)]
            if not x['useful'] or not y['useful']:reasons.append(label+'/empty')
            else:
                for resource in ('ms_per_useful','tokens_per_useful','p95_ms'):
                    if y[resource]>x[resource]:reasons.append(label+'/'+resource)
    if any(v['unsupported'] for v in b.values()):reasons.append('unsupported')
    if any(v['error'] for v in b.values()):reasons.append('error')
    return reasons

def decision(a,b,alpha):
    check(0<alpha<1 and a.keys()==b.keys())
    x,y=summary(a),summary(b)
    reasons=diagnostics(a,b)
    if not x['useful'] or not y['useful']:reasons.append('no_denominator')
    else:
        if y['ms_per_useful']>.95*x['ms_per_useful']:reasons.append('effect')
        for k in ('p95_ms','tokens_per_useful'):
            if y[k]>x[k]:reasons.append(k)
    # A question and its translations form one observation. Count ties separately.
    families=sorted({f for f,l in a})
    if len(families)<30:reasons.append('small')
    diffs=[sum(.95*a[f,l]['ms']-b[f,l]['ms'] for l in LANG) for f in families]
    w=sum(d>1e-8 for d in diffs)
    losses=sum(d< -1e-8 for d in diffs)
    p=sum(comb(w+losses,i) for i in range(losses+1))/2**(w+losses)
    if p>alpha:reasons.append('noise')
    return dict(families=len(families),wins=w,losses=losses,p=p,alpha=alpha,reasons=reasons,
                review=not reasons,activated=False)

def shortlist(rows):
    groups=index(rows)
    table={k:summary(g) for k,g in groups.items()}
    plan(groups['base'])
    survivors=[]
    for k,g in groups.items():
        if k=='base':continue
        reasons=decision(groups['base'],g,.005)['reasons']
        if not (set(reasons)-{'noise'}):
            survivors.append(k)
    axes=('ms_per_useful','tokens_per_useful','p95_ms')
    def dominates(i,j):
        return (all(table[i][x]<=table[j][x] for x in axes) and table[i]['useful']>=table[j]['useful']
           and (any(table[i][x]<table[j][x] for x in axes) or table[i]['useful']>table[j]['useful']))
    front=sorted(k for k in survivors if not any(dominates(j,k) for j in survivors))
    best=min(front,key=lambda k:(-table[k]['useful'],*(table[k][x] for x in axes),k),default=None)
    return dict(table=table,front=front,finalist=best,activated=False)

def confirm(selection,first,second):
    # Caller supplies a pre-separated second batch through a lazy callback.
    chosen=shortlist(selection)['finalist']
    if not chosen:return dict(status='no_candidate',activated=False)
    seen={r['family'] for r in selection}
    history=[]
    reserve=[]
    for fetch in (first,second):
        batch=fetch()
        fresh={r['family'] for r in batch}
        check(len(fresh)==60 and not seen.intersection(fresh))
        plan(index(batch)['base'])
        seen.update(fresh)
        reserve.extend(batch)
        groups=index(reserve)
        check(set(groups)=={'base',chosen})
        report=decision(groups['base'],groups[chosen],.005)
        history.append(report)
        if report['review'] or any(k not in ('noise','effect') for k in report['reasons']):break
    return dict(finalist=chosen,history=history,status='review' if history[-1]['review'] else 'hold',
        reserve={k:summary(g) for k,g in groups.items()},activated=False)
if __name__=='__main__':
    def read(path):
        with open(path,encoding='utf8') as f:return [json.loads(l) for l in f]
    if len(sys.argv) not in (2,4):raise SystemExit('selection.jsonl [reserve1.jsonl reserve2.jsonl]')
    s=read(sys.argv[1])
    print(json.dumps(shortlist(s) if len(sys.argv)==2 else confirm(s,lambda:read(sys.argv[2]),lambda:read(sys.argv[3])),indent=2,allow_nan=False))
