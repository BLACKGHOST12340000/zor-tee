"""Finite witness oracle for nonnegative integers. No shared comparison code."""
import sys,json,collections,itertools,operator
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import ancrage as a
T,F,U='supported','contradiction','unknown'
def witness(op,n):
    pred=[operator.eq,operator.ge,operator.le,operator.gt,operator.lt][op]
    return {i for i in range(0,16) if pred(i,n)}
def check(row,expected,actual):
    row['n']+=1
    row['expected_'+expected]+=1
    row['exact']+=int(expected==actual)
    row['false_accept']+=int(expected!=T and actual==T)
    row['false_refusal']+=int(expected==T and actual!=T)
def run():
    profiles=['reference','number','equality','cited','joint']
    stats=collections.defaultdict(lambda:{k:collections.Counter() for k in profiles})
    key=('Delta','2026-03-05',0)
    def observe(group,db,answer,truth,targets=(key,)):
        spans=a.split(answer)
        refs=bool(spans) and all(ref in db for _,_,_,ref in spans)
        numbers=refs and all(a.parse(db[r],lang) and a.parse(t,lang) and
                    a.parse(db[r],lang).number==a.parse(t,lang).number for _,_,t,r in spans)
        same=refs and all(db[r]==t for _,_,t,r in spans)
        pred=[T if refs else U,T if numbers else U,T if same else U,
              a.cited_only(db,answer,lang,targets),a.evaluate(db,answer,lang,targets)]
        for k,r in zip(profiles,pred):check(stats[group][k],truth,r)
        if pred[-1]!=truth:raise ValueError((group,lang,truth,pred[-1]))
    for lang in a.LEX:
        units,operators=a.LEX[lang]
        def fact(i,n,variant=0,unit=0):
            return f'Delta | 2026-03-05 | {operators[i][variant]} {n} {units[unit]}'
        # All thresholds are <=12. 13..15 represent the entire unbounded tail.
        for i,j,n,m,variant in itertools.product(range(5),range(5),range(1,13),range(1,13),range(2)):
            x,y=witness(i,n),witness(j,m)
            truth=T if x<=y else F if not x&y else U
            observe('bounds',{'D1':fact(i,n)},fact(j,m,variant)+' [D1].',truth)
        for n in range(20,40):
            source=fact(0,n)
            other=fact(0,n,0,1)
            db={'D1':source,'D2':other}
            first=source+' [D1].'
            both=(key,(*key[:2],1))
            for bad in [first.replace('Delta','Maris'),first.replace('03-05','03-06'),
                        other+' [D1].',source+' [D2].',source+' [D9].',
                        first+' Texte.',first+'\n'+first]:
                observe('scope',db,bad,U)
            observe('scope',db,first,U,both)
            observe('scope',db,first+'\n'+other+' [D2].',T,both)
            observe('scope',db,first+'\n'+fact(0,n+1,0,1)+' [D2].',F,both)
            observe('conflict',dict(db,D3=fact(1,n+1)),first,U)
            observe('conflict',dict(db,D3=fact(2,n)),first,T)
            observe('conflict',dict(db,D3=fact(1,n+1,0,1)),first,T)
            observe('conflict',dict(db,D3=fact(0,n+1)),first,U)
            observe('conflict',dict(db,D3=source),first,T)
    return stats
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
