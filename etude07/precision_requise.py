"""One-sided, opt-in constraint on the host's supported inventory grammar."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'etude06'))
import ancrage as a

def enough(fact,intent,level=None):
    if not fact:return False
    if intent=='exact':return level is None and fact.lo==fact.hi
    if intent=='threshold' and type(level) is int and level>0:
        return fact.lo>=level or fact.hi<level
    return False

def satisfies(answer,lang,requirements):
    # Requirements supplied by the test host, never inferred from generated text.
    if not a.covered(answer,lang,tuple(requirements)):return False
    for _,_,text,_ in a.split(answer):
        f=a.parse(text,lang)
        if not enough(f,*requirements[f.key]):return False
    return True
