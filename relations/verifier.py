import json,hashlib,collections
from pathlib import Path
base=Path(__file__).resolve().parent
def check(b):
    if not b:raise ValueError('inconsistent evidence')
for f in ('code','livraison','lot','reserve'):
    for line in (base/(f+'.sha256')).read_text().splitlines():
        h,name=line.split('  ')
        folder=base.parent if f in ('code','livraison') else base
        check(hashlib.sha256((folder/name).read_bytes()).hexdigest()==h)
def rows(f):
    return map(json.loads,(base/(f+'.jsonl')).read_text().splitlines())
for old,new,n in [('base','final',1656),('avant','retest',90),('ancien','livre',90)]:
    tot=collections.defaultdict(collections.Counter)
    for a,b in zip(rows(old),rows(new),strict=True):
        check(a[:6]==b[:6])
        k,l,c,i,y,s,label,v,d,r=b
        check(y==(label in ('VP','FN')))
        if c=='review':check(v==(label in ('VP','FP')))
        t=tot[k]
        t['n']+=1
        t['correct']+=label in ('VP','VN')
        t['silent']+=label=='FN' and not v
        t['lost']+=a[6] in ('VN','VP') and label in ('FP','FN')
        t['gain']+=a[6] in ('FP','FN') and label in ('VP','VN')
    check(sum(t['n'] for t in tot.values())==n)
    reported=json.loads((base/(new+'.json')).read_text())
    for k,t in tot.items():
        check(all(t[j]==reported[k][j] for j in ['n','correct','silent']))
        print(new,k,dict(t))
