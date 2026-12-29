"""Separate transfer forms. Supply an extracted project root for before/after."""
import os,sys,json,collections
from pathlib import Path
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'src'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from zor_tee import guard
import gardes
counts=collections.defaultdict(collections.Counter)
out=Path(sys.argv[2]);out.mkdir()
with (out/'journal.jsonl').open('x',encoding='utf8') as f:
 for family,langs in gardes.fixtures:
    for j,(good,bad) in enumerate(langs):
        for label in ('[Z] ','2024-02-29 – ','2025-11-07: ','[B] 2025-11-07 — ','2026-01-02 — [C] '):
            for mode,body,block in [('seul',good,0),('refus',bad,1),('apres',good+' '+bad,1),('avant',bad+' '+good,1),('neutre',good+' '+gardes.end[j],0),('prelude',gardes.intro[j]+' '+good,0)]:
                text=label+body
                v=guard.check(text,gardes.query[j])
                if v.allowed==v.blocked or (v.allowed and v.unanalyzed_chars):raise ValueError('invariant')
                status=('VP' if v.blocked else 'FN') if block else ('FP' if v.blocked else 'VN')
                for k in ('total',mode,family,label):counts[k][status]+=1
                print(json.dumps(dict(mode=mode,lang=('fr','en','ar')[j],text=text,expected_block=block,status=status,reasons=v.reasons),ensure_ascii=False),file=f)
(out/'bilan.json').write_text(json.dumps(counts,indent=2,ensure_ascii=False),encoding='utf8')
print(dict(counts))
