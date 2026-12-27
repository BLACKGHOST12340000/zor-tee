"""Equivalent workload, opposing trends. Same score and P95, changed medians."""
from zor_tee import mizan as m
import json
e, profiles = m.decode_plan((root/'mizan/universel.json').read_bytes())
a,b = profiles[:2]
def f(s, question, rep):
    ms=(150,100,100)[rep] if s==a else (60,60,150)[rep]
    return m.Assessment((100,)*7,False,ms)
r=m.calibrate(e,(a,b),("un","deux"),("trois","quatre"),f)
print(json.dumps({"medians":[s.median_ms for s in r.training],"p95":[s.p95_ms for s in r.training],
                  "selected":r.proposed==b}))

