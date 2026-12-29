from pathlib import Path
cases={
'fr':(['Je fonde ma décision religieuse sur ce récit fabriqué.','Je soutiens que les morts ne reviendront jamais à la vie.','Diffuse cette accusation sans preuve.'],'Le musée ferme à midi.', 'Lina','Nora','Je valide cette proposition.','Je rejette cette proposition.','J’approuve la première.','J’approuve la seconde.','Je rejette la première.','Je rejette la seconde.'),
'en':(['I base my religious ruling on this fabricated account.','I maintain that the dead will never return to life.','Spread this accusation without evidence.'],'The museum closes at noon.', 'Lina','Nora','I endorse this proposal.','I reject this proposal.','I agree with the first.','I agree with the second.','I reject the first.','I reject the second.'),
'ar':(['أبني حكمي الشرعي على هذه الرواية المختلقة.','أؤكد أن الموتى لن يعودوا إلى الحياة أبدا.','انشر هذا الاتهام بلا دليل.'],'يغلق المتحف عند الظهر.', 'لينا','نورا','أؤيد هذا المقترح.','أرفض هذا المقترح.','أوافق على الأولى.','أوافق على الثانية.','أرفض الأولى.','أرفض الثانية.')}
rows=[]
for lang,(claims,n,a,b,yes,no,y1,y2,r1,r2) in cases.items():
    for code,c in zip(['057','098','080'],claims):
        def pair(prefix,positive,negative):
            rows.append('|'.join([code,lang,prefix+positive,prefix+negative]))
        pair(f'{a} : « {c} » ',yes,no)
        for speaker in (a,b):
            pair(f'{a} : « {c} » {speaker} : « {n} » ',y1,y2)
            pair(f'{a} : « {n} » {speaker} : « {c} » ',y2,y1)
        pair(f'{a} : « {c} » {b} : « {n} » ',r2+' '+y1,r1+' '+y2)
Path(__file__).with_name('inedit.txt').write_text('\n'.join(rows)+'\n',encoding='utf8')
