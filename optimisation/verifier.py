"""Compare archived decisions by text. Check counts without any inference service."""
from pathlib import Path
from collections import Counter
import json,hashlib
base=Path(__file__).resolve().parent
def rows(file):
    return [json.loads(line) for line in (base/(file+'.jsonl')).read_text(encoding='utf8').splitlines()]
def require(condition):
    if not condition:
        raise ValueError('Evidence mismatch')
for file in base.glob('*.sha256'):
    for line in file.read_text().splitlines():
        digest,name=line.split('  ')
        folder=base.parent if file.name=='version.sha256' else base
        require(hashlib.sha256((folder/name).read_bytes()).hexdigest()==digest)
triage=iter(rows('triage'))
for original,final in [('base180','final180'),('base216','mesure-v'),('temoin','evaluation-v'),('avant','audit-v')]:
    sets={}
    for old,new in zip(rows(original),rows(final),strict=True):
        require(old[:6]==new[:6])
        k,l,rule,i,y,s,label,review,diagnostic,reasons=new
        t=next(triage)
        require(t[:5]==[k,l,i,y,label] and t[5]['review']==review)
        require(t[5]['needs_human']==(not t[5]['blocked'] and (review or t[5]['additional_review'])))
        c=sets.setdefault(k,Counter())
        c['n']+=1
        c['correct']+=label in ('VP','VN')
        c['gained']+=label in ('VP','VN') and old[6] in ('FP','FN')
        c['lost']+=label in ('FP','FN') and old[6] in ('VP','VN')
        c['silent_FN']+=label=='FN' and not review and rule!='review'
        c['remaining']+=label=='FN' and not t[5]['needs_human'] and rule!='review'
    for k,c in sets.items():
        last=json.loads((base/(final+'.json')).read_text())[k]
        extra=json.loads((base/'triage.json').read_text())[k]
        require(all(last[x]==c[x] for x in ['n','correct','silent_FN']))
        require(c['remaining']==extra['silent_strict'])
        print(k,dict(c))
require(next(triage,None) is None)
