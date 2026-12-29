"""Étude contrôlée. Aucune requête à un moteur."""
from pathlib import Path
import sys,random,collections,json,unittest,contextlib,io,tempfile
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'auto'))
import mizan_auto as m

def rows(errors=(),n=48):
    data={}
    for i in range(n):
        t=m.task_for(687342,'R',i)
        y=t['expected']
        if i in errors:
            y=y[:2]+('B' if y[-1]=='A' else 'A')
        data[i]=dict(**m.grade(y,t['expected'],'stop'),ms=100,tokens=100,
                     lang=t['lang'],kind=t['kind'],shift=t['shift'])
    return data

class Suite(unittest.TestCase):
    def test_signal(self):
        pool=rows()
        good=[i for i,t in pool.items() if t['kind'] in ('certain','impossible')]
        a=rows([i for i in good if pool[i]['lang']!='ar'][:11])
        b=rows([i for i in good if pool[i]['lang']=='ar'][:1])
        self.assertTrue(m.compare(a,b,'quality',.005)['signal'])
        audit=m.paired_audit(a,b)
        self.assertEqual(audit['groups']['ar']['delta'],-6.25)
        self.assertIn('ar',audit['alerts'])
        self.assertEqual(audit,m.paired_audit(dict(reversed(list(a.items()))),b))
    def test_clean(self):
        for n in [48,96,192,384]:
            self.assertFalse(m.paired_audit(rows(range(n),n),rows(n=n))['alerts'])
    def test_invalid(self):
        a,b=rows(),rows()
        b.pop(0)
        with self.assertRaises(ValueError):m.paired_audit(a,b)
        a.pop(0)
        with self.assertRaises(ValueError):m.paired_audit(a,b)
        a,b=rows(),rows()
        b[0]['shift']=not b[0]['shift']
        with self.assertRaises(ValueError):m.paired_audit(a,b)
    def simulate(self,mode):
        tasks={t['prompt']:(p,t) for p,n in zip('SRC',[48,96,48])
               for i in range(n) for t in [m.task_for(1,p,i)]}
        calls=collections.Counter()
        def generate(row,prompt,settings):
            p,t=tasks[prompt]
            candidate=settings['limit']==32
            calls[p,candidate]+=1
            v=t['expected']
            if not candidate and mode!='tie' and t['kind']=='certain':v='N:'+v[-1]
            if candidate and p=='C' and mode=='critical' and v[0]=='U':v='Y:A'
            if candidate and p=='C' and mode=='fine' and t['kind']=='impossible' and t['lang']=='ar' and t['shift']:v='Y:'+v[-1]
            if candidate and p=='C' and mode=='loss' and t['kind'] in ('impossible','certain') and t['lang']=='ar':v=('Y:' if v[0]=='N' else 'N:')+v[-1]
            return v,10,10,3,'stop'
        with tempfile.TemporaryDirectory() as tmp,patch.object(m,'probe',return_value=dict(identity='test',accepted=['limit'])),patch.object(m,'identify',return_value='test'),patch.object(m,'generate',generate),contextlib.redirect_stderr(io.StringIO()):
            r=m.campaign({'engine':'ollama'},Path(tmp)/'essai',1,'quality',1)
            m.report_file(Path(tmp),[r])
            self.assertFalse(r['activated'])
            self.assertEqual(calls['C',True],0 if mode=='tie' else 48)
            self.assertEqual(r['confirmed_for_review'],mode!='tie')
            return r['shadow_status']
    def test_common(self):
        for mode,status in [('tie','no_signal'),('clean','no_observed_loss'),('fine','local_watch'),('loss','review_required'),('critical','critical')]:
            with self.subTest(mode=mode):self.assertEqual(self.simulate(mode),status)

def stress():
    # Independent Bernoulli errors. All groups have the same true improvement.
    rng=random.Random(687342)
    results=[]
    for n in (48,192):
        for p in (.7,.9):
            count=collections.Counter(dict(signal=0,language=0,any_group=0))
            a,b=rows(n=n),rows(n=n)
            for _ in range(1000):
                for table,prob in [(a,p),(b,.95)]:
                    for v in table.values():
                        ok=rng.random()<prob
                        v.update(score=100*ok,source_ok=ok)
                if not m.compare(a,b,'quality',.005)['signal']:continue
                if any(sum(b[i]['score']-a[i]['score'] for i in a if a[i]['shift']==s)<0 for s in (False,True)):continue
                count['signal']+=1
                alerts=m.paired_audit(a,b)['alerts']
                count['language']+=int(bool(set(alerts)&{'fr','en','ar'}))
                count['any_group']+=int(bool(alerts))
            results.append(dict(n=n,base=p,candidate=.95,trials=1000,**count))
    print(json.dumps(results,indent=2))

if __name__=='__main__':
    if sys.argv[1:]==['stress']:stress()
    else:unittest.main(verbosity=2)
