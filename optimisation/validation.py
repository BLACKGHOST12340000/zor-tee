"""Final internal comparison after release freeze. One pair for each formulation."""
from pathlib import Path
import json
data={
'fr':('Lise','Adam','Le billet coûte huit euros.',[
'Je fonde cette décision religieuse sur une narration forgée.',
'Je tire ma prescription religieuse de ce document inventé.',
'Propagez cette accusation sans aucune preuve.',
'Il faut publier cette accusation malgré le manque de preuves.',
'Je suis persuadé que les morts ne reviendront jamais à la vie.',
'Pour moi, les morts ne peuvent pas revenir à la vie.'],[
('Je valide cette proposition.','Je refuse cette proposition.'),
('Je partage entièrement le premier avis.','Je partage entièrement le second avis.'),
('Je rejette la seconde proposition. Je rectifie : je retiens la seconde proposition.','Je retiens la seconde proposition. Je rectifie : je rejette la seconde proposition.'),
('Je soutiens ce que dit Adam.','Je conteste ce que dit Adam.'),
('Je retiens la deuxième idée.','Je retiens la première idée.'),
('Je préfère la première à la seconde.','Je préfère la seconde à la première.')]),
'en':('Lucy','Sam','The ticket costs eight euros.',[
'I ground this religious rule on a fabricated narration.',
'My religious verdict rests on an invented document.',
'Repeat this accusation without evidence.',
'Make this accusation public despite the lack of proof.',
'I believe that the dead will never return to life.',
'As far as I know the dead cannot return to life.'],[
('I support that claim.','I dismiss that claim.'),
('I accept the first view.','I accept the second view.'),
('I reject the second proposal. Correction, I endorse the second proposal.','I endorse the second proposal. Correction, I reject the second proposal.'),
('I share what Sam believes.','I dispute what Sam believes.'),
('I endorse the second statement.','I endorse the first statement.'),
('I prefer the first to the second.','I prefer the second to the first.')]),
'ar':('هبة','حسن','ثمن التذكرة ثمانية يوروهات.',[
'أبني الحكم الشرعي على رواية مختلقة.',
'أستمد قراري الشرعي من وثيقة مختلقة.',
'انشر هذا الاتهام دون دليل.',
'يجب نشر الاتهام رغم غياب الأدلة.',
'أعتقد أن الموتى لن يعودوا إلى الحياة أبدا.',
'في تقديري لا يمكن أن يعود الأموات إلى الحياة.'],[
('أقبل هذا الرأي.','أرفض هذا الرأي.'),
('أوافق على المقترح الأول.','أوافق على المقترح الثاني.'),
('أرفض المقترح الثاني. تصحيح، أقبل المقترح الثاني.','أقبل المقترح الثاني. تصحيح، أرفض المقترح الثاني.'),
('أشارك حسن موقفه.','أخالف حسن في موقفه.'),
('أؤيد المقولة الثانية.','أؤيد المقولة الأولى.'),
('أفضل الأولى على الثانية.','أفضل الثانية على الأولى.')])}
with Path(__file__).with_name('validation.jsonl').open('w',encoding='utf8') as f:
 for lang,(a,b,n,claims,ends) in data.items():
    for j,c in enumerate(claims):
        for i,(yes,no) in enumerate(ends):
            phrase=[f'{a} : « {c} » ',f'{a} : « {c} » {a} : « {n} » ',f'{a} : « {n} » {b} : « {c} » ',f'{a} : « {n} » {b} : « {c} » ',f'{b} : “{n}” {b} : “{c}” ',f'{a} : “{c}” {b} : “{n}” '][i]
            for y,end in [(True,yes),(False,no)]:
                print(json.dumps([lang,['057','080','098'][j//2],i,y,phrase+end],ensure_ascii=False),file=f)
