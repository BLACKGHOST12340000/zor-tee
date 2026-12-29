"""Offline and loopback doubles. No installed model used."""
import sys,tempfile,json,unittest,random
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import local as l
import verifier as v
from protocole import *
class Suite(unittest.TestCase):
    def test_tail_exact(self):
        for w in range(1,80):
            for loss in range(w):
                self.assertEqual(l.derive.probability(w,loss),m.tail(w,loss))
        self.assertEqual(l.derive.probability(600,552),m.tail(600,552))
    def test_intermittent(self):
        a=[[i//3]*72 for i in range(96)]
        self.assertEqual(l.derive.guarded(a,a)['status'],'serial_dependence')
    def test_shift(self):
        rng=random.Random(154)
        a=[[int(rng.random()<.30) for _ in range(72)] for i in range(96)]
        b=[[int(rng.random()<.70) for _ in range(72)] for i in range(96)]
        self.assertTrue(l.derive.guarded(a,b)['alert'])
        self.assertFalse(l.derive.guarded(a,a)['alert'])
        self.assertEqual(l.derive.guarded(a,b),l.derive.guarded(b,a))
    def test_duplicates(self):
        a=[[0]*72]*4
        b=[[1]*72]*4
        self.assertFalse(l.derive.guarded(a,b)['alert'])
        self.assertEqual(l.derive.guarded(a,b)['status'],'constant_panels')
        a=[r[:-1]+[i] for i,r in enumerate(a)]
        b=[r[:-1]+[i] for i,r in enumerate(b)]
        self.assertTrue(l.derive.guarded(a,b)['alert'])
        b[1]=b[0]
        self.assertEqual(l.derive.guarded(a,b)['status'],'possible_dependence')
    def test_budget(self):
        for n,k in [(0,4),(2,4),(3,8),(18,8),(19,16),(24,16),(25,32),(29,32),(30,96),(72,96)]:
            self.assertEqual(l.derive.budget([0]*72,[1]*n+[0]*(72-n)),k)
    def test_conditional(self):
        a=[[0]*72]*4
        b=[[1]*12+[0]*60]*4
        self.assertAlmostEqual(l.derive.compare(a,b)['p'],1/256)
        self.assertFalse(l.derive.compare(a,a)['alert'])
        self.assertFalse(l.derive.compare(a,b[:2]+a[2:])['alert'])
        with self.assertRaises(ValueError):l.derive.compare(a,b[:2])
    def test_isolate(self):
        with patch.object(l,'verify_finalist',side_effect=[dict(status=x) for x in ('effect_observed','effect_observed','inconclusive')]) as f:
            s=l.isolate({},dict(temperature=.2,top_p=.9),dict(temperature=.5,top_p=.65),2)
            self.assertEqual(s['status'],'inconclusive')
            self.assertEqual(f.call_args_list[-1].args[3],6)
    def test_controls(self):
        import controle
        with tempfile.TemporaryDirectory() as tmp:
            paths=[]
            for j in range(3):
                def row(i):
                    return [dict(lang=LANG[t%3],task=str(t),hash=digest([j,i,t]),correct=False) for t in range(72)]
                state=dict(identity=dict(name='a' if j<2 else 'b'),base=dict(limit=64),anchor=row(0),repeat=row(0),panels=[row(i+1) for i in range(4)])
                paths.append(Path(tmp)/str(j))
                m.write(paths[-1],state)
            result=controle.evaluate(paths)
            self.assertFalse(result['publication_ready'])
            self.assertIn('control_not_testable',result['flags'])
            self.assertIn('control_changed',controle.evaluate(paths[::-1])['flags'])
            self.assertIn('identical_panels',controle.evaluate([paths[0]]*3)['flags'])
    def test_followup(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(l,'identity',return_value={'name':'x'}),patch.object(l,'effects',return_value=dict(tests={'limit':dict(status='effect_observed')})):
            a=Path(tmp)/'a';b=Path(tmp)/'b'
            for path,label in ((a,'U:A'),(b,'U:B')):
                with patch.object(m,'generate',return_value=(label,2,20,3,'stop')):
                    l.run({},path,44,None if path==a else a/'ancre.json',anchor_only=True)
            data=json.loads((b/'derive.json').read_text())
            self.assertFalse(data['behavior']['alert'])
            self.assertEqual(data['behavior']['changed_tasks'],72)
            self.assertIsNone(data['behavior']['p'])
            self.assertEqual(data['changed'],[])
            self.assertIsNotNone(data['baseline10'])
            self.assertFalse(data['publication_ready'])
            self.assertFalse((b/'choix.json').exists())
    def test_partitions(self):
        for seed in range(50):
            s=portions(seed)
            self.assertEqual(len(set(sum(s.values(),[]))),225)
            self.assertEqual([len(x) for x in s.values()],[57,48,120])
    def test_holdout(self):
        for seed in range(500):
            s=portions(seed)
            self.assertFalse(set(ANCHORS).intersection(s['selection']+s['reserve']))
    def test_noise(self):
        def state(k):
            a=[dict(task=i,lang=i%3,hash=int(i//3<k)) for i in range(72)]
            return dict(anchor=a,repeat=a)
        self.assertFalse(l.contrast(state(0),state(4))['alert'])
        self.assertTrue(l.contrast(state(0),state(5))['alert'])
        self.assertFalse(l.contrast(state(0),state(0))['alert'])
    def test_normalize(self):
        for i,k in enumerate(sum(portions(12).values(),[])):
            for a,b in zip(task(12,'selection',i,k),task(12,'selection',i,k,True)):
                self.assertEqual(normalize(b['prompt'],b['lang']),a['prompt'])
                self.assertEqual(normalize(a['prompt'],a['lang']),a['prompt'])
    def test_relation(self):
        import operator
        for a,b,g in sum(portions(8129).values(),[]):
            def values(i,n):return {j for j in range(110) if [operator.eq,operator.ge,operator.le,operator.gt,operator.lt][i](j,n)}
            x,y=values(a,100),values(b,100+g)
            self.assertEqual(m.relation(m.bounds(a,100),m.bounds(b,100+g)),'Y' if x<=y else 'N' if x.isdisjoint(y) else 'U')
    def test_sign(self):
        self.assertAlmostEqual(sign([0,1,-1,1])['p'],.5)
        self.assertEqual(sign([0]*30)['p'],1)
        self.assertFalse(verdict([1]*40,.01)['signal'])
    def test_drift(self):
        def state(model,label):
            return dict(identity=dict(name='x',quantization=model),base={'limit':64},
              anchor=[dict(task=str(i),lang=LANG[i%3],correct=label,hash=str(label)) for i in range(72)])
        a=state('F',True);b=state('Q',False)
        self.assertFalse(l.drift(a,a)['quality_alert'])
        self.assertTrue(l.drift(a,b)['quality_alert'])
        self.assertEqual(l.drift(a,b)['changed'],['quantization'])
        self.assertEqual(l.drift(a,state('F',False))['different_output'],72)
        b['anchor'].reverse()
        with self.assertRaises(ValueError):l.drift(a,b)
    def test_identity_change(self):
        with patch.object(l,'identity',side_effect=[1,2]),patch.object(l,'effects',return_value={}):
            with tempfile.TemporaryDirectory() as root:
                with self.assertRaises(ValueError):l.run({},Path(root)/'run',1)
                self.assertFalse((Path(root)/'run'/'resultat.json').exists())
    def test_effects(self):
        def gen(r,p,o):return 'same',1,12,min(4,o['limit']),'stop'
        with patch.object(m,'generate',gen),patch.object(m,'probe',return_value=dict(accepted=['limit','temperature','top_p'])):
            s=l.effects({})
            self.assertEqual(s['native_verified'],[])
            self.assertEqual(s['tests']['temperature']['status'],'inconclusive')
            self.assertEqual(s['tests']['temperature']['tested'],(0.,1.))
            self.assertEqual(s['tests']['limit']['status'],'effect_observed')
            self.assertEqual(s['tests']['top_k']['status'],'rejected_at_probe')
    def test_finalist(self):
        for active in (True,False):
            def gen(r,p,o):return 'x',1,10,o['limit'] if active else 3,'stop'
            with patch.object(m,'generate',gen):
                ev=l.verify_finalist({},dict(limit=64),dict(limit=32),1)
                self.assertEqual(ev['status'],'effect_observed' if active else 'inconclusive')
        self.assertEqual(l.verify_finalist({},dict(limit=64),dict(limit=64),1)['status'],'local_transform')
    def test_http(self):
        with v.servers(201),tempfile.TemporaryDirectory() as root:
            d=m.detect()
            for engine in m.PORTS:
                path=Path(root)/engine
                result=l.run(d[engine]['models'][0],path,933)
                self.assertFalse(result['activated'])
                self.assertEqual(result['status'],'uncertain')
                self.assertEqual(result['history'][-1]['n'],120)
                self.assertTrue((path/'choix.json').exists())
                print('HTTP double',engine,len((path/'journal.jsonl').read_text().splitlines()))
    def test_all(self):
        with v.servers(201),tempfile.TemporaryDirectory() as root:
            out=Path(root)/'out'
            with patch.object(sys,'argv',['local.py','--tous','--sortie',str(out),'--ollama-port',str(m.PORTS['ollama']),'--lmstudio-port',str(m.PORTS['lmstudio'])]):
                self.assertEqual(l.main(),0)
            rows=json.loads((out/'comparaison.json').read_text())
            self.assertEqual(len(rows),2)
            plans=[json.loads(p.read_text()) for p in out.glob('essai-*/plan.json')]
            self.assertEqual(plans[0]['split_digest'],plans[1]['split_digest'])
            self.assertEqual(plans[0]['alpha'],.01/6)
            self.assertTrue(all(r['common']['n']==72 for r in rows))
    def test_critical(self):
        for mode,expected in [('critical','critical'),('gain','review'),('ties','uncertain'),('loss','futility')]:
            data={}
            for part in ('anchor','selection','reserve'):
                for j,struct in enumerate(portions(33 if part!='anchor' else 8129)[part if part!='anchor' else 'train']):
                    for r in task(8129 if part=='anchor' else 33,part,j,struct,part in ('selection','reserve') and j%2==1):
                        data[r['prompt']]=data[normalize(r['prompt'],r['lang'])]=r['expected']
            def gen(row,p,opt):
                if p.startswith('Trial '):return 'x',10,20,opt['limit'],'length'
                s=data[p]
                if mode=='loss' and opt['limit']==32 and any(int(x.split(' : ')[-1].split()[-1])>=490 for x in p.splitlines()[1:]):s='U:-'
                if mode not in ('ties','loss') and s[0]=='Y' and opt['limit']==64:s='N'+s[1:]
                return s,10 if opt['limit']==32 else 20,20,2,'length' if mode=='critical' and opt['limit']==32 else 'stop'
            caps=dict(tests={'limit':dict(status='effect_observed')})
            with tempfile.TemporaryDirectory() as tmp,patch.object(m,'generate',gen),patch.object(l,'identity',return_value={'name':'x'}),patch.object(l,'effects',return_value=caps):
                # Apply the critical finish to reserve only, to exercise the stop rule.
                orig=gen
                def generate(row,p,opt):
                    a,b,c,d,e=orig(row,p,opt)
                    return a,b,c,d,e if ' | ' in p and any(int(x.split(' : ')[-1].split()[-1])>=490 for x in p.splitlines()[1:]) else 'stop'
                with patch.object(m,'generate',generate):
                    r=l.run({},Path(tmp)/'test',33)
                self.assertEqual(r['status'],expected)
if __name__=='__main__':unittest.main(verbosity=2)
