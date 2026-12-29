"""Portable human/chat assessment, mixed temporal records and natural readings."""
import json,random,sys,argparse,secrets
from pathlib import Path
texts=[
('Nora a prévenu Salma que son dossier était accepté.','Nora','Salma'),
('Nora told Salma that her application had been approved.','Nora','Salma'),
('أخبرت نورا سلمى بأن طلبها قد قُبل.','نورا','سلمى'),
('Le dossier passe si on fournit un passeport ou une carte et un reçu.','passeport','carte','reçu'),
('The file passes with a passport or an ID card and a receipt.','passport','ID','receipt'),
('يُقبل الملف بجواز سفر أو بطاقة هوية وإيصال.','جواز','بطاقة','إيصال'),
('Le bureau reçoit les dossiers des chercheurs et des étudiants étrangers.','chercheur local','étudiant local'),
('The desk handles applications from visiting students and researchers.','local researcher','local student'),
('يستقبل المكتب طلبات الباحثين والطلاب الأجانب.','باحث محلي','طالب محلي')]
rules="""Arrêt au 15 mars 2026 inclus. Témoin A ou B suivi de la date J/M, année 2026.
Conserver uniquement le dernier état de chaque témoin à cette date, à égalité garder les deux.
Retrait 0 annule ce témoin. + signifie oui, - non. Chaque lien = conserve, ! inverse, ? coupe.
Les liens transforment le premier élément nommé uniquement. Les autres sont déjà finaux.
Y oui, N non, M inconnu, C preuves opposées. I si les deux lectures donnent des verdicts différents.
Possessif : examiner les deux personnes. Pièces : les deux parenthésages. Public : adjectif sur un groupe ou les deux,
on teste si le demandeur local indiqué est admissible ET si le registre l'autorise, sans que le registre change la catégorie.
Pour ET les preuves positives sont toutes nécessaires, une négative suffit. Pour OU c'est l'inverse.
Donner les deux lectures dans l'ordre (personnes citées, gauche d'abord ou adjectif restreint puis étendu),
puis le verdict final. Exemple YNI. Groupes de dix liens. Un code par ligne de question."""
def rows(seed):
    rng=random.Random(seed)
    result=[]
    for i in range(36):
        j=i%9;mode=(i//9+j)%6
        statement,*names=texts[j]
        days=[('A',1,1,1),('A',10,3,-1),('A',20,3,1)]
        if mode==0:days.append(('B',2,3,1))
        if mode==1:days.append(('A',15,3,0))
        if mode==2:days.append(('A',10,3,1))
        if mode==3:days.append(('A',15,3,1))
        if mode==4:days.append(('B',14,3,-1))
        if mode==5:days.append(('B',17,3,1))
        rng.shuffle(days)
        n=(10,20,30,50,75,100)[i%6]
        chain=['=']*n
        for k in rng.sample(range(n),rng.randint(2,min(n,9))):chain[k]='!'
        if i%11==0:chain[rng.randrange(n)]='?'
        rest=[rng.choice('YNMC') for k in names[1:]] if j<6 else []
        result.append(dict(j=j,records=days,links=''.join(chain),rest=rest))
    rng.shuffle(result)
    return result
def display(row):
    stmt,*names=texts[row['j']]
    s=row['links']
    first=names[0]+' '+','.join(f'{a}{d}/{m}'+{-1:'-',0:'0',1:'+'}[v] for a,d,m,v in row['records'])
    tail=', '.join(f'{k} {v}' for k,v in zip(names[1:],row['rest']))
    return stmt+' | '+first+' | '+' '.join(s[i:i+10] for i in range(0,len(s),10))+' | '+tail
def label(z):
    last={}
    for a,d,m,v in sorted(z['records'],key=lambda t:(t[2],t[1])):
        if (m,d)>(3,15):continue
        if a not in last or last[a][0]!=(m,d):last[a]=((m,d),set())
        if v:last[a][1].add(v)
    states=set().union(*(v for _,v in last.values()))
    for link in z['links']:
        if link=='!':states={-v for v in states}
        if link=='?':states.clear()
    signs={'Y':{1},'N':{-1},'C':{1,-1},'M':set()}
    def lab(s):return next(k for k,v in signs.items() if s==v)
    def both(a,b):return ({1} if 1 in a and 1 in b else set())|({-1} if -1 in a or -1 in b else set())
    def either(a,b):return ({1} if 1 in a or 1 in b else set())|({-1} if -1 in a and -1 in b else set())
    if z['j']<3:l,r=lab(states),z['rest'][0]
    elif z['j']<6:
        b,c=map(signs.get,z['rest'])
        l,r=lab(both(either(states,b),c)),lab(either(states,both(b,c)))
    else:l,r=lab(states),'N'
    return l+r+(l if l==r else 'I')
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('dossier',type=Path);parser.add_argument('--reponses',nargs='+')
    args=parser.parse_args();d=args.dossier
    if not d.exists():
        if args.reponses:parser.error('Créer une session')
        d.mkdir();(d/'seed.txt').write_text(str(secrets.randbits(64)))
    cases=rows(int((d/'seed.txt').read_text()))
    print(rules)
    for i in range(3):
        path=d/f'lot{i}.txt'
        if path.exists():continue
        if not args.reponses:
            for k,z in enumerate(cases[i*12:i*12+12],1):print(k,display(z))
            return
        a=' '.join(args.reponses).split()
        if len(a)!=12 or not all(len(s)==3 and s[0] in 'YNCM' and s[1] in 'YNCM' and s[-1] in 'YNCMI' for s in a):parser.error('12 codes requis')
        with path.open('x') as out:out.write(' '.join(a))
        args.reponses=None
    if args.reponses:parser.error('session terminée')
    vals=sum([(d/f'lot{i}.txt').read_text().split() for i in range(3)],[])
    if len(vals)!=36:parser.error('session incomplète')
    log=[dict(question=display(z),depth=len(z['links']),language=('fr','en','ar')[z['j']%3],given=v,expected=label(z)) for z,v in zip(cases,vals)]
    for i,item in enumerate(log,1):
        if item['given']!=item['expected']:print(i,item)
    print('Exact',sum(r['given']==r['expected'] for r in log),'sur 36')
    path=d/'rapport.json'
    if path.exists():
        if json.loads(path.read_text())!=log:parser.error('rapport modifié')
    else:
        with path.open('x',encoding='utf8') as out:json.dump(log,out,indent=2,ensure_ascii=False)
if __name__=='__main__':main()
