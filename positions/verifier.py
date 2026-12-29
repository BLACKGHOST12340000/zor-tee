"""Recompute current traces. Compare against archived inputs and original decisions."""
import json,sys,subprocess,collections
from pathlib import Path
root=Path(__file__).resolve().parent
for script,before,after in [('cas','avant','apres'),('transfert','t0','t1')]:
    def read(name):
        return list(map(json.loads,((root.parent/'references' if name=='t1' else root)/(name+'.jsonl')).read_text(encoding='utf8').splitlines()))
    x,y=read(before),read(after)
    output=subprocess.check_output([sys.executable,'-B','-S','-I',root/(script+'.py'),root.parent])
    if list(map(json.loads,output.decode('utf8').splitlines()))!=y:raise ValueError('replay')
    if len(x)!=len(y) or any(a[:4]!=b[:4] for a,b in zip(x,y)):raise ValueError('pairing')
    print(script,collections.Counter((a[4],b[4]) for a,b in zip(x,y)))
    print('Attribution',sum(a[5] for a in y),'/',len(y))
    print('Review',sum(a[-1].get('stance','unknown')=='unknown' for a in y))
    for a in y:
        if not a[5]:continue
        info=a[6]
        if 'propositions' in info:
            if [e['id'] for e in info['events']]!=[1,2] or any(e['evidence'] not in a[3] for e in info['events']):
                raise ValueError('ordinal')
        elif info['holder']!='narrator' or any(n not in info['evidence'][n] for n in info['positions']):
            raise ValueError('justification')
prev,cur=[list(map(json.loads,p.read_text(encoding='utf8').splitlines())) for p in (root.parent/'recit/reserve-apres.jsonl',root/'reserve-apres.jsonl')]
if len(prev)!=len(cur) or any(a[:4]!=b[:4] for a,b in zip(prev,cur)):raise ValueError('reserve')
print('Réserve',collections.Counter((a[4],b[4]) for a,b in zip(prev,cur)))
print('OK')
