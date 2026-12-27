import subprocess,sys,json
from pathlib import Path
p=Path(__file__).resolve().parent
procs=[subprocess.Popen([sys.executable,'-B','-S',str(p/'lab.py'),src,'repeat'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) for src in sys.argv[1:3]]
try:
    for j,mode in enumerate(['warmup']+['time']*6+['memory']*2):
        row=[None,None]
        for i in ([1,0] if j%2 else [0,1]):
            pr=procs[i]
            pr.stdin.write(mode+'\n')
            pr.stdin.flush()
            row[i]=json.loads(pr.stdout.readline())
        print(json.dumps([mode]+row),flush=True)
finally:
    for pr in procs:pr.stdin.close()
    for pr in procs:pr.wait()
