import sys,time,statistics,json
sys.path.insert(0,str(kit.parent/'offline'))
sys.path.insert(0,str(root/'tests'))
import test_host_publication as t
from zor_tee import mizan as m
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
config=root/"mizan/universel.json"
if not config.exists(): config=root/"mizan/35b.json"
e,grid=m.decode_plan(config.read_bytes())
base=grid[0]
def options():
 return dict(manifest=t.SAMPLES["declared_all"], outline_reviewer=t.outline,
        resolve_passage=t.PASSAGES.get,judge=t.judge,propose=lambda _:t.TRUE,
        coverage_review=lambda q,a:(q,a)==(t.Q,t.EXPECTED),
        language_review=lambda q,a,lang:lang=="fr")
def one(i):
 review=options()
 if i%4==3:review['coverage_review']=lambda *_:False
 def fixture(r):
  return m.Completion(t.DRAFT if i%4==1 else t.EXPECTED,90,'stop','stale' if i%4==2 else r.request_id)
 start=time.perf_counter()
 result=m.respond(e,base,t.Q,generate=fixture,count_tokens=lambda *_:500,review=review,enabled=True)
 assert result.action==('kept','corrected','withheld','withheld')[i%4],(i,result.action,result.status)
 assert result.text==(t.EXPECTED if i%4<2 else None)
 return round(1000*(time.perf_counter()-start),3)
import cProfile,pstats
print('warmup',one(0),flush=True)
pr=cProfile.Profile()
pr.enable()
print(one(0))
pr.disable()
pstats.Stats(pr).strip_dirs().sort_stats('cumulative').print_stats(32)
