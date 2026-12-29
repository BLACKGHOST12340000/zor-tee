"""Recompute all final journals into an isolated folder and compare exact outputs."""
import subprocess,sys,tempfile,json,collections
from pathlib import Path
base=Path(__file__).resolve().parent
def run(script,*args):
    subprocess.run([sys.executable,'-I','-B','-S',str(base/script),*args],check=True)
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    run('chaines.py',p/'graphes.jsonl')
    run('lectures.py',p/'langues')
    run('sonde.py',base.parent/'etude05/reserve.txt',p/'controle-final.jsonl')
    run('sonde.py',base/'reserve.txt',p/'transfert-final.jsonl')
    run('discours.py',p/'final.jsonl')
    run('ultime.py',p/'ultime.jsonl')
    for f in p.rglob('*.jsonl'):
        folder=base.parent/'contexte13' if f.name in ('final.jsonl','ultime.jsonl') else base
        if f.read_text(encoding='utf8')!=(folder/f.relative_to(p)).read_text(encoding='utf8'):
            raise ValueError(f.name)
    for old,new in [('discours-avant','final'),('ultime-avant','ultime')]:
        def rows(s):
            folder=base if s==old else base.parent/'contexte13'
            return list(map(json.loads,(folder/(s+'.jsonl')).read_text(encoding='utf8').splitlines()))
        a,b=rows(old),rows(new)
        if len(a)!=len(b) or any(x[:4]!=y[:4] or x[5]!=y[5] for x,y in zip(a,b)):raise ValueError(old)
        print(new,collections.Counter((x[4],y[4]) for x,y in zip(a,b)))
print('OK')
