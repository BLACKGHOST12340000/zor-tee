"""Semantic alternatives supplied by the author. Keys are generated separately."""
import json,random,sys,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from temps import batch
examples=[
("fr","Quand Awa a retrouvé Fatou, elle revenait de Pointe-Noire.","Awa revenait de Pointe-Noire","Fatou revenait de Pointe-Noire"),
("fr","Il a vu la voisine avec des jumelles.","Il utilisait les jumelles","La voisine avait les jumelles"),
("fr","Paul a promis à Marc de lui rendre son livre.","Le livre appartient à Paul","Le livre appartient à Marc"),
("en","Ruth told Mary that her pass had expired.","Ruth’s pass had expired","Mary’s pass had expired"),
("en","Visiting relatives can be exhausting.","Paying visits to relatives is tiring","Relatives who come to visit are tiring"),
("en","I saw the man on the hill with a telescope.","I used a telescope","The man had a telescope"),
("ar","أخبرت ليلى سلمى أن طلبها قُبل.","قُبل طلب ليلى","قُبل طلب سلمى"),
("ar","رأيت الرجل بالمنظار.","استعملتُ المنظار","كان المنظار مع الرجل"),
("ar","قالت مريم لهند إنها ستغادر غدا.","مريم هي التي ستغادر","هند هي التي ستغادر")]
days=['2026-03-08','2026-03-10','2026-03-12','2026-03-14']
out=Path(sys.argv[1]);out.mkdir()
counts=collections.Counter()
with (out/'questions.jsonl').open('x',encoding='utf8') as q,(out/'cle.jsonl').open('x',encoding='utf8') as k:
 for ix,(lang,text,a,b) in enumerate(examples):
    for n in (10,25,50,100,1000,10000):
        r=random.Random(9000*ix+n)
        flips=sorted(r.sample(range(1,n+1),r.randint(1,8)))
        s=-1 if len(flips)%2 else 1
        edges=[(j-1,j,-1 if j in flips else 1) for j in range(1,n+1)]
        rows=[('A','Nord',0,days[0],1),('B','Sud',0,days[1],-1),('C','Nord',0,days[2],0),('D','Sud',0,days[3],0)]
        verdicts=batch(dict(depth=n,edges=edges,records=rows),days)
        for j,day in enumerate(days):
            v=verdicts[j]['verdict']
            if v!=('YCNM' if s==1 else 'NCYM')[j]:raise ValueError((ix,n,j))
            w=v if (n+ix+j)%2==0 else {'Y':'N','N':'Y','C':'M','M':'C'}[v]
            key=f'{ix}-{n}-{j}'
            print(json.dumps([key,lang,text,a,b,n,flips,rows,day,w],ensure_ascii=False),file=q)
            ans=v if v==w else 'I'
            print(json.dumps([key,v,w,ans]),file=k)
            counts[ans]+=1
print(counts)
