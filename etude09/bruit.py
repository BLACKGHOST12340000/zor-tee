"""Simulations, not engine calls. Output stability with unchanged accuracy."""
import sys,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contraste import contrast
def panel(rng,rate,switch):
    return [dict(task=i,lang=i%3,hash=int(rng.random()<rate) ^ (i//3<switch)) for i in range(72)]
def test(rate,switch):
    alarms=0
    for seed in range(1000):
        rng=random.Random(seed)
        a,b,c,d=[panel(rng,rate,k) for k in (0,0,switch,switch)]
        alarms+=contrast(dict(anchor=a,repeat=b),dict(anchor=c,repeat=d))['alert']
    print(rate,switch,alarms,1000,flush=True)
for rate,switch in [(0,0),(.1,0),(.3,0),(.5,0),(0,4),(0,5),(.1,5),(.1,12),(.3,12),(.3,24)]:test(rate,switch)
