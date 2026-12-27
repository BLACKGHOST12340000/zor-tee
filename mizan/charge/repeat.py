from zor_tee import mizan as m
import time,sys,json,tracemalloc
config=root/"mizan/universel.json"
if not config.exists(): config=root/"mizan/35b.json"
e,grid=m.decode_plan(config.read_bytes())
a,b=grid[:2]
def good(p,q,j):
    return m.Assessment((100,)*7,False,10 if p==a else 7)
x=tuple('T'+str(i) for i in range(2100))
y=tuple('V'+str(i) for i in range(900))
for line in sys.stdin:
    trace = line.strip()=="memory"
    if trace: tracemalloc.start()
    start=time.perf_counter()
    t=m.calibrate(e,grid,x,y,good,repeats=3,budget=100000)
    elapsed=time.perf_counter()-start
    peak=tracemalloc.get_traced_memory()[1] if trace else None
    if trace: tracemalloc.stop()
    assert t.evaluations==99900 and t.proposed==b
    print(json.dumps(dict(seconds=round(elapsed,4),peak_bytes=peak)),flush=True)
