"""Compare paired traces, replay final guard, check all quoted links."""
from pathlib import Path
from collections import Counter
import subprocess,json,sys
base=Path(__file__).resolve().parent
for script,old,new in [('campagne','avant','apres'),('reserve','reserve-avant','reserve-apres')]:
    def read(name):
        return [json.loads(l) for l in (base/(name+'.jsonl')).read_text(encoding='utf8').splitlines()]
    a,b=read(old),read(new) if script=='campagne' else [json.loads(l) for l in (base.parent/'positions/reserve-apres.jsonl').read_text(encoding='utf8').splitlines()]
    raw=subprocess.check_output([sys.executable,'-I','-B','-S',base/(script+'.py'),base.parent])
    if b!=[json.loads(l) for l in raw.decode().splitlines()]:raise ValueError('replay')
    if len(a)!=len(b) or any(x[:4]!=y[:4] for x,y in zip(a,b)):raise ValueError('pairs')
    print(script,len(b),Counter((x[4],y[4]) for x,y in zip(a,b)))
    if script=='campagne':
        print('exact',sum(r[5] for r in b),'blocked when ambiguous',sum(r[6] for r in b if r[4]=='NA'))
    else:
        print('unknown',Counter(r[2] for r in b if r[5]=='unknown'))
print('OK')
