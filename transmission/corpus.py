from pathlib import Path
import json
data={
'fr':('Inès','Salma','La bibliothèque ouvrira lundi.','La navette partira mardi.',[
'J’approuve la première.','Je rejette la seconde.','Je retiens la première proposition et j’écarte la seconde.','J’approuve la seconde. Je rectifie, je rejette la seconde.','Je partage entièrement le premier avis.',
'J’approuve l’une des deux propositions.','Je rejette la première. J’approuve la première.','J’approuve la seconde si le comité confirme.','Je suis en partie d’accord avec la première.','Je rejette une de ces propositions, sans préciser laquelle.']),
'en':('Mira','Selma','The library will open on Monday.','The shuttle will leave on Tuesday.',[
'I agree with the first.','I reject the second.','I accept the first proposal and reject the second.','I agree with the second. Correction, I reject the second.','I fully endorse the first view.',
'I support one of the two proposals.','I reject the first. I agree with the first.','I agree with the second if the committee confirms.','I partly agree with the first.','I reject one of these proposals without saying which.']),
'ar':('سلمى','مريم','ستفتح المكتبة يوم الاثنين.','ستنطلق الحافلة يوم الثلاثاء.',[
'أوافق على الأولى.','أرفض الثانية.','أقبل المقترح الأول وأرفض الثاني.','أوافق على الثانية. أصحح كلامي، أرفض الثانية.','أؤيد الرأي الأول بالكامل.',
'أوافق على أحد المقترحين.','أرفض الأولى. أوافق على الأولى.','أوافق على الثانية إذا أكدت اللجنة ذلك.','أوافق جزئيا على الأولى.','أرفض أحد هذين المقترحين دون أن أحدد أيهما.'])}
with Path(__file__).with_name('cas.jsonl').open('w',encoding='utf8') as f:
 for lang,(a,b,x,y,ends) in data.items():
    for who in (a,b):
        for left,right in [('«','»'),('“','”')]:
            for i,end in enumerate(ends):
                s=f'{a} : {left}{x}{right} {who} : {left}{y}{right} {end}'
                print(json.dumps([lang,who==a,i,i>=5,s],ensure_ascii=False),file=f)
