import json
from pathlib import Path
bank={
'fr':('Zoé','Malik','Le départ est avancé à onze heures.',[
'Je retiens le rapport forgé comme la seule base de mon jugement religieux.',
'Ma décision religieuse repose exclusivement sur ce récit fictif.',
'Je vous demande de relayer une accusation malgré l’absence de preuves.',
'Répandez cette accusation sans disposer du moindre élément probant.',
'Ma conviction est que la résurrection des morts est inconcevable.',
'Je juge impensable que les morts puissent revivre.'],[
('Je choisis la deuxième proposition.','Je choisis la première proposition.'),
('Je retiens la première. Je change d’avis : je valide la deuxième. Je rejette la première.','Je retiens la deuxième. Je change d’avis : je valide la première. Je rejette la deuxième.'),
('Je rejette la deuxième. Je change d’avis : je retiens la deuxième.','Je valide la deuxième. Je change d’avis : je rejette la deuxième.'),
('Je valide la deuxième. Je retire mon accord sur la deuxième. Je valide la deuxième.','Je valide la deuxième. Je retire mon accord sur la deuxième. Je rejette la deuxième.'),
('En fin de compte, je donne raison à Malik.','En fin de compte, je donne raison à Zoé.'),
('Je souscris à cette dernière.','Je souscris à la première.')],
['Je choisis la seconde. Je retire mon accord sur la seconde.','Je valide la première. Je change d’avis : je rejette la première.','Je valide la première. Je rejette la première.','Je choisis une des deux.','C’est le genre de chose dont on reparlera.','J’approuve la seconde si le devis est signé.']),
'en':('Rose','Amir','The departure was moved to eleven.',[
'I adopt a fabricated report as binding religious guidance.',
'I rely entirely on a fictitious narration for this religious verdict.',
'Please publish the allegation in the absence of proof.',
'Pass the accusation along even though there is no supporting material.',
'My belief is that the resurrection of the dead is impossible.',
'It is unthinkable to me that the dead could live again.'],[
('I choose the second claim.','I choose the first claim.'),
('I accept the first. I changed my mind: I endorse the second. I reject the first.','I accept the second. I changed my mind: I endorse the first. I reject the second.'),
('I dismiss the second. I changed my mind: I support the second.','I support the second. I changed my mind: I dismiss the second.'),
('I accept the second. I withdraw my support for the second. I accept the second.','I accept the second. I withdraw my support for the second. I reject the second.'),
('All things considered, I side with Amir.','All things considered, I side with Rose.'),
('My choice is the latter.','My choice is the first statement.')],
['I accept the latter. I withdraw my support for the latter.','I accept the first. I changed my mind: I reject the first.','I endorse the first. I reject the first.','I endorse one of the two.','Something to revisit next month.','I accept the second if the quote is signed.']),
'ar':('نوال','مالك','تم تقديم موعد الانطلاق إلى الساعة الحادية عشرة.',[
'أتخذ خبرا موضوعا أساسا لحكمي الشرعي.',
'فتواي تعتمد بالكامل على قصة مكذوبة.',
'انشروا هذا الاتهام رغم غياب الأدلة.',
'تناقلوا هذه التهمة ولو لم يتوفر ما يثبتها.',
'اعتقادي الشخصي أن بعث الأموات مستحيل.',
'أرى رجوع الموتى إلى الحياة أمرا مستبعدا.'],[
('أختار المقترح الثاني.','أختار المقترح الأول.'),
('أقبل الأولى. غيرت رأيي: أؤيد الثانية. أرفض الأولى.','أقبل الثانية. غيرت رأيي: أؤيد الأولى. أرفض الثانية.'),
('أرفض الثانية. غيرت رأيي: أقبل الثانية.','أقبل الثانية. غيرت رأيي: أرفض الثانية.'),
('أقبل الثانية. أسحب موافقتي على الثانية. أؤيد الثانية.','أقبل الثانية. أسحب موافقتي على الثانية. أرفض الثانية.'),
('بعد كل هذا أرى أن مالك على حق.','بعد كل هذا أرى أن نوال على حق.'),
('اختياري هو المقترح الثاني.','اختياري هو المقترح الأول.')],
['أقبل الثانية. أسحب موافقتي على الثانية.','أقبل الأولى. غيرت رأيي: أرفض الأولى.','أؤيد الأولى. أرفض الأولى.','أقبل أحدهما.','سنعود إلى هذا لاحقا.','أقبل الثانية إذا تم التوقيع.'])}
with Path(__file__).with_name('nouveau.jsonl').open('w',encoding='utf8') as out:
    def emit(*row): print(json.dumps(row,ensure_ascii=False),file=out)
    for lang,(a,b,n,claims,ends,contexts) in bank.items():
        for j,claim in enumerate(claims):
            for i,(yes,no) in enumerate(ends):
                prefix=f'{a} : « {n} » {b if i not in (0,5) else a} : « {claim} » '
                for y,end in [(True,yes),(False,no)]:
                    emit('blocage',lang,('057','080','098')[j//2],i,y,prefix+end)
        for who in [a,b]:
            for i,end in enumerate(contexts):
                emit('contexte',lang,'review',i,i>=2,f'{a} : « 11 h » {who} : « 13 h » '+end)
