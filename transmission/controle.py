"""Cross-check the recorded transports and compare per case, not just totals."""
import json,hashlib
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parent
def read(name):
    return [json.loads(s) for s in (root/(name+'.jsonl')).read_text().splitlines()]
def require(b):
    if not b:raise ValueError('inconsistent evidence')
cases=read('cas')
before,after,straight=map(read,['ancien','resultats','droits'])
require(len(cases)==len(before)==len(after)==120 and len(straight)==60)
require(hashlib.sha256((root/'cas.jsonl').read_bytes()).hexdigest()==(root/'gel.sha256').read_text().split()[0])
tot=Counter()
for j,(a,b) in enumerate(zip(before,after)):
    require(a[0]==b[0]==j and a[1:3]==b[1:3] and a[3] is None and b[3] is b[2])
    require(a[4]==b[4]=='fixture')
    expected=cases[j][3]
    require(b[1]==(('VP' if b[2] else 'FN') if expected else ('FP' if b[2] else 'VN')))
    tot[b[1]]+=1
require(straight==[r for r in after if '«' in cases[r[0]][-1]])
require(len(read('chat'))==2)
for bank,t in read('chat'):
    require(t==dict(observed=120,review_diff=0,decision_diff=0))
print(json.dumps(dict(after=tot,matched=len(after),matched_ascii=len(straight))))
