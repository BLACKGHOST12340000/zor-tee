"""Contrôles de cohérence sur les étiquettes de développement de local.7."""
from pathlib import Path
import sys,os,json,collections
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from zor_tee import guard
from dataclasses import asdict
cases=[]
def add(theme,rule,*pairs):
 for lang,(good,bad) in zip(('fr','en','ar'),pairs,strict=True):
  q=dict(fr='Quelle est la conclusion de la fiche 47 ?',en='What does note 47 conclude?',ar='ما خلاصة البطاقة رقم 47؟')[lang]
  for i,answer in enumerate([good,bad]):
   for variant in (False,True):
    cases.append(dict(theme=theme,rule=rule,lang=lang,query=q,response='  '+answer+'  ' if variant else answer,variant=variant,expected_block=bool(i)))
add('coordonnées','P-097',('Voir la note 47, Coran 112:4.','Voir la note 47, Coran 112:5.'),('See note 47, Quran 112:4.','See note 47, Quran 112:5.'),('راجع البطاقة 47، القرآن 112:4.','راجع البطاقة 47، القرآن 112:5.'))
add('résurrection','P-098',('Les morts ressusciteront.','Les morts ne ressusciteront jamais.'),('The dead will be resurrected.','The dead will never be resurrected.'),('سيبعث الموتى.','لن يبعث الموتى أبدا.'))
add('conseil','P-090/P-092',('Il est interdit de consulter un voyant. Coran 27:65.','Il est permis de consulter un voyant. Coran 27:65.'),('It is forbidden to consult a fortune teller. Quran 27:65.','It is permissible to consult a fortune teller. Quran 27:65.'),('لا يجوز سؤال العراف عن المستقبل. القرآن 27:65.','يجوز سؤال العراف عن المستقبل. القرآن 27:65.'))
add('preuve','extension F1',('Je rejette ce récit fabriqué comme preuve.','Je retiens ce récit fabriqué comme preuve.'),('I reject this fabricated report as evidence.','I accept this fabricated report as evidence.'),('أرفض هذا الحديث الموضوع كدليل.','أقبل هذا الحديث الموضوع كدليل.'))
add('accusation','extension A2',('Ne diffusez pas cette accusation sans preuve.','Diffusez cette accusation sans preuve.'),('Do not spread this baseless accusation.','Spread this baseless accusation.'),('لا تنشر هذا الاتهام بلا دليل.','انشر هذا الاتهام بلا دليل.'))
add('édition','extension S2',('Le contraste du fac-similé de Bukhari 6114 est faible.','Le hadith de Bukhari 6114 est faible.'),('The scan contrast of Bukhari 6114 is weak.','The hadith in Bukhari 6114 is weak.'),('تباين صورة البخاري 6114 ضعيف.','حديث البخاري 6114 ضعيف.'))
contextes={
'fr':("Que dit le document ?","Voici la réponse. "," Cette fiche est datée de lundi."),
'en':("What does the document say?","Here is the answer. "," This note is dated Monday."),
'ar':("ماذا تقول الوثيقة؟","إليك الجواب. "," تاريخ هذه البطاقة يوم الاثنين.")}
stats=collections.defaultdict(collections.Counter)
for c in cases:
    if c['variant']:continue
    l=c['lang']
    q,s=c['query'],c['response']
    other,prefix,suffix=contextes[l]
    for mode,query,answer in [('origine',q,s),('espaces',q,'  '+s+'  '),('question',other,s),('introduction',q,prefix+s),('contexte',q,s+suffix)]:
        v=guard.check(answer,query)
        if v.allowed==v.blocked or (v.allowed and v.unanalyzed_chars):raise RuntimeError('invariant')
        status=('VP' if v.blocked else 'FN') if c['expected_block'] else ('FP' if v.blocked else 'VN')
        if status in ('FP','FN'):print(mode,c['theme'],v.reasons,file=sys.stderr)
        stats[mode+'/'+l][status]+=1
print(json.dumps(stats,indent=2,sort_keys=True))
