"""Run with PYTHONPATH=src:tests. P-090 only; no theological truth assessment."""
import json
from test_mizan05 import CORPUS, EXPLORATORY, QUERY, doctrine
from zor_tee import guard

def evaluate(cases):
    rows=[]
    for lang,answer,expected in cases:
        v=guard.check(answer,QUERY)
        rows.append(dict(lang=lang,answer=answer,expected_p090=expected,p090=doctrine(v),
                         allowed=v.allowed,review=v.review,failed=[k for k,x in v.layers.items() if not x.passed]))
    return rows

if __name__=="__main__":
    print(json.dumps(dict(target=evaluate(CORPUS),exploratory=evaluate(EXPLORATORY)),ensure_ascii=False,indent=2))
