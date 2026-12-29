import collections,json
from pathlib import Path
rows=[json.loads(l) for l in Path(__file__).with_name('resultats.jsonl').read_text().splitlines()]
assert len(rows)==len({tuple(r[:4]) for r in rows})==630
for col in [6,7]:
 t=collections.defaultdict(collections.Counter)
 for r in rows:
    l,n,p,k=r[:4];state,size,exact=r[col]
    positive=k in ('standard','paraphrase','libre','mixte')
    for label in [k,'positifs' if positive else 'autres',str(n) if positive else 'autres_profondeurs',l if positive else 'autres_langues']:
        t[label][state]+=1
        if positive and exact and state=='review':t[label]['exact']+=1
 print(json.dumps(t,indent=2))
