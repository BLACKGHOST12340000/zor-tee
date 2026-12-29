from pathlib import Path
import sys,unittest,random,json,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parent))
import campagne as sim,calibration as c
from precision_requise import enough
from ancrage import parse
class Suite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=sim.sample(1701)
        cls.g=c.index(cls.rows)
    def test_quality(self):
        for p,flag in [('partiel','incomplete'),('instable','unjustified'),('vague','imprecise'),('erreur_source','unsupported')]:
            self.assertIn('global/'+flag,c.diagnostics(self.g['base'],self.g[p]))
    def test_tail(self):
        self.assertIn('p95_ms',c.decision(self.g['base'],self.g['pic'],.005)['reasons'])
    def test_null_cost(self):
        self.assertIsNone(c.summary(self.g['vague'])['ms_per_useful'])
    def test_disjoint(self):
        with self.assertRaises(ValueError):c.confirm(self.rows,lambda:sim.sample(1701,['equilibre','base']),lambda:[])
    def test_missing(self):
        for bad in (self.rows[:-1],self.rows+[self.rows[0]],self.rows[33:]):
            with self.assertRaises(ValueError):c.shortlist(bad)
    def test_metadata(self):
        for change in (dict(ms=-1),dict(ms=float('nan')),dict(tokens=True),dict(answerable='yes'),dict(ms=True),dict(lang='es'),dict(intent='threshold')):
            with self.assertRaises(ValueError):c.index([dict(self.rows[0],**change)]+self.rows[1:])
    def test_strata(self):
        with self.assertRaises(ValueError):c.shortlist([dict(v,intent='exact') for v in self.rows])
    def test_order(self):
        rows=self.rows.copy()
        random.Random(190).shuffle(rows)
        self.assertEqual(c.shortlist(rows),c.shortlist(self.rows))
    def test_front(self):
        r=c.shortlist(self.rows)
        self.assertEqual(r['front'],['equilibre','jetons'])
        self.assertEqual(r['finalist'],'equilibre')
    def test_late(self):
        def batch(i):
            rows=sim.sample(i,['base','equilibre'])
            for v in rows:
                if v['profile']=='equilibre':
                    x=next(a for a in rows if a['profile']=='base' and a['family']==v['family'] and a['lang']==v['lang'])
                    v['ms']=x['ms']*(.85 if i==12 or int(v['family'][-3:])<34 else 1)
            return rows
        r=c.confirm(self.rows,lambda:batch(11),lambda:batch(12))
        self.assertEqual(len(r['history']),2)
        self.assertEqual(r['status'],'review')
    def test_lazy(self):
        r=c.confirm(self.rows,lambda:sim.sample(111,['base','equilibre']),lambda:self.fail('second batch'))
        self.assertFalse(r['activated'])
        self.assertEqual(len(r['history']),1)
    def test_threshold(self):
        for phrase,want in [('au plus 9',True),('au plus 10',False),('au moins 10',True),('au moins 0',False),('exactement 4',True)]:
            f=parse('Atlas | 2026-03-04 | '+phrase+' livres','fr')
            self.assertEqual(enough(f,'threshold',10),want)
            self.assertEqual(enough(f,'exact'),phrase.startswith('exactement'))
    def test_replay(self):
        for name in ('avant','apres'):
            records=list(map(json.loads,Path(__file__).with_name(name+'.jsonl').read_text().splitlines()))
            self.assertEqual(len({(v['lang'],v['intent'],v['kind']) for v in records}),24)
            for v in records:
                correct=v['kind']=='precise' or (v['kind']=='bound' and v['intent']=='threshold')
                accepted=v['kind']!='false' if name=='avant' else correct
                self.assertEqual(v['action'],'kept' if accepted else 'withheld')
if __name__=='__main__':unittest.main(verbosity=2)
