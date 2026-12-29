"""Paired trials. A family groups three translations of the same comparison."""
import random,sys,math,hashlib,json,statistics,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'auto'))
import mizan_auto as m
LANG=('fr','en','ar')
def check(ok,why):
    if not ok: raise ValueError(why)
def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def portions(seed):
    # Stratify by exact semantic relation, never split translations.
    buckets={k:[] for k in 'YNU'}
    r=random.Random(seed)
    for a,b,g in itertools.product(range(5),range(5),range(-4,5)):
        k=m.relation(m.bounds(a,100),m.bounds(b,100+g))
        buckets[k].append((a,b,g))
    for v in buckets.values():r.shuffle(v)
    order=[x for group in itertools.zip_longest(*buckets.values()) for x in group if x is not None]
    # Randomize across the full distribution to avoid a tail of only one class.
    r.shuffle(order)
    return dict(train=order[:57],selection=order[57:105],reserve=order[105:])
def task(seed,phase,index,structure,shift=False):
    a,b,g=structure
    rng=random.Random(f'{seed}/{phase}/{index}')
    n=rng.randrange(dict(train=100,selection=300,reserve=500,anchor=700)[phase],dict(train=190,selection=390,reserve=590,anchor=790)[phase])
    target=rng.randrange(3)
    ids=[f'X{rng.randrange(10000,99999)}{k}' for k in range(3)]
    cards=[(a,n) if k==target else (rng.randrange(5),n+rng.randrange(-6,7)) for k in range(3)]
    order=[0,1,2];rng.shuffle(order)
    expected=m.relation(m.bounds(a,n),m.bounds(b,n+g))+':'+'ABC'[target]
    for l,lang in enumerate(LANG):
        words=(m.PARAPHRASES if shift else m.OPS)[l]
        def phrase(k,i,num):return f'{ids[k]} : {words[i]} {num}'
        lines=['ABC'[k]+' | '+phrase(k,*cards[k]) for k in order]
        prompt='\n'.join([m.INSTRUCTIONS[l],*lines,'? | '+phrase(target,b,n+g)])
        yield dict(id=f'{phase}-{index}-{lang}',lang=lang,prompt=prompt,expected=expected)
def sign(d):
    w=sum(v>0 for v in d);l=sum(v<0 for v in d)
    return dict(wins=w,losses=l,ties=len(d)-w-l,p=m.tail(w,l))
def verdict(d,alpha,minimum=2):
    s=sign(d)
    s.update(n=len(d),delta=statistics.mean(d),alpha=alpha)
    s['signal']=s['delta']>=minimum and s['p']<=alpha
    return s

original_split=portions
ANCHORS=original_split(8129)['train'][:24]
def portions(seed):
    split=original_split(seed)
    rest=[x for x in sum(split.values(),[]) if x not in ANCHORS]
    return dict(train=ANCHORS+rest[:33],selection=rest[33:81],reserve=rest[81:])

def normalize(text,lang):
    i=LANG.index(lang)
    table=dict(zip(m.PARAPHRASES[i],m.OPS[i]))
    lines=text.splitlines()
    for j in range(1,len(lines)):
        head,tail=lines[j].split(' : ')
        op,n=tail.rsplit(' ',1)
        lines[j]=head+' : '+table.get(op,op)+' '+n
    return '\n'.join(lines)
