from pathlib import Path
import json,collections
base=Path(__file__).resolve().parent/'preuves'
def rows(n):return list(map(json.loads,(base/(n+'.jsonl')).read_text().splitlines()))
a=rows('parcours')
assert len(a)==42
for k in a[0]:print(k,collections.Counter(r[k] for r in a if k in r))
r=rows('reserve')
assert len(r)==90
print('reserve',collections.Counter((y,v['status'],b,review,exact) for l,n,i,z,y,b,review,v,exact,s in r))
print('file',collections.Counter((y,v['needs_review']) for l,n,i,z,y,b,review,v,exact,s in r))
