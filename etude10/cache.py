"""Sensitivity to repeated copies within each version."""
import sys,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from derive import compare,guarded
def trial(seed,block):
    rng=random.Random(seed)
    def draw():
        return [r for i in range(16//block) for r in [[int(rng.random()<.3) for _ in range(72)]]*block]
    a,b=draw(),draw()
    return compare(a,b)['alert'],guarded(a,b)['alert']
for k in (1,2,4,8,16):
    z=[trial(i,k) for i in range(1000)]
    print(k,sum(x for x,y in z),sum(y for x,y in z))
