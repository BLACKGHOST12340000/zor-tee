"""Run as python3 -B -S paired.py /path/to/original /path/to/candidate."""
from pathlib import Path
import json,sys,subprocess,time,statistics as st
k=Path(__file__).resolve().parent
out=k/'results'
out.mkdir(exist_ok=True)
def command(i,mode,*args):
    return [sys.executable,'-B','-S',str(k/'iso.py'),str(Path(sys.argv[i+1]).resolve()),mode,*args]
def send(p,mode,t):
    p.stdin.write(json.dumps([mode,t])+'\n')
    p.stdin.flush()
    return json.loads(p.stdout.readline())
def cold(i):
    start=time.perf_counter_ns()
    deliveries=[subprocess.check_output(command(i,'cold',arg)) for arg in (['all'] if i else list('0123'))]
    elapsed=(time.perf_counter_ns()-start)/1e6
    return elapsed,[v for data in deliveries for v in json.loads(data)]
def go():
    runs={}
    procs=[subprocess.Popen(command(i,'worker'),stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) for i in range(2)]
    try:
        for i,p in enumerate(procs):assert json.loads(p.stdout.readline())['candidate']==bool(i)
        for mode in ['m10','tanzil','documentation','payload','guard','bulk','hifz','session','cold']:
            runs[mode]=[]
            count=6 if mode in ('session','cold') else 30
            for t in range(count+1):
                r={}
                for i in ([0,1] if t%2 else [1,0]):
                    if mode=='cold':
                        elapsed,data=cold(i)
                        r[i]={'ms':elapsed,'content':data}
                    else:r[i]=send(procs[i],mode,t)
                if mode=='cold':
                    assert r[0].pop('content')==r[1].pop('content')
                else:assert r[0]['sha256']==r[1]['sha256'],(mode,t)
                if t:runs[mode].append([r[0],r[1]])
            a,b=([x[j]['ms'] for x in runs[mode]] for j in (0,1))
            print(mode,count,round(st.median(a),3),round(st.median(b),3),
                  round(100*(1-st.median(b)/st.median(a)),1),sum(x>y for x,y in zip(a,b)),flush=True)
            (out/'paired.json').write_text(json.dumps(runs,indent=1)+'\n')
    finally:
        for p in procs:p.stdin.close()
        for p in procs:p.wait()
go()
