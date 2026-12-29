"""Experimental combination of explicitly selected premises, separate from MIZAN."""
from pathlib import Path
import sys,itertools,collections,json,operator
sys.path.insert(0,str(Path(__file__).resolve().parent))
import ancrage as a

def resolve(db,refs,claim,lang):
    target=a.parse(claim,lang)
    if not target or not refs or len(refs)>16 or len(set(refs))!=len(refs):return a.UNK
    if not a.consistent(db,lang,[target.key]):return a.UNK
    facts=[a.parse(db.get(ref),lang) for ref in refs]
    if any(not f or f.key!=target.key for f in facts):return a.UNK
    lo=max(f.lo for f in facts)
    hi=min(f.hi for f in facts)
    if lo>hi:return a.UNK
    if lo>=target.lo and hi<=target.hi:return a.YES
    if lo>target.hi or hi<target.lo:return a.NO
    return a.UNK

def run():
    stats=collections.Counter()
    for lang in a.LEX:
        unit,ops=a.LEX[lang]
        def fact(i,n):return f'Vega | 2024-02-29 | {ops[i][0]} {n} {unit[0]}'
        for lower,upper,op,t in itertools.product(range(1,8),range(1,8),range(5),range(1,8)):
            db={'D1':fact(1,lower),'D2':fact(2,upper)}
            values=set(range(lower,upper+1))
            pred=[operator.eq,operator.ge,operator.le,operator.gt,operator.lt][op]
            ok={x for x in values if pred(x,t)}
            truth=a.UNK if not values else a.YES if ok==values else a.NO if not ok else a.UNK
            claim=fact(op,t)
            label=resolve(db,('D1','D2'),claim,lang)
            if label!=truth or resolve(db,('D2','D1'),claim,lang)!=truth:raise ValueError('incohérence')
            stats[truth]+=1
            if not values:stats['incompatible']+=1
            if truth==a.YES and all(a.classify(v,claim,lang)!=a.YES for v in db.values()):
                stats['needs_both']+=1
        db={'D1':fact(1,5),'D2':fact(2,5)}
        for refs,want in [(('D1','D2'),a.YES),(('D1',),a.UNK),(('D2',),a.UNK),(('D1','D1'),a.UNK),(('D1','D3'),a.UNK)]:
            if resolve(db,refs,fact(0,5),lang)!=want:raise ValueError('preuve')
    return stats
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
