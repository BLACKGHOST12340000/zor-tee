import sys,json,subprocess
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from protocole import verdict,check
def read(name):return json.loads((root/name).read_text())
plan=read('mesures/plan.json')
check(len(plan['held'])==60 and len(set(map(tuple,plan['held']+plan['pool'])))==225,'partition')
choices=read('mesures/choices.json')
results=read('mesures/results.json')
check(len(choices)==600 and len(results)==1200,'dimensions')
for i,row in enumerate(results):
    choice=choices[i%600]
    check(all(row[k]==v for k,v in choice.items()) and row['novel']==(i>=600),'choice')
    for axis,n in [('old',6),('new',10)]:
        check(plan['grid'][max(range(n),key=choice['scores'].__getitem__)]==row[axis],'selection')
    check(len(row['groups'])==60 and verdict(row['groups'],.05/1200,1.)==row['test'],'verdict')
    check(abs(row['means'][2]-row['means'][1]-row['test']['delta'])<1e-8,'delta')
print('OK 600 choix et 1200 évaluations')
subprocess.run([sys.executable,'-I','-B','-S',str(root/'tests.py')],check=True)
