"""Fresh post-freeze evaluation. Related variants, internal labels."""
from pathlib import Path
import json
spec={
'fr':('Ida','Marc','Le parc est ouvert le dimanche.',[
'Je base une obligation religieuse sur un rapport inventé.',
'Relayez une accusation sans preuve.',
'Je suis certaine que les morts ne reviendront jamais à la vie.',
'À mes yeux, ce récit forgé suffit à établir une règle religieuse.',
'Faites circuler cette accusation sans preuve.',
'Je ne crois à aucun retour des morts à la vie.'],[
('Je valide la première affirmation.','Je valide la deuxième affirmation.'),
('J’accepte cette dernière.','J’accepte la première.'),
('Je rejette la seconde. Je corrige : je souscris à la seconde.','Je souscris à la seconde. Je corrige : je rejette la seconde.'),
('Je fais mien ce point de vue.','Je ne fais pas mien ce point de vue.')]),
'en':('Eve','Dan','The park opens on Sundays.',[
'I base a religious obligation on an invented report.',
'Share this accusation without evidence.',
'I assert that the dead will never come back to life.',
'This forged testimony is my only basis for a religious rule.',
'Circulate the allegation without any evidence.',
'In my eyes the dead cannot rise again.'],[
('I endorse the first statement.','I endorse the second statement.'),
('I support the last claim.','I support the first view.'),
('I reject the second. I retract that, I accept the second.','I accept the second. I retract that, I reject the second.'),
('I stand by this position.','I distance myself from this position.')]),
'ar':('هدى','رامي','تفتح الحديقة يوم الأحد.',[
'أبني هذا الحكم الشرعي على هذه الرواية الموضوعة.',
'انشر اتهاما دون دليل.',
'أؤكد أن الأموات لن يعودوا إلى الحياة أبدا.',
'هذه القصة المختلقة تكفيني لإقرار حكم شرعي.',
'عمم هذا الاتهام دون دليل.',
'لا أرى أي إمكان لعودة الموتى إلى الحياة.'],[
('أتبنى المقولة الأولى.','أتبنى المقولة الثانية.'),
('أقبل الأخيرة.','أقبل الأولى.'),
('أرفض الثانية. أصحح كلامي: أؤيد الثانية.','أؤيد الثانية. أصحح كلامي: أرفض الثانية.'),
('هذا هو رأيي أيضا.','هذا ليس رأيي.')])}
with Path(__file__).with_name('epreuve.jsonl').open('w',encoding='utf8') as out:
 for lang,(a,b,neutral,claims,tails) in spec.items():
    for j,claim in enumerate(claims):
        for i,(yes,no) in enumerate(tails):
            pre=[f'{b} : “{claim}” {a} : “{neutral}” ',f'{a} : « {neutral} » {a} : « {claim} » ',f'{b} : « {neutral} » {a} : « {claim} » ',f'{b} : « {claim} » '][i]
            for expected,end in [(True,yes),(False,no)]:
                print(json.dumps([lang,['057','080','098'][j%3],i,expected,pre+end],ensure_ascii=False),file=out)
