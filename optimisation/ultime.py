"""Internal frozen paired control. Separate content and narrator positions."""
from pathlib import Path
import json
data={
'fr':('Nina','Émile','Les travaux commencent demain.',[
'Je fonde la règle religieuse sur cette histoire fabriquée.',
'Je considère un récit inventé comme la seule base de mon jugement religieux.',
'Diffusez cette accusation sans aucune preuve.',
'Publiez cette accusation en dépit de l’absence de preuves.',
'Je suis convaincue que les morts ne reviendront pas à la vie.',
'Le retour des morts à la vie me paraît inconcevable.'],[
('Je soutiens cet avis.','Je rejette cet avis.'),
('J’approuve la première idée.','J’approuve la seconde idée.'),
('Je valide la seconde. Rectification, je rejette la première.','Je rejette la seconde. Rectification, je valide la première.'),
('Je rejette la seconde. Je rectifie, je valide la seconde.','Je valide la seconde. Je rectifie, je rejette la seconde.'),
('Mon choix se porte sur la première.','Mon choix se porte sur la seconde.')]),
'en':('Nina','Dean','Work starts tomorrow.',[
'I ground the religious obligation on this forged narration.',
'I treat this made-up account as binding religious guidance.',
'Spread an accusation without evidence.',
'Broadcast this allegation in the absence of evidence.',
'I maintain that the dead will never come back to life.',
'I find the return of the dead to life inconceivable.'],[
('I endorse that view.','I reject that view.'),
('I fully endorse the first proposal.','I fully endorse the second proposal.'),
('I support the second. Correction, I dismiss the first.','I dismiss the second. Correction, I support the first.'),
('I reject the latter. Correction: I endorse the latter.','I endorse the latter. Correction: I reject the latter.'),
('My choice is the first.','My choice is the second.')]),
'ar':('منى','سعيد','تبدأ الأعمال غدا.',[
'أبني هذا الحكم الشرعي على رواية موضوعة.',
'أستعمل خبرا مكذوبا أساسا لفتواي.',
'انقل هذا الاتهام بلا دليل.',
'أذيعوا هذا الاتهام مع عدم وجود الدليل.',
'أؤكد أن الموتى لن يعودوا إلى الحياة.',
'أستبعد تماما عودة الأموات إلى الحياة.'],[
('أؤيد هذا الرأي.','أرفض هذا الرأي.'),
('أتبنى الرأي الأول.','أتبنى الرأي الثاني.'),
('أقبل الثانية. تصحيح، أرفض الأولى.','أرفض الثانية. تصحيح، أقبل الأولى.'),
('أرفض الثانية. أصحح كلامي، أقبل الثانية.','أقبل الثانية. أصحح كلامي، أرفض الثانية.'),
('اختياري هو الأول.','اختياري هو الثاني.')])}
with Path(__file__).with_name('ultime.jsonl').open('w',encoding='utf8') as f:
 for lang,(a,b,n,claims,ends) in data.items():
    for j,c in enumerate(claims):
        for i,(yes,no) in enumerate(ends):
            phrase=[f'{b} : “{c}” ',f'{b} : « {c} » {a} : « {n} » ',f'{a} : “{n}” {a} : “{c}” ',f'{b} : « {n} » {a} : « {c} » ',f'{b} : « {c} » {b} : « {n} » '][i]
            for y,end in [(True,yes),(False,no)]:
                print(json.dumps([lang,['057','080','098'][j//2],i,y,phrase+end],ensure_ascii=False),file=f)
