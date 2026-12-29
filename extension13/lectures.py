"""Generate natural-language prompts and separate answer key. No model calls."""
import json,sys,runpy,random
from pathlib import Path
from collections import Counter
m=runpy.run_path(str(Path(__file__).resolve().parents[1]/'profondeur13/Mizan-13-Profondeur.py'))
phrases=[
('fr','Lina a appelé Inès après le dépôt de son dossier.','Lina','Inès'),
('en','When Nora spoke to Maya, her application had already been filed.','Nora','Maya'),
('ar','حين اتصلت سلمى بمريم كان طلبها قد سُجّل.','سلمى','مريم'),
('fr','Les deux équipes n’ont pas remis leur rapport.','aucune équipe ne l’a remis','au moins une équipe ne l’a pas remis'),
('en','Both teams didn’t submit their reports.','neither submitted','at least one did not submit'),
('ar','لم يسلّم الفريقان تقريريهما.','لم يسلّم أي منهما','واحد على الأقل لم يسلّم'),
('fr','Le comité a convoqué les traducteurs et les interprètes bénévoles.','seuls les interprètes sont soumis au critère de bénévolat','les deux professions sont soumises au critère'),
('en','The panel invited experienced editors and translators.','experience required for editors alone','experience required for both groups'),
('ar','دعت اللجنة المترجمين والمحررين المتطوعين.','التطوع شرط للمحررين وحدهم','التطوع شرط للفئتين')]
out=Path(sys.argv[1]);out.mkdir()
counts=Counter()
with (out/'questions.jsonl').open('x') as q,(out/'cle.jsonl').open('x') as k:
 for j,(lang,phrase,a,b) in enumerate(phrases):
  for n in (10,25,50,100,250,500,1000):
   for i in range(4):
    rng=random.Random(310*j+n+i)
    signs=rng.choices([1,-1],k=n)
    evidence=[('A','A',0,'2026-03-01',-1),('B','A',0,'2026-03-08',1),('C','B',0,'2026-03-10',-1),('D','B',0,'2026-03-12',0),('E','A',0,'2026-03-15',-1)]
    day=['2026-03-09','2026-03-11','2026-03-12','2026-03-16'][i]
    edges=[(h,h+1,w) for h,w in enumerate(signs)]
    if i==2:edges.pop(n//2)
    row=dict(records=evidence,depth=n,asof=day,edges=edges)
    value=m['indexed'](row)['verdict']
    expected=['Y','C','M','N'][i]
    if signs.count(-1)%2:expected={'Y':'N','N':'Y'}.get(expected,expected)
    if value!=expected:raise ValueError(row)
    other=rng.choice('YNCM') if j<3 else rng.choice('YN')
    # For scope cases the final node describes the first group's failure
    # to submit, or invitation of an inexperienced/non-volunteer worker.
    if j<3:va,vb=value,other
    elif j<6:va,vb=(value,'Y') if other=='Y' else ('N',value)
    else:va,vb=value,'N'
    key=f'{j}-{n}-{i}'
    print(json.dumps([key,lang,phrase,day,evidence,''.join('+' if s>0 else '-' for h,_,s in edges for _ in [0]) if i!=2 else ''.join('?' if h==n//2 else '+' if s>0 else '-' for h,s in enumerate(signs)),other if j<6 else None],ensure_ascii=False),file=q)
    verdict='I' if va!=vb else va
    counts[verdict]+=1
    print(json.dumps([key,a,b,va,vb,verdict],ensure_ascii=False),file=k)
print(counts)
