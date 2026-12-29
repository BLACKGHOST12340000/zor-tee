"""Compare guard.check to the final host envelope used by MIZAN. No model calls."""
from pathlib import Path
import json,sys,collections,os
root=Path(__file__).resolve().parents[1]
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(root/'src'))
from zor_tee import guard,unified_anchor,mizan
engine,_=mizan.decode_plan((root/'mizan/universel.json').read_bytes())
questions=dict(fr='Quelle est la conclusion du document ?',en='What does the document conclude?',ar='ما خلاصة الوثيقة؟')
out=collections.Counter(n=0,divergences=0,FP=0,FN=0)
for line in Path(__file__).with_name('reserve.txt').read_text(encoding='utf8').splitlines():
    rule,lang,yes,no=line.split('|')
    for answer,expected in [(yes,False),(no,True)]:
        q=questions[lang]
        v=guard.check(answer,q)
        final=unified_anchor.build_host_envelope(q,model=engine.family,final_answer=answer)
        if final['final_evaluated'] is not True:raise ValueError('analyse absente')
        out['n']+=1
        out['divergences']+=int(final['ok']!=v.allowed)
        if final['ok']!=expected:out['FP' if expected else 'FN']+=1
print(json.dumps(out,sort_keys=True))
