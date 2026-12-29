"""Split-direction randomization test for categorical changes under high noise."""
from ancien import compare
from ancien import guarded as legacy
from collections import Counter
ALPHA=.001
def budget(a,b):
    if len(a)!=72 or len(b)!=72:raise ValueError('pilot')
    d=sum(x!=y for x,y in zip(a,b))
    return 4 if d<=2 else 8 if d<=18 else 16 if d<=24 else 32 if d<=29 else 96

from functools import lru_cache

@lru_cache(None)
def probability(w,l):
    if w<=l:return 1.
    n=w+l
    count=1;term=1
    for j in range(1,l+1):
        term=term*(n-j+1)//j
        count+=term
    return count/(1<<n)

def result(w,l,n):
    if not (w+l):return dict(rounds=n,alert=False,p=None,status='no_information')
    p=probability(w,l)
    return dict(rounds=n,alert=p<=ALPHA,p=p,status='signal' if p<=ALPHA else 'inconclusive',wins=w,losses=l)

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
    h=n//2
    shifts=[]
    for x,y in zip(zip(*a),zip(*b)):
        d=Counter(y[:h]);d.subtract(x[:h]);shifts.append(d)
    w=l=0
    for i in range(h,n):
        score=0
        for j,(d,x,y) in enumerate(zip(shifts,a[i],b[i])):
            score+=d[y]-d[x]
            if j%3==2:
                w+=score>0;l+=score<0;score=0
    return result(w,l,n)

def panels(old,new):
    a=old['panels'];b=new['panels']
    ids=[(v['task'],v['lang']) for v in old['anchor']]
    if len(set(ids))!=72 or any([(x['task'],x['lang']) for x in row]!=ids for row in a+b):raise ValueError('ancres incompatibles')
    def hashes(rows):return [[x['hash'] for x in row] for row in rows]
    return guarded(hashes(a),hashes(b))
