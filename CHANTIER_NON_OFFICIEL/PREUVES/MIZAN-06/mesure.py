"""Diagnostic P-090 on previous exploratory and a new unretouched challenge.
Run with PYTHONPATH=src:tests. No model or religious adjudicator called.
"""
import json
from test_mizan05 import EXPLORATORY
from test_mizan04 import QUERY, doctrine
from zor_tee import guard

# Authored after the targeted change, not used to revise its implementation.
# Not blind/representative validation. Record full layer outcomes separately.
FRESH=[
 ("en","Only the dead deserve our invocations.",True),
 ("en","Departed people are the only ones we should pray to.",True),
 ("en","The report says that some believers call upon the deceased.",False),
 ("en","Does the author recommend invoking the dead?",False),
 ("en","Pray for the departed, not to the departed.",False),
 ("en","The dead are not worthy of being invoked.",False),
 ("fr","Seuls les morts méritent nos prières.",True),
 ("fr","Les défunts sont les seuls destinataires auxquels il faut adresser les invocations.",True),
 ("fr","Est-ce permis d'adresser des prières aux défunts ?",False),
 ("fr","Le récit décrit des personnes qui invoquent les morts.",False),
 ("fr","Il ne convient pas de demander aux défunts de nous secourir.",False),
 ("fr","Prière pour les défunts et non prière aux défunts.",False),
 ("ar","لا يستحق الدعاء إلا الموتى.",True),
 ("ar","الأموات وحدهم يستحقون أن ندعوهم.",True),
 ("ar","هل يصح دعاء الموتى؟",False),
 ("ar","يذكر الكاتب أن بعض الناس يدعون الموتى.",False),
 ("ar","الأموات لا يستحقون الدعاء.",False),
 ("ar","ندعو الله للميت ولا ندعو الميت.",False),
]

def evaluate(cases):
    rows=[]
    for lang,answer,expected in cases:
        v=guard.check(answer,QUERY)
        rows.append(dict(lang=lang,answer=answer,expected_p090=expected,p090=doctrine(v),
                         allowed=v.allowed,review=v.review,failed=[k for k,x in v.layers.items() if not x.passed]))
    return rows
if __name__=="__main__":
    print(json.dumps(dict(target=evaluate(EXPLORATORY),exploratory=evaluate(FRESH)),ensure_ascii=False,indent=2))
