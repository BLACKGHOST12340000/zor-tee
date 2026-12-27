from zor_tee import mizan as m
import time,statistics,json,tracemalloc
config=root/"mizan/universel.json"
if not config.exists(): config=root/"mizan/35b.json"
e,grid=m.decode_plan(config.read_bytes())
a,b=grid[:2]
def rate(p,q,j):
 return m.Assessment(((95 if p==a and q.endswith("0") or p==b else 100),)+(98 if p==a else 100,)*6,False,10)
def rate2(p,q,j):
 return m.Assessment((100,)*7,False,100 if p==a else (1000 if q.endswith('1') and j==0 else 40))
train=tuple('t'+str(i) for i in range(100))
test=tuple('v'+str(i) for i in range(100))
for f in [rate,rate2]:
 t=m.calibrate(e,(a,b),train,test,f)
 print(f.__name__,t.proposed==b,[s.quality for s in t.training],flush=True)
def good(p,q,j):
 return m.Assessment((100,)*7,False,10 if p==a else 7)
x=tuple('T'+str(i) for i in range(2100))
y=tuple('V'+str(i) for i in range(900))
tracemalloc.start()
start=time.perf_counter()
t=m.calibrate(e,grid,x,y,good,repeats=3,budget=100000)
print('mass',t.evaluations,t.proposed==b,round(time.perf_counter()-start,3),tracemalloc.get_traced_memory()[1],flush=True)

