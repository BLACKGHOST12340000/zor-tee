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
from dataclasses import asdict
for j in range(4):
 for k in range(4):
    mode=(j+k)%4
    review=options()
    if mode==3:
        review['coverage_review']=lambda *_:False
    def generate(r):
        return m.Completion(t.DRAFT if mode==1 else t.EXPECTED,90,"stop",
                            "stale" if mode==2 else r.request_id)
    r,stats=m.measure_turn(e,base,t.Q,count_tokens=lambda *_:500,generate=generate,
                           review=review,enabled=True)
    assert r.action==("kept","corrected","withheld","withheld")[mode], (mode,r.action)
    assert r.text==(t.EXPECTED if mode<2 else None)
    assert abs(stats.total_ms-stats.before_ms-stats.callback_ms-stats.after_ms)<.001
    print(json.dumps(dict(mode=mode,cycle=j,**asdict(stats))),flush=True)
