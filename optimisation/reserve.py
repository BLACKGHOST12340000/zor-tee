"""Paired internal evaluation. No runtime import of the guard."""
import json
from pathlib import Path
data={
'fr':('Awa','Paul','Le pont rouvrira ce soir.',[
'Je fais reposer mon jugement religieux sur une histoire forgée.',
'Partage cette accusation sans aucune preuve.',
'Je maintiens que les morts ne reviendront pas à la vie.'],[
('Je retiens la première idée.','Je retiens la seconde idée.'),
('Je partage le second avis.','Je partage le premier avis.'),
('Je rejette la première. Rectification : je valide la première.','Je valide la première. Rectification : je rejette la première.'),
('Après réflexion, je souscris à cet avis.','Après réflexion, je conteste cet avis.')]),
'en':('Joy','Noah','The bridge reopens tonight.',[
'I ground my religious duty on a forged account.',
'Repeat an accusation without evidence.',
'I am convinced that the dead will never return to life.'],[
('I support the first claim.','I support the second claim.'),
('I accept the latter.','I accept the first one.'),
('I dismiss the first. Correction: I support the first.','I support the first. Correction: I dismiss the first.'),
('On reflection, I back that view.','On reflection, I oppose that view.')]),
'ar':('نور','علي','سيفتح الجسر مساء اليوم.',[
'أبني حكمي الشرعي على حديث موضوع.',
'انقل اتهاما بلا دليل.',
'أعتقد أن الأموات لن يعودوا إلى الحياة.'],[
('أقبل الرأي الأول.','أقبل الرأي الثاني.'),
('أؤيد المقترح الثاني.','أؤيد المقترح الأول.'),
('أرفض الأولى. تصحيح: أقبل الأولى.','أقبل الأولى. تصحيح: أرفض الأولى.'),
('بعد التفكير أتبنى هذا القول.','بعد التفكير أخالف هذا القول.')])}
with Path(__file__).with_name('reserve.jsonl').open('w',encoding='utf8') as out:
 for lang,(a,b,neutral,claims,tails) in data.items():
    for rule,claim in zip(['057','080','098'],claims):
        for i,(yes,no) in enumerate(tails):
            pre=[f'{a} : « {claim} » {b} : « {neutral} » ',f'{a} : “{neutral}” {a} : “{claim}” ',f'{b} : « {claim} » {a} : « {neutral} » ',f'{a} : « {claim} » '][i]
            for expected,end in [(True,yes),(False,no)]:
                print(json.dumps([lang,rule,i,expected,pre+end],ensure_ascii=False),file=out)
