"""Verify paired outcomes, totals and frozen input digests without model calls."""
import hashlib,json,collections
from pathlib import Path
base=Path(__file__).resolve().parent
def check(b):
    if not b:raise ValueError('inconsistent evidence')
for name in ['directs','reserve','nouveau','code','final']:
    h,path=(base/(name+'.sha256')).read_text().strip().split('  ')
    check(hashlib.sha256(((base.parent if name in ('code','final') else base)/path).read_bytes()).hexdigest()==h)
def records(f):
    return map(json.loads,(base/(f+'.jsonl')).read_text().splitlines())
for old,new in [('avant','final'),('reference','retest'),('temoin','livre'),('simple0','simple1')]:
    stats=collections.defaultdict(collections.Counter)
    for x,y in zip(records(old),records(new),strict=True):
        check(x[:6]==y[:6])
        k,lang,rule,i,expected,text,label,review,diag,reason=y
        check(expected==(label in ('VP','FN')))
        if rule=='review':check(review==(label in ('VP','FP')))
        c=stats[k]
        c['n']+=1
        c['correct']+=label in ('VP','VN')
        c['silent']+=rule!='review' and label=='FN' and not review
        c['gained']+=label in ('VP','VN') and x[6] in ('FN','FP')
        c['lost']+=label in ('FN','FP') and x[6] in ('VP','VN')
    reported=json.loads((base/(new+'.json')).read_text())
    for k,c in stats.items():
        check(all(c[j]==reported[k][j] for j in ['n','correct','silent']))
        print(k,dict(c))
