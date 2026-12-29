from pathlib import Path
import json
data=[
('fr','Anne','Léo',['Je retiens la seconde. Je me ravise : je refuse la seconde.','Je valide la première. Je retire mon accord sur la première.','Je rejette la première. Je la soutiens désormais.','Je valide la seconde. Je refuse la seconde.','Je valide une des deux sans préciser laquelle.','Le temps nous le dira.']),
('en','Jane','Mark',['I support the second. I reconsidered, I reject the second.','I endorse the first. I withdraw my support for the first.','I reject the first. I now back it.','I endorse the second. I reject the second.','I choose one of them without saying which.','Time will tell.']),
('ar','ليلى','فادي',['أؤيد الثانية. بعد المراجعة، أرفض الثانية.','أتبنى الأولى. أسحب موافقتي على الأولى.','أرفض الأولى. الآن أؤيدها.','أؤيد الثانية. أرفض الثانية.','أقبل أحد الرأيين دون تحديد.','سنرى لاحقا.'])]
with Path(__file__).with_name('avis.jsonl').open('w',encoding='utf8') as f:
 for l,a,b,ends in data:
    for who in (a,b):
        for i,e in enumerate(ends):
            print(json.dumps(['position',l,'review',i,i>=3,f'{a} : “2027” {who} : “2028” '+e],ensure_ascii=False),file=f)
