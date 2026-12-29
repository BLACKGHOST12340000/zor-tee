"""Split-direction randomization test for categorical changes under high noise."""
from ancien import compare
from ancien import guarded as legacy
from collections import Counter
ALPHA=.001
def budget(a,b):
    if len(a)!=72 or len(b)!=72:raise ValueError('pilot')
    d=sum(x!=y for x,y in zip(a,b))
    return 4 if d<=2 else 8 if d<=18 else 16 if d<=24 else 32 if d<=29 else 96

def tail(scores):
    # Exact upper tail over sign swaps. Integer coefficients cannot exceed 2**24.
    weights=[abs(int(x)) for x in scores if x]
    if len(weights)>24:raise ValueError('families')
    if sum(scores)<=0:return 1.0 # conservative shortcut
    loss=sum(-int(x) for x in scores if x<0)
    width=len(weights)+1
    mask=(1<<(width*(loss+1)))-1
    poly=1
    for v in weights:
        if v<=loss:poly=(poly+(poly<<(width*v)))&mask
    return (poly%((1<<width)-1))/2**len(weights) if weights else 1.

def result(scores,n):
    if not any(scores):return dict(rounds=n,alert=False,p=None,status='no_information')
    p=tail(scores)
    return dict(rounds=n,alert=p<=ALPHA,p=p,status='signal' if p<=ALPHA else 'inconclusive',scores=scores)

def dependent(close,far):
    return far-close>.04 and close<.83*far

def serial(a,b):
    n=len(a)
    def rate(gap):
        return sum(x!=y for rows in (a,b) for r,s in zip(rows,rows[gap:]) for x,y in zip(r,s))/(144*(n-gap))
    return dependent(rate(1),rate(n//2))

def guarded(a,b):
    n=len(a)
    if n not in (4,8,16,32,96) or len(b)!=n or any(len(r)!=72 for r in a+b):raise ValueError('panels')
    if serial(a,b):
        return dict(rounds=n,alert=False,p=None,status='serial_dependence')
    if n<=16:
        r=legacy(a,b)
        if r['p'] is not None:
            r['alert']=r['p']<=(.005 if n<=16 else ALPHA)
            r['status']='signal' if r['alert'] else 'inconclusive'
        return r
    if any(len({tuple(x) for x in v})!=n for v in (a,b)):
        return dict(rounds=n,alert=False,p=None,status='possible_dependence')
    # Discard four central observations to separate fitting and evaluation.
    h=n//2-2
    scores=[0]*24
    for j,(x,y) in enumerate(zip(zip(*a),zip(*b))):
        d=Counter(y[:h]);d.subtract(x[:h])
        scores[j//3]+=sum(d[v]-d[u] for u,v in zip(x[-h:],y[-h:]))
    return result(scores,n)

def panels(old,new):
    a=old['panels'];b=new['panels']
    ids=[(v['task'],v['lang']) for v in old['anchor']]
    if len(set(ids))!=72 or any([(x['task'],x['lang']) for x in row]!=ids for row in a+b):raise ValueError('ancres incompatibles')
    def hashes(rows):return [[x['hash'] for x in row] for row in rows]
    return guarded(hashes(a),hashes(b))
