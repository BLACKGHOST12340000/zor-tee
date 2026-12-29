"""Compare archived pairs, then replay candidate exactly in an isolated process."""
import subprocess,sys,collections,json
from pathlib import Path
base=Path(__file__).resolve().parent
def load(path):return [json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]
for script,old,new,idx in [('contexte13/libre.py','contexte13/fin','fin',4),('voix/essai.py','voix/avant','apres',4),('voix/transfert.py','voix/pre','post',4)]:
    prev=load(base.parent/(old+'.jsonl'))
    rows=load((base.parent/'recit' if new=='post' else base)/(new+'.jsonl'))
    raw=subprocess.check_output([sys.executable,'-I','-B','-S',base.parent/script,base.parent])
    if [json.loads(line) for line in raw.decode('utf8').splitlines()]!=rows:raise ValueError(script)
    if len(prev)!=len(rows) or any(x[:idx]!=y[:idx] or x[5]!=y[5] for x,y in zip(prev,rows)):raise ValueError(old)
    print(script,collections.Counter((x[idx],y[idx]) for x,y in zip(prev,rows)))
    if new=='apres':
        exact=0
        for rule,lang,rev,kind,r,text,ok,info,blocked in rows:
            a,b,n=('مايا','لينا','نورا') if lang=='ar' else ('Maya','Lina','Nora')
            who=None if kind=='unclear' else b if kind=='other' else a
            holder=None if kind=='unclear' else n if kind=='third' else 'narrator'
            stance={'third':'reported','unclear':'unknown','no':'reject'}.get(kind,'agree')
            quotes={chunk.split(' : « ')[0].strip():chunk.split(' : « ')[1] for chunk in text.split(' »')[:2]}
            exact+=int((info['holder'],info['target'],info['stance'],info['quotes'],info['quote'])==(holder,who,stance,quotes,quotes.get(who)))
        print('Raw quotation, holder and target',exact,len(rows))
        print('Unresolved and blocked',sum(x[-1] for x in rows if x[3]=='unclear'))
print('OK')
