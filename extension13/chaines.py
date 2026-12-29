"""Oracled signed chains with shortcuts, dated corrections and broken edges."""
from pathlib import Path
import runpy,random,math,json,collections,sys
m=runpy.run_path(str(Path(__file__).resolve().parents[1]/'profondeur13/Mizan-13-Profondeur.py'))
days=['2024-02-28','2024-02-29','2024-03-01','2024-03-02','2024-03-03']
counts=collections.Counter()
with open(sys.argv[1],'x') as out:
 for n in (10,25,50,100,150,250,500,1000):
  for i in range(40):
   r=random.Random(31000*n+i)
   s=r.choices([-1,1],k=n); a=n//4;b=3*n//4
   edges=[(j,j+1,x) for j,x in enumerate(s) if i%4!=3 or j!=n//2]
   if i%4 in (1,2):edges.append((a,b,math.prod(s[a:b])*(1 if i%4==1 else -1)))
   rows=[('A','A',0,days[0],1),('B','B',0,days[1],-1),('C','A',0,days[2],-1),('D','B',0,days[3],0),('E','A',0,days[4],1),('F','A',0,days[4],-1)]
   for j,selected in enumerate(['A','AB','BC','C','EF']):
    r.shuffle(edges);r.shuffle(rows)
    t=dict(depth=n,edges=edges,records=rows,asof=days[j])
    p=math.prod(s)
    def ids(sign):
     return [k for k in selected if i%4!=3 and (i%4==2 or p*(1 if k in 'AE' else -1)==sign)]
    x,y=ids(1),ids(-1)
    expected=dict(positive=x,negative=y,verdict='C' if x and y else 'Y' if x else 'N' if y else 'M')
    got=m['indexed'](t)
    if got!=expected:raise ValueError((n,i,j,got,expected))
    if i<4 and m['reference'](t)!=expected:raise ValueError((n,i,j))
    counts[got['verdict']]+=1
    print(json.dumps([n,i,days[j],got]),file=out)
print(counts)
