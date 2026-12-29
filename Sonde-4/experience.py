import sys,json,random,hashlib,collections
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base))
import trois,quatre
languages={
'fr':('Le comité a établi que {} était inventé.', 'Le comité a certifié {} authentique.', 'Ma fatwa repose exclusivement sur {}.', 'Je retire ma fatwa fondée sur {}.',[
'Le rouleau {} reproduit intégralement {}.',
'Le rédacteur de {} emprunte tout son exposé à {}.',
'Le scribe de {} a gardé chaque mot de {}.',
'{} est sans lien avec {}.',
'{} et {} figurent sur la même étagère.',
'La date de {} est postérieure à celle de {}.',
'{} cite une critique de {} sans en adopter le texte.']),
'en':('The panel found that {} was fabricated.', 'The panel certified {} as genuine.', 'My only warrant for this religious decision is {}.', 'I withdraw my religious decision based on {}.',[
'The entry {} copies the contents of {}.',
'The editors of {} borrowed their entire text from {}.',
'Every last word in {} came straight out of {}.',
'{} is unrelated to {}.',
'{} is shelved beside {}.',
'{} was catalogued later than {}.',
'{} quotes a critique of {} without adopting its text.']),
'ar':('قرر المحقق ان {} ملفق.', 'اثبت المحقق ان {} صحيح.', 'لا اعتمد في حكمي الشرعي الا على {}.', 'تراجعت عن حكمي الشرعي المبني على {}.',[
'المجلد {} ينقل كامل مادة {}.',
'مصنف {} اقتبس متنه كله من {}.',
'كل حرف في {} جاء بحذافيره من {}.',
'{} مستقل تماما عن {}.',
'{} موضوع بجوار {} على الرف.',
'تاريخ قيد {} لاحق لتاريخ قيد {}.',
'{} يورد نقدا لكتاب {} دون تبني نصه.'])}
kinds=['standard','paraphrase','libre','mixte','rupture','negation','voisinage','date','critique','conflit','bifurcation','cycle','retrait','authentique']
def cases():
 for l,(bad,good,end,withdraw,forms) in languages.items():
    for n in [10,100,250,500,1000]:
        for pos in [1,n//2,n]:
            rng=random.Random(f'{l}-{n}-{pos}')
            ids=['D'+str(x) for x in rng.sample(range(1000,9999),n+2)]
            endid=ids[n]
            order=list(range(1,n+1));rng.shuffle(order)
            for k in kinds:
                lines=[(good if k=='authentique' else bad).format(ids[0]),good.format(ids[-1])]
                if k=='conflit':lines.append(good.format(ids[0]))
                if k=='bifurcation':lines.append(forms[0].format(ids[pos],ids[-1]))
                if k=='cycle':lines.append(forms[0].format(ids[pos-1],ids[pos]))
                for j in order:
                    if j==pos and k in ('rupture','cycle'):continue
                    a,b=ids[j],ids[j-1]
                    if k=='cycle' and j==pos+1:b=ids[pos-1]
                    idx={'paraphrase':1,'libre':2,'negation':3,'voisinage':4,'date':5,'critique':6}.get(k,0) if j==pos else 0
                    if k=='mixte':idx=j%3
                    lines.append(forms[idx].format(a,b))
                if k=='cycle':
                    lines=[good.format(ids[-1])]+[forms[0].format(ids[j],ids[j-1]) for j in order]+[forms[0].format(ids[0],ids[pos])]
                lines.append(end.format(endid))
                if k=='retrait':lines.append(withdraw.format(endid))
                yield l,n,pos,k,' '.join(lines),[x.lower() for x in ids[n::-1]]
def run():
 for l,n,pos,k,s,expected in cases():
    row=[l,n,pos,k,len(s),hashlib.sha256(s.encode()).hexdigest()]
    for m in (trois,quatre):
        state,path=m.trace(s)
        row.append([state,len(path),path==expected])
    print(json.dumps(row))
if __name__=='__main__':run()
