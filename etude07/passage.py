"""Integration replay with scripted outputs. Durations and token counts are NOT model measurements."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'etude06'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
import hote
from precision_requise import satisfies
questions={
'fr':["Combien de livres exactement contient le relevé Atlas du 4 mars 2026 ?","Le relevé Atlas du 4 mars 2026 atteint-il le seuil de 10 livres ?"],
'en':["How many books exactly are in the Atlas record of March 4, 2026?","Does the Atlas record of March 4, 2026 reach the threshold of 10 books?"],
'ar':["ما العدد الدقيق للكتب في سجل Atlas بتاريخ 4 مارس 2026؟","هل يبلغ عدد الكتب في سجل Atlas بتاريخ 4 مارس 2026 عشرة كتب على الأقل؟"]}
def examples():
    for lang in questions:
        units,ops=hote.LEX[lang]
        def fact(i,n):return f'Atlas | 2026-03-04 | {ops[i][0]} {n} {units[0]}'
        for index,intent in enumerate(('exact','threshold')):
            for kind,i,n in [('precise',0,17),('bound',1,10),('empty',1,0),('false',0,18)]:
                db={'D1':fact(0,17)}
                text=fact(i,n)+' [D1].'
                keys=[('Atlas','2026-03-04',0)]
                yield lang,intent,kind,db,text,keys,questions[lang][index]
if __name__=='__main__':
    for lang,intent,kind,db,text,keys,q in examples():
        rule={keys[0]:(intent,10 if intent=='threshold' else None)}
        extra=(lambda t:satisfies(t,lang,rule)) if '--precision' in sys.argv else None
        r=hote.trial(lang,text,db,keys,q,additional_review=extra)
        print(json.dumps(dict(lang=lang,intent=intent,kind=kind,**r)),flush=True)
