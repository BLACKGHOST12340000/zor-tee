"""Fresh reference and follow-up panels after independent pilot."""
from math import comb
from functools import lru_cache

def budget(a,b):
    if len(a)!=72 or len(b)!=72:raise ValueError('pilot')
    changes=sum(x!=y for x,y in zip(a,b))
    return 4 if changes<=2 else 8 if changes<=18 else 16

@lru_cache(None)
def prob(w,l):
    return sum(comb(w+l,k) for k in range(l+1))/2**(w+l)

def compare(a,b):
    n=len(a)
    if n not in (4,8,16) or len(b)!=n or any(len(r)!=72 for r in a+b):raise ValueError('panels')
    half=n//2
    # Learn per-task changes on the first half only.
    counts=[{} for _ in range(72)]
    for i in range(half):
        for d,x,y in zip(counts,a[i],b[i]):
            if x!=y:
                d[x]=d.get(x,0)-1
                d[y]=d.get(y,0)+1
    w=l=0
    for i in range(half,n):
        score=0
        for j,(d,x,y) in enumerate(zip(counts,a[i],b[i])):
            if x!=y:score+=d.get(y,0)-d.get(x,0)
            if j%3==2:
                w+=score>0
                l+=score<0
                score=0
    p=prob(w,l)
    return dict(p=p,wins=w,losses=l,ties=half*24-w-l,rounds=n,alert=p<=.005)

def guarded(a,b):
    result=compare(a,b)
    duplicate=any(x==y for v in (a,b) for x,y in zip(v,v[1:]))
    if duplicate:
        stable=all(all(row==v[0] for row in v) for v in (a,b))
        return dict(rounds=len(a),alert=False,p=None,status='constant_panels' if stable else 'possible_dependence',
                    changed_tasks=sum(x!=y for x,y in zip(a[0],b[0])) if stable else None)
    if not result['wins']+result['losses']:
        return dict(rounds=len(a),alert=False,p=None,status='no_information')
    return dict(result,status='signal' if result['alert'] else 'inconclusive')

def panels(old,new):
    a=old['panels'];b=new['panels']
    ids=[(v['task'],v['lang']) for v in old['anchor']]
    if any([(x['task'],x['lang']) for x in row]!=ids for row in a+b):raise ValueError('ancres incompatibles')
    def hashes(rows):return [[x['hash'] for x in row] for row in rows]
    return guarded(hashes(a),hashes(b))
