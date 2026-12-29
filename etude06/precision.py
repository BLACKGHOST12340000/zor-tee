"""Loss of information, measured separately from grounding. Never changes publication."""
from pathlib import Path
import sys,operator,itertools,json,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
import ancrage as a
def diagnose(source,answer,lang):
    if a.classify(source,answer,lang)!=a.YES:return 'unsupported'
    s,c=a.parse(source,lang),a.parse(answer,lang)
    if (s.lo,s.hi)==(c.lo,c.hi):return 'equivalent'
    if c.lo==0 and c.hi==float('inf'):return 'uninformative'
    return 'weaker'
def run():
    counts=collections.Counter()
    for lang in a.LEX:
        units,ops=a.LEX[lang]
        def fact(i,n):return f'Lyra | 2024-06-01 | {ops[i][0]} {n} {units[0]}'
        def values(i,n):
            pred=(operator.eq,operator.ge,operator.le,operator.gt,operator.lt)[i]
            return {k for k in range(18) if pred(k,n)}
        for i,j,n,m in itertools.product(range(5),range(5),range(1,13),range(13)):
            if j==4 and m==0:continue
            s,t=values(i,n),values(j,m)
            expected=('unsupported' if not s<=t else 'equivalent' if s==t else
                      'uninformative' if len(t)==18 else 'weaker')
            result=diagnose(fact(i,n),fact(j,m),lang)
            if result!=expected:raise AssertionError((i,j,n,m))
            counts[result]+=1
    return dict(counts)
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
