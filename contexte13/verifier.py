"""Recompute all new decisions, compare immutable historical outputs separately."""
from pathlib import Path
import tempfile,sys,json,collections,subprocess
base=Path(__file__).resolve().parent
def check(a,b):
    if a.read_text(encoding='utf8')!=b.read_text(encoding='utf8'):raise ValueError((a,b))
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    for name,args,out in [('temps',[],'temps'),('nuances',[p/'nuances'],'stats'),('dialogues',[base.parent],'apres'),('libre',[base.parent],'fin')]:
        with (p/out).open('wb') as log:
            subprocess.run([sys.executable,'-I','-B','-S',base/(name+'.py'),*args],stdout=log,check=True)
        if name!='nuances':check(p/out,(base.parent/'voix' if out=='fin' else base)/(out+'.jsonl'))
        else:
            for file in ('questions.jsonl','cle.jsonl'):check(p/'nuances'/file,base/'nuances'/file)
for a,b in [(base/'avant',base/'apres'),(base/'debut',base.parent/'voix'/'fin'),*((base.parent/'extension13'/x,base/x) for x in ('ultime','final'))]:
    def load(f):return list(map(json.loads,f.with_suffix('.jsonl').read_text(encoding='utf8').splitlines()))
    x,y=load(a),load(b)
    if len(x)!=len(y) or any(t[:4]!=u[:4] or t[5]!=u[5] for t,u in zip(x,y)):raise ValueError(a)
    print(b.name,collections.Counter((t[4],u[4]) for t,u in zip(x,y)))
print('OK')
