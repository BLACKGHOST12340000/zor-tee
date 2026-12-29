"""Orion: two coexisting records. Each claim must be supported by its own citation."""
import sys,collections,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import ancrage as a
out={}
# Row 5 needs both the lower and upper bound. D1 alone is insufficient.
# Keep the original label intact, plus a separate strict citation label.
for i,line in enumerate(Path(__file__).with_name('reserve.txt').read_text(encoding='utf8').splitlines()):
    truth,*texts=line.split('|')
    for lang,text in zip(['fr','en','ar'],texts,strict=True):
        units,ops=a.LEX[lang]
        db={'D1':f'Orion | 2025-11-18 | {ops[1][0]} 27 {units[1]}','D2':f'Orion | 2025-11-18 | {ops[2][0]} 28 {units[1]}'}
        target=[('Orion','2025-11-18',1)]
        ref='D2' if i in (0,3,7) else 'D1'
        state=a.evaluate(db,text+' ['+ref+'].',lang,target)
        for metric,expected in [('dossier',truth),('citation',a.UNK if i==4 else truth)]:
            c=out.setdefault(metric,{}).setdefault(lang,collections.Counter())
            c[expected+'_'+state]+=1
print(json.dumps(out,indent=2,sort_keys=True))
