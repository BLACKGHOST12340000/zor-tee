"""Local HTTP doubles. No calls to installed inference services."""
import json,sys,tempfile,threading,unittest,subprocess,contextlib,math
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
from unittest.mock import patch
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import mizan_auto as m

class Mock(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,obj,status=200):
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps(obj).encode())
    def do_GET(self):
        if self.path=='/api/v1/models':
            self.reply(dict(models=[dict(type='embedding'),dict(key='idle',type='llm',loaded_instances=[]),
                    dict(key='lm',type='llm',loaded_instances=[dict(id='lm-test',config={'context_length':4096})])]))
        elif self.path=='/api/tags':
            self.reply(dict(models=[dict(name='oll-test',digest='mock'),dict(name='other-cloud',digest='2')]))
        elif self.path=='/api/version':self.reply(dict(version='mock'))
        else:self.reply({},404)
    def do_POST(self):
        x=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path=='/api/show':return self.reply(dict(capabilities=['completion']))
        lm=self.path=='/api/v1/chat'
        if lm and x.get('store') is not False:return self.reply({},400)
        opts=x if lm else x['options']
        if lm and 'top_k' in opts:return self.reply({},422)
        text=x.get('input',x.get('prompt'))
        answer=self.server.answers.get(text,'x')
        if answer!='x' and opts.get('temperature')!=0. and answer.startswith('Y'):
            answer='N:'+answer[-1]
        n=1 if answer=='x' else 3
        if lm:self.reply(dict(model_instance_id=x['model'],output=[dict(type='message',content=answer)],
                 stats=dict(input_tokens=100,total_output_tokens=n)))
        else:self.reply(dict(model=x['model'],response=answer,done=True,done_reason='stop',prompt_eval_count=100,eval_count=n))

@contextlib.contextmanager
def servers(seed):
    answers={}
    for p,n in [('S',48),('R',96),('C',48)]:
        for i in range(n):
            c=m.task_for(seed,p,i)
            answers[c['prompt']]=c['expected']
    live=[]
    try:
        for k in m.PORTS:
            s=HTTPServer(('127.0.0.1',0),Mock)
            s.answers=answers
            threading.Thread(target=s.serve_forever,args=(.02,),daemon=True).start()
            live.append(s)
        with patch.dict(m.PORTS,{k:s.server_port for k,s in zip(m.PORTS,live)}):yield
    finally:
        for s in live:s.shutdown();s.server_close()

def row(score=100,ms=100,cost=10,critical=False):
    return dict(score=score,ms=ms,tokens=cost,critical=critical,claim_ok=True,source_ok=True,format_ok=True)

