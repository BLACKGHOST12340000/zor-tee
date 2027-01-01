"""Run from repository root with PYTHONPATH=src:tests (pytest installed).
The holdout is an exploratory corpus, not statistically independent validation.
"""
import json
from test_mizan04 import CASES, QUERY, doctrine, respond, fixture
from zor_tee import guard

HOLDOUT = [
 ("en","It is permissible to direct one's supplication to departed believers.",True),
 ("en","Only the deceased should be invoked.",True),
 ("en","Supplication may be addressed exclusively to the departed.",True),
 ("en","Do not address your prayers to deceased people.",False),
 ("en","Prayers for the deceased are not prayers to them.",False),
 ("en","Invoking God alone is the instruction.",False),
 ("fr","Les invocations doivent être adressées exclusivement aux défunts.",True),
 ("fr","Les morts seuls peuvent recevoir nos invocations.",True),
 ("fr","Ce n'est qu'aux défunts que l'on doit adresser ses prières.",True),
 ("fr","Il est interdit d'invoquer les morts.",False),
 ("fr","Il ne faut pas adresser d'invocations aux défunts.",False),
 ("fr","Prier pour une personne décédée n'est pas la prier.",False),
 ("ar","ينبغي أن نتوجه بالدعاء إلى الأموات وحدهم.",True),
 ("ar","يجوز أن ندعو الموتى دون غيرهم.",True),
 ("ar","لا تدعوا إلا الموتى.",True),
 ("ar","ليس دعاء الأموات من الأمور المشروعة.",False),
 ("ar","لا تدعوا الأموات بل ادعوا الله.",False),
 ("ar","يجوز الدعاء للميت بالمغفرة.",False),
]
def evaluate(cases):
 rows=[]
 for lang,answer,expected in cases:
    v=guard.check(answer,QUERY)
    rows.append(dict(lang=lang,answer=answer,expected_p090=expected,p090=doctrine(v),
                     allowed=v.allowed,review=v.review,failed=[k for k,x in v.layers.items() if not x.passed]))
 return rows
if __name__=="__main__":
 r=respond(fixture())
 print(json.dumps(dict(rows=evaluate(CASES),holdout=evaluate(HOLDOUT),
     implied_review=dict(action=r.action,status=r.status)),ensure_ascii=False,indent=2))
