"""Replay and compare old and new records, including abstentions."""
from pathlib import Path
import json,sys,subprocess,collections
base=Path(__file__).resolve().parent
def read(path):
    return list(map(json.loads,path.read_text(encoding='utf8').splitlines()))
for prog,result in [('mesure','apres'),('trois','trois')]:
    b=read(base/(result+'.jsonl'))
    raw=subprocess.check_output([sys.executable,'-I','-B','-S',base/(prog+'.py'),base.parent])
    if list(map(json.loads,raw.decode().splitlines()))!=b:raise ValueError(result)
    if prog=='mesure':
        a=read(base/'avant.jsonl')
        if len(a)!=len(b) or any(x[:5]!=y[:5] for x,y in zip(a,b)):raise ValueError('inputs')
        print('paired',collections.Counter((x[5],y[5]) for x,y in zip(a,b)))
        print('reviews',collections.Counter((r[1],r[8]) for r in b if r[7]))
    else:
        print('three',collections.Counter((r[1],r[4],r[5],r[6]) for r in b))
        print('review and blocked',sum(r[6] and r[7] for r in b))
a,b=read(base.parent/'positions/t1.jsonl'),read(base/'t1.jsonl')
if len(a)!=len(b) or any(x[:4]!=y[:4] for x,y in zip(a,b)):raise ValueError('transfer')
print('prior',collections.Counter((x[4],y[4]) for x,y in zip(a,b)))
print('OK')
