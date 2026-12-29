"""Recompute provenance, date boundaries and chat labels with separate formulas."""
import json,sys,runpy,tempfile,subprocess
from pathlib import Path
from datetime import date
from collections import Counter
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base))
import dossiers,equilibre
m=runpy.run_path(str(base/'Mizan-13-Profondeur.py'))
check=m['check']
def alternative(row):
    # Independently group by witness, convert dates to day numbers and use parity.
    readings=set()
    for name in ('A','B'):
        times={}
        for s,day,month,value in row['records']:
            when=date(2026,month,day)
            if s==name and when<=date(2026,3,15):times.setdefault(when,set()).add(value)
        if times:readings|=times[max(times)]-{0}
    chain=row['links']
    if '?' in chain:readings.clear()
    if chain.count('!')%2:readings={-x for x in readings}
    code='C' if len(readings)==2 else 'Y' if 1 in readings else 'N' if -1 in readings else 'M'
    if row['j']<3:a,b=code,row['rest'][0]
    elif row['j']>=6:a,b=code,'N'
    else:
        def encode(t,f):return ('C' if f else 'Y') if t else ('N' if f else 'M')
        x,y,z=[c in 'YC' for c in [code]+row['rest']]
        X,Y,Z=[c in 'NC' for c in [code]+row['rest']]
        a=encode((x and z) or (y and z),(X and Y) or Z)
        b=encode((x or y) and (x or z),(X and Y) or (X and Z))
    return a+b+('I' if a!=b else a)
def verify():
    rows=dossiers.rows(int((base/'chat/seed.txt').read_text()))
    saved=json.loads((base/'chat/rapport.json').read_text())
    check(len(rows)==len(saved)==36,'length')
    for row,r in zip(rows,saved):
        check(dossiers.display(row)==r['question'] and alternative(row)==r['expected']==r['given'],'review')
    print('Chat',Counter(len(r['links']) for r in rows),Counter(r['given'][2] for r in saved))
    extra=equilibre.make(int((base/'chat2/seed.txt').read_text()))
    saved=json.loads((base/'chat2/rapport.json').read_text())
    check(len(extra)==len(saved)==36,'balanced length')
    for row,r in zip(extra,saved):
        check(equilibre.render(row)==r['question'] and alternative(row)==r['expected']==r['given'],'balanced')
    print('Équilibre',Counter(len(r['links']) for r in extra),Counter(r['given'][2] for r in saved))
    for seed in range(100):
        for row in dossiers.rows(seed):check(dossiers.label(row)==alternative(row),'label')
    print('3600 contrôles linguistiques formels')
    counts=Counter()
    for line in (base/'mesures/traces.jsonl').read_text().splitlines():
        case=json.loads(line);t=m['case'](case['depth'],case['kind'],case['seed'])
        orig=m['indexed'](t)
        check(orig=={k:case[k] for k in orig},'trace')
        for day in ('2026-03-09','2026-03-10','2026-03-14','2026-03-15','2026-04-10'):
            t['asof']=day
            a=m['reference'](t);b=m['indexed'](t)
            check(a==b,'dates')
            counts[day]+=1
    print('Temporal',dict(counts))
    for folder in ('gardes-initial','gardes-apres','transfert-initial','transfert-intermediaire','transfert-apres','final-initial','final-apres','limites-avant','limites-intermediaire','limites-apres','inedit-avant','inedit-intermediaire','inedit-apres','hors-avant','hors-apres'):
        p=base/folder
        rows=[json.loads(line) for line in (p/'journal.jsonl').read_text().splitlines()]
        c=Counter(r['status'] for r in rows)
        check(c==json.loads((p/'bilan.json').read_text())['total'],'stats')
        print(folder,len(rows),dict(c))
    for script,folder in [('gardes.py','gardes-apres'),('reserve_gardes.py','transfert-apres'),('controle_final.py','final-apres'),('limites.py','limites-apres'),('inedit.py','inedit-apres'),('hors_echantillon.py','hors-apres')]:
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'run'
            subprocess.run([sys.executable,'-I','-B','-S',str(base/script),*([str(base.parent)] if script!='gardes.py' else []),str(out)],stdout=subprocess.DEVNULL,check=True)
            check((out/'journal.jsonl').read_text()==(base/folder/'journal.jsonl').read_text(),'journal '+folder)
    print('OK 1878 décisions de garde rejouées')
if __name__=='__main__':verify()
