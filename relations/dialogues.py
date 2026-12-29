from pathlib import Path
import json
variants=[
('fr','Yasmine','Jean','Le guichet ferme.','La salle reste ouverte.',[
'Je valide la seconde. Je me ravise, je refuse la seconde.',
'Je choisis la première. Je retire mon accord sur la première.',
'Je me ravise : je valide la seconde.',
'Je refuse la première. Je valide la première.',
'Je soutiens l’une des deux sans dire laquelle.',
'Je valide la première si le directeur confirme.',
'Je souscris en partie à la seconde.',
'Cela mérite que je consulte mes notes.']),
('en','Jill','Will','The counter closes.','The hall stays open.',[
'I endorse the second. On second thought: I dismiss the second.',
'I choose the first. I withdraw my support for the first.',
'I reconsidered: I agree with the second.',
'I dismiss the first. I endorse the first.',
'I side with one of them without naming which.',
'I support the first if the director agrees.',
'I partially agree with the second.',
'This warrants a look at my notes.']),
('ar','مها','عمر','يغلق الشباك.','تبقى القاعة مفتوحة.',[
'أتبنى الثانية. بعد المراجعة: أرفض الثانية.',
'أختار الأولى. أسحب موافقتي على الأولى.',
'بعد المراجعة: أقبل الثانية.',
'أرفض الأولى. أتبنى الأولى.',
'أؤيد أحد القولين دون تحديد.',
'أقبل الأولى إذا وافق المدير.',
'أوافق جزئيا على الثانية.',
'هذا يستدعي مراجعة أوراقي.'])]
with Path(__file__).with_name('positions.jsonl').open('w',encoding='utf8') as out:
 for l,a,b,x,y,tails in variants:
    for who in (a,b):
        for i,end in enumerate(tails):
            print(json.dumps(['position',l,'review',i,i>=3,f'{a} : « {x} » {who} : « {y} » '+end],ensure_ascii=False),file=out)
