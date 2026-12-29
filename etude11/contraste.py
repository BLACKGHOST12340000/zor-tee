"""Exact conditional randomization of four repeated outputs per family."""
from collections import Counter
def contrast(old,new):
    panels=[old['anchor'],old['repeat'],new['anchor'],new['repeat']]
    ids=[[(x['task'],x['lang']) for x in panel] for panel in panels]
    if not all(z==ids[0] and len(z)==72 for z in ids):raise ValueError('témoins incompatibles')
    dist={0:1};observed=0
    for start in range(0,72,3):
        scores=[]
        for i,j,k,l in [(0,1,2,3),(0,2,1,3),(0,3,1,2)]:
            s=0
            for t in range(start,start+3):
                a,b,c,d=[panels[h][t]['hash'] for h in (i,j,k,l)]
                s+=sum(x!=y for x in (a,b) for y in (c,d))-2*((a!=b)+(c!=d))
            scores.append(s)
        observed+=scores[0]
        nxt=Counter()
        for x,n in dist.items():
            for y in scores:nxt[x+y]+=n
        dist=nxt
    p=sum(n for x,n in dist.items() if x>=observed)/3**24
    return dict(p=p,excess_disagreement=observed/288,alert=p<=.005)
