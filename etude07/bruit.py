"""One-sided exact sign component only. Each family has 3 perfectly correlated translations."""
import math,random,json
from functools import lru_cache

@lru_cache(None)
def cut(n):
    return min(w for w in range(n+1) if 200*sum(math.comb(n,k) for k in range(w,n+1))<=2**n)

def run(n=10000):
    rng=random.Random(384710)
    result=[]
    for p in (.5,.55,.65,.75):
        first=second=naive=0
        for _ in range(n):
            x=sum(rng.random()<p for _ in range(60))
            y=x+sum(rng.random()<p for _ in range(60))
            if x>=cut(60):first+=1
            elif y>=cut(120):second+=1
            naive+=int(3*x>=cut(180) or 3*y>=cut(360))
        result.append(dict(trials=n,win_probability=p,first=first,second_only=second,
                           paired=first+second,naive=naive))
    # Independent fair signs across families. Exact two-look rejection probability under H0.
    prob=sum(math.comb(60,x)*math.comb(60,y) for x in range(61) for y in range(61)
             if x>=cut(60) or x+y>=cut(120))/2**120
    return dict(observed=result,exact_null=prob,thresholds=[cut(60),cut(120)])
if __name__=='__main__':print(json.dumps(run(),indent=2,sort_keys=True))
