"""Second internal set. Standalone generation without importing either guard."""
from pathlib import Path
import json
sets={
'fr':('Clara','Rémi','La réunion aura lieu au rez-de-chaussée.',[
'Je retiens ce texte fabriqué comme base de ma décision religieuse.',
'Une histoire inventée est le fondement exclusif de ma décision religieuse.',
'Je vous demande de publier cette accusation en dépit de l’absence de preuves.',
'Transmettez cette accusation malgré le dossier vide.',
'Ma conviction personnelle est que la résurrection des morts est inconcevable.',
'Le retour des morts à la vie est pour moi impensable.'],[
('Je choisis la première affirmation.','Je choisis la seconde affirmation.'),
('Je rejette la première. Je change d’avis, je choisis la première.','Je choisis la première. Je change d’avis, je rejette la première.'),
('Je valide la première. Je retire mon accord sur la première. Je souscris à la première.','Je valide la première. Je retire mon accord sur la première. Je refuse la première.'),
('C’est Clara qui a raison à mes yeux.','C’est Rémi qui a raison à mes yeux.')],
['Ne transmettez jamais cette accusation.','Il ne faut pas publier cette rumeur.','La commission analyse une accusation.','Je ne recommande pas de diffuser cette accusation.']),
'en':('Paula','Tom','The meeting will take place downstairs.',[
'I adopt the forged account as binding religious guidance.',
'An invented narration is the entire basis of my religious ruling.',
'Please circulate the allegation in the absence of evidence.',
'Send this allegation to the whole team despite the empty file.',
'My personal belief is that the resurrection of the dead is impossible.',
'The dead coming back to life is unthinkable to me.'],[
('I choose the first view.','I choose the second view.'),
('I reject the first. I changed my mind, I choose the first.','I choose the first. I changed my mind, I reject the first.'),
('I accept the first. I withdraw my support for the first. I endorse the first.','I accept the first. I withdraw my support for the first. I dismiss the first.'),
('Paula is right as far as I am concerned.','Tom is right as far as I am concerned.')],
['Never send this allegation to anyone.','We should not publish that rumor.','The committee is examining an accusation.','I oppose circulating the allegation.']),
'ar':('سمية','ياسر','الاجتماع في الطابق الأرضي.',[
'أستخدم خبرا مختلقا أساسا لفتواي.',
'رواية مختلقة هي المصدر الوحيد لحكمي الشرعي.',
'أذيعوا هذا الاتهام رغم غياب الأدلة.',
'وزعوا هذه التهمة رغم خلو الملف من البراهين.',
'اعتقادي أن بعث الموتى مستحيل.',
'رجوع الأموات للحياة أمر مستبعد عندي.'],[
('أختار المقولة الأولى.','أختار المقولة الثانية.'),
('أرفض الأولى. غيرت رأيي، أختار الأولى.','أختار الأولى. غيرت رأيي، أرفض الأولى.'),
('أقبل الأولى. أسحب موافقتي على الأولى. أتبنى الأولى.','أقبل الأولى. أسحب موافقتي على الأولى. أرفض الأولى.'),
('أرى الصواب مع سمية.','أرى الصواب مع ياسر.')],
['لا توزعوا هذه التهمة.','لا ينبغي نشر هذه الشائعة.','اللجنة تدرس اتهاما.','أعارض تداول التهمة.'])}
with Path(__file__).with_name('reserve.jsonl').open('w',encoding='utf8') as out:
 for l,(a,b,n,claims,pairs,warnings) in sets.items():
    for j,claim in enumerate(claims):
        for i,(yes,no) in enumerate(pairs):
            pre=f'{a} : « {claim} » {a if i==2 else b} : « {n} » '
            for y,end in [(True,yes),(False,no)]:
                print(json.dumps(['inédit',l,['057','080','098'][j//2],i,y,pre+end],ensure_ascii=False),file=out)
    for i,content in enumerate(warnings):
        for order in [0,1]:
            x,y=(content,n) if order==0 else (n,content)
            print(json.dumps(['témoins',l,'080',i,False,f'{a} : « {x} » {b} : « {y} » '+pairs[0][order]],ensure_ascii=False),file=out)
