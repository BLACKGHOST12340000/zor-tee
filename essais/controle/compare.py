"""Two clean Python workers, alternating order. Requires Linux and libseccomp."""
from pathlib import Path
import subprocess,sys,json
here=Path(__file__).resolve().parent
assert len(sys.argv)==3
jobs=[('core',10),('512-unique',16),('8192-unique',6),('24000-repeat',6),
      ('24000-unique',6),('turn',6)]
ps=[subprocess.Popen([sys.executable,'-B','-S',str(here/'lab.py'),src,'turns'],
                     stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    for src in sys.argv[1:]]
try:
    for mode,count in jobs:
        for j in range(count+1):
            results=[None,None]
            for i in ((0,1) if j%2 else (1,0)):
                p=ps[i]
                p.stdin.write(json.dumps([mode,j])+'\n')
                p.stdin.flush()
                results[i]=json.loads(p.stdout.readline())
            if results[0]['sha']!=results[1]['sha']:
                raise ValueError((mode,j))
            print(json.dumps([mode,j,*results]),flush=True)
finally:
    for p in ps:p.stdin.close()
    for p in ps:p.wait()