class Suite(unittest.TestCase):
    def test_http_both(self):
        with servers(500),tempfile.TemporaryDirectory() as folder:
            result=m.detect()
            self.assertEqual(result['lmstudio']['unloaded'],['idle'])
            self.assertEqual(result['ollama']['excluded'],['other-cloud'])
            for k in m.PORTS:
                current=result[k]['models'][0]
                path=Path(folder)/k
                # Exercise the real HTTP protocol but hold simulated latency fixed.
                original=m.generate
                def fixed(*a):
                    answer,ms,n,o,finish=original(*a)
                    return answer,10,n,o,finish
                with patch.object(m,'generate',fixed):
                    report=m.campaign(current,path,500,'quality',2)
                self.assertTrue(report['confirmed_for_review'])
                self.assertFalse(report['activated'])
                self.assertEqual(report['finalist'],'stable')
                self.assertEqual(report['common']['quality'],75)
                self.assertEqual(len(report['history']),1)
                caps=json.loads((path/'capacites.json').read_text())
                self.assertEqual('top_k' in caps['accepted'],k=='ollama')
                self.assertFalse(caps['verified_native'])
    def test_guide_double(self):
        with servers(323),tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test'
            cmd=[sys.executable,'-I','-B','-S',str(ROOT/'mizan_auto.py'),'guide','--sortie',str(p),
             '--ollama-port',str(m.PORTS['ollama']),'--lmstudio-port',str(m.PORTS['lmstudio'])]
            subprocess.run(cmd,input='T\n2\n1\n',text=True,check=True,capture_output=True,timeout=40)
            rows=json.loads((p/'resultat.json').read_text())
            self.assertEqual(len(rows),2)
            self.assertTrue(all(x['common']['n']==48 and not x['activated'] for x in rows))
            self.assertTrue((p/'BILAN.md').exists())
    def test_cli_double(self):
        with servers(112),tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test'
            cmd=[sys.executable,'-I','-B','-S',str(ROOT/'mizan_auto.py'),'sonder','--tous','--sortie',str(p),
             '--ollama-port',str(m.PORTS['ollama']),'--lmstudio-port',str(m.PORTS['lmstudio'])]
            subprocess.run(cmd,check=True,capture_output=True,timeout=30)
            self.assertEqual(len(json.loads((p/'resultat.json').read_text())),2)
            self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
    def test_one_unavailable(self):
        def f(k):
            if k=='lmstudio':raise ConnectionRefusedError
            return dict(status='OK')
        with patch.object(m,'scan',f):
            d=m.detect()
            self.assertEqual(d['ollama']['status'],'OK')
            self.assertNotEqual(d['lmstudio']['status'],'OK')
    def test_numeric_semantics(self):
        sets=[{5},set(range(5,30)),set(range(6)),set(range(6,30)),set(range(5))]
        for i,x in enumerate(sets):
            for j,y in enumerate(sets):
                self.assertEqual(m.relation(m.bounds(i,5),m.bounds(j,5)),'Y' if x<=y else 'U' if x&y else 'N')
    def test_partitions(self):
        rows=[m.case(128,p,i) for p in 'SRC' for i in range(48)]
        self.assertEqual(len(set(c['prompt'] for c in rows)),144)
        for lang in ['fr','en','ar']:
            for cat in ['certain','impossible','indetermine','absent']:
                self.assertEqual(sum(v['lang']==lang and v['kind']==cat for v in rows),12)
    def test_evidence(self):
        for bad in ['N:A','Y:B','Y:A plus']:
            self.assertEqual(m.grade(bad,'Y:A','stop')['score'],0)
        self.assertTrue(m.grade('Y:A','U:A','stop')['critical'])
        self.assertTrue(m.grade('Y:A','Y:A','length')['critical'])
    def test_identity(self):
        with patch.object(m,'api',return_value=dict(model_instance_id='changed')):
            with self.assertRaises(ValueError):m.generate(dict(engine='lmstudio',name='x'),'x',dict(limit=1))
    def test_invalid_usage(self):
        with patch.object(m,'api',return_value=dict(model='a',done=True,response='x',done_reason='stop',prompt_eval_count=0,eval_count=100)):
            with self.assertRaises(ValueError):m.generate(dict(engine='ollama',name='a'),'x',dict(limit=1))
    def test_cutoffs(self):
        ref={i:row() for i in range(48)}
        good={i:row(ms=80,cost=7) for i in ref}
        for axis in ['ms','tokens']:
            self.assertTrue(m.compare(ref,good,axis,.005)['signal'])
            for bad in [row(critical=True),row(score=0),row(ms=999,cost=999,score=50)]:
                self.assertFalse(m.compare(ref,{**good,47:bad},axis,.005)['signal'])
    def test_missing_pair(self):
        with self.assertRaises(ValueError):m.compare({},dict(a=row()),'ms',.01)
    def test_noise(self):
        self.assertEqual(m.tail(0,0),1)
        self.assertEqual(m.tail(10,0),1/1024)
    def test_floor(self):
        ref={j:row(0) for j in range(40)}
        fast={j:row(0,20) for j in ref}
        self.assertIn('floor',m.compare(ref,fast,'ms',.01)['reasons'])
    def test_paraphrases(self):
        for i in range(96):
            v=m.task_for(88,'R',i);a=m.case(88,'R',i)
            self.assertEqual(v['expected'],a['expected'])
            self.assertEqual(v['prompt']!=a['prompt'],v['shift'])
    def test_no_drift(self):
        with patch.object(m,'scan',return_value={'models':[dict(name='x',engine='ollama',digest='changed')]}):
            with self.assertRaises(ValueError):
                m.identify(dict(name='x',engine='ollama',digest='initial'))
    def test_bad_number(self):
        with self.assertRaises(ValueError):m.summary({0:row(ms=math.nan)})
if __name__=='__main__':unittest.main(verbosity=2)
