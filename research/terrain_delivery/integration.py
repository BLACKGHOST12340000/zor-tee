"""Loopback HTTP services and a shared test ledger; no production connection."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import importlib.util
import json
from multiprocessing import get_context
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event, Thread
from urllib.error import HTTPError
from urllib.request import urlopen, Request

from quota import Quota
from quota_reconcile import Sweep
from zor_tee.terrain_exercise_shadow import DeliveryReceipt

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('fixed_review', ROOT/'tests/test_terrain_exercise_shadow.py')
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
CAP = 2
KNOWN_TERMINAL = {'revoked','expired','closed_unconfirmed','delivery_mismatch','not_credited'}


def call(port, path, data=None, *, raw=False):
    req = Request(f'http://127.0.0.1:{port}{path}',
                  data=json.dumps(data,ensure_ascii=False).encode() if data is not None else None,
                  headers={'Content-Type':'application/json'})
    try:
        with urlopen(req, timeout=15) as r:
            b=r.read()
            return b if raw else json.loads(b)
    except HTTPError as e:
        return {'http_status':e.code}


class Base(BaseHTTPRequestHandler):
    def log_message(self,*_):
        pass

    def output(self, data, status=200, raw=False, content_type=None):
        b=data if raw else json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',content_type or ('text/plain; charset=utf-8' if raw else 'application/json; charset=utf-8'))
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)
        self.wfile.flush()

    def payload(self):
        size=int(self.headers.get('Content-Length','0'))
        if not 0<size<=65_536:
            return None
        return json.loads(self.rfile.read(size))


def serve(ready, handler):
    with HTTPServer(('127.0.0.1',0),handler) as server:
        ready.send((server.server_port,os.getpid()))
        ready.close()
        server.serve_forever()


def delivery_process(ready, db):
    with closing(sqlite3.connect(db)) as c, c:
        c.execute('''CREATE TABLE IF NOT EXISTS delivery
            (turn TEXT PRIMARY KEY, actor TEXT NOT NULL, body BLOB NOT NULL,
             http_reads INTEGER NOT NULL DEFAULT 0, receipt_hash TEXT)''')

    class Delivery(Base):
        def do_GET(self):
            if self.path!='/viewer':
                return self.output({},404)
            sample=b'<!doctype html><meta charset=utf-8><title>Terrain: livraison locale</title><pre id="answer"></pre>'
            return self.output(sample,raw=True,content_type='text/html; charset=utf-8')

        def do_POST(self):
            p=self.payload()
            if not p or self.path not in {'/queue','/observe','/receipt','/audit','/body'}:
                return self.output({},404)
            turn,actor=p['turn'],p['actor']
            if self.path=='/body':
                with closing(sqlite3.connect(db)) as c:
                    row=c.execute('SELECT body FROM delivery WHERE turn=? AND actor=?',(turn,actor)).fetchone()
                if row is None:
                    return self.output({},404)
                self.output(row[0],raw=True)
                # Record only completed transport writes; a separate trusted
                # HTTP consumer still has to confirm the exact received bytes.
                with closing(sqlite3.connect(db)) as c, c:
                    c.execute('UPDATE delivery SET http_reads=http_reads+1 WHERE turn=? AND actor=?',(turn,actor))
                return
            with closing(sqlite3.connect(db)) as c, c:
                if self.path in {'/queue','/observe'}:
                    c.execute('BEGIN IMMEDIATE')
                row=c.execute('SELECT body,http_reads,receipt_hash FROM delivery WHERE turn=? AND actor=?',(turn,actor)).fetchone()
                if self.path=='/queue':
                    if row is not None:
                        return self.output({'status':'already_queued'})
                    c.execute('INSERT INTO delivery(turn,actor,body) VALUES(?,?,?)',
                              (turn,actor,p['text'].encode('utf-8')))
                    result={'status':'queued'}
                elif self.path=='/observe':
                    if not row or row[1]<1 or row[0]!=p['text'].encode('utf-8'):
                        return self.output({'status':'not_confirmed'})
                    digest=sha256(row[0]).hexdigest()
                    c.execute('UPDATE delivery SET receipt_hash=? WHERE turn=? AND actor=?',(digest,turn,actor))
                    result={'status':'observed'}
                elif self.path=='/receipt':
                    if not row or row[2] is None:
                        return self.output({'receipt':None})
                    result={'receipt':{'turn':turn,'actor':actor,'final_hash':row[2]}}
                else:
                    result={'body_present':bool(row),'http_reads':row[1] if row else 0,'has_receipt':bool(row and row[2])}
            return self.output(result)

    serve(ready,Delivery)


def app_process(ready, terrain_db, quota_db, delivery, reconcile_interval=None):
    q=Quota(quota_db,cap=CAP)
    def read_receipt(key):
        data=call(delivery,'/receipt',{'turn':key.turn,'actor':key.actor}).get('receipt')
        if not data:
            return None
        return DeliveryReceipt(**data)
    h=fixture.host(terrain_db,receipt_lookup=read_receipt)

    def row(actor,turn):
        with closing(sqlite3.connect(terrain_db)) as c:
            return c.execute('SELECT state,delta FROM shadow_exercise_v2 WHERE turn=? AND actor=?',(turn,actor)).fetchone()

    def sync_quota(actor,turn):
        state=row(actor,turn)
        if state and (state[1]==10 or state[0] in KNOWN_TERMINAL):
            return q.finish(actor,turn,state[1]==10)
        return 'pending'

    class App(Base):
        def do_POST(self):
            p=self.payload()
            if not p:
                return self.output({},400)
            actor=p['actor']
            if self.path=='/quota':
                return self.output(q.snapshot(actor))
            turn=p['turn']
            if self.path=='/enrol':
                # This loopback fixture is a trusted host UI event, not a
                # production authentication or global consent implementation.
                return self.output({'accepted': h.offer(turn,actor,fixture.SID) and h.accept(turn,actor)})
            if self.path=='/submit':
                selected=row(actor,turn)
                if not selected or selected[0]!='accepted':
                    return self.output({'status':'not_accepted'})
                slot=q.reserve(actor,turn)
                if slot!='reserved':
                    return self.output({'status':slot})
                draft={'faithful':fixture.OK,'correctable':fixture.FALSE,'unverified':'Brouillon de test non vérifié.'}[p.get('variant','faithful')]
                def queue(final):
                    result=call(delivery,'/queue',{'turn':turn,'actor':actor,'text':final})
                    assert result['status']=='queued'
                    return None  # queued HTTP payload is not receipt
                out=h.submit(turn,actor,fixture.FR,draft,queue)
                return self.output({**asdict(out),'quota_final':sync_quota(actor,turn)})
            if self.path=='/recover':
                out=h.recover(turn,actor)
                # An intentional crash-boundary witness: award persisted, no
                # quota finalization yet, caller can restart the application.
                if p.get('interrupt_accounting') and out.delta==10:
                    return self.output({**asdict(out),'quota_final':'interrupted_after_credit'})
                return self.output({**asdict(out),'quota_final':sync_quota(actor,turn)})
            if self.path=='/revoke':
                revoked=h.revoke(turn,actor)
                return self.output({'revoked':revoked,'quota_final':sync_quota(actor,turn)})
            return self.output({},404)

    if reconcile_interval is None:
        return serve(ready,App)

    # Bench only. A dedicated review instance cannot retrieve receipts or send.
    stop=Event()
    reaper=Sweep(q,fixture.host(terrain_db))
    thread=Thread(target=reaper.serve,args=(stop,),kwargs={'interval_s':reconcile_interval},daemon=True)
    thread.start()
    try:
        serve(ready,App)
    finally:
        stop.set()
        thread.join(2)


def run(directory):
    ctx=get_context('spawn')
    processes=[]
    delivered_db=directory/'delivered.sqlite'
    terrain_db=directory/'terrain.sqlite'
    quota_db=directory/'quota.sqlite'
    def start(target,*args):
        a,b=ctx.Pipe(duplex=False)
        process=ctx.Process(target=target,args=(b,*args))
        process.start()
        b.close()
        processes.append(process)
        assert a.poll(12),'service did not start'
        port,pid=a.recv(); a.close()
        return (process,port,pid)

    def stop(service):
        service[0].terminate()
        service[0].join(5)
        assert not service[0].is_alive()

    try:
        ds=start(delivery_process,delivered_db)
        one=start(app_process,terrain_db,quota_db,ds[1])
        two=start(app_process,terrain_db,quota_db,ds[1])
        assert len({ds[2],one[2],two[2]})==3
        reports={}
        def req(s,op,t=None,a='alice',**extra):
            return call(s[1],'/'+op,{'actor':a,**({'turn':t} if t else {}),**extra})
        def enroll(s,t,a='alice'):
            assert req(s,'enrol',t,a)['accepted']
        def submit(s,t,a='alice',v='faithful'):
            return req(s,'submit',t,a,variant=v)
        def audit(d,t,a='alice'):
            return req(d,'audit',t,a)
        def body(d,t,a='alice'):
            return call(d[1],'/body',{'turn':t,'actor':a},raw=True)
        def browser_body(d,t,a='alice'):
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=os.environ['TERRAIN_CHROMIUM'],args=['--no-sandbox'])
                page=browser.new_page()
                page.goto(f'http://127.0.0.1:{d[1]}/viewer')
                octets=page.evaluate('''async(p)=>{
                    const res=await fetch('/body',{method:'POST',
                        headers:{'Content-Type':'application/json'},body:JSON.stringify(p)});
                    if(!res.ok) throw Error('delivery failed');
                    const bytes=new Uint8Array(await res.arrayBuffer());
                    document.querySelector('#answer').textContent=new TextDecoder().decode(bytes);
                    return Array.from(bytes);
                }''',{'turn':t,'actor':a})
                raw=bytes(octets)
                assert page.locator('#answer').text_content().encode('utf-8')==raw
                browser.close()
                return raw
        def observe(d,t,text,a='alice'):
            return req(d,'observe',t,a,text=text)
        def recover(s,t,a='alice',**kwargs):
            return req(s,'recover',t,a,**kwargs)
        def quota(s,a='alice'):
            return req(s,'quota',a=a)
        def ledger(actor):
            with closing(sqlite3.connect(terrain_db)) as c:
                return c.execute('SELECT count(*),coalesce(sum(delta),0) FROM shadow_exercise_v2 WHERE actor=? AND delta>0',(actor,)).fetchone()

        enroll(one,'corrected')
        candidate=submit(one,'corrected',v='correctable')
        assert (candidate['action'],candidate['delta'])==('corrected',0)
        assert audit(ds,'corrected')=={'body_present':True,'http_reads':0,'has_receipt':False}
        assert recover(two,'corrected')['delta']==0
        assert quota(two)['pending']==1
        browser_enabled=bool(os.environ.get('TERRAIN_CHROMIUM'))
        text=(browser_body if browser_enabled else body)(ds,'corrected')
        assert text==fixture.OK.encode() and text!=fixture.FALSE.encode()
        assert not audit(ds,'corrected')['has_receipt']
        assert recover(two,'corrected')['delta']==0
        assert observe(ds,'corrected',text.decode())['status']=='observed'
        assert audit(ds,'corrected')['http_reads']==1
        stop(ds)
        during_outage=recover(two,'corrected')
        assert during_outage['delta']==0 and during_outage['quota_final']=='pending'
        assert quota(one)['pending']==1 and ledger('alice')==(0,0)
        reports['delivery_service_unavailable_pending_not_released']=True
        stop(one)
        stop(two)
        ds=start(delivery_process,delivered_db)
        one=start(app_process,terrain_db,quota_db,ds[1])
        two=start(app_process,terrain_db,quota_db,ds[1])
        assert audit(ds,'corrected')['has_receipt']
        x=recover(two,'corrected',interrupt_accounting=True)
        assert (x['status'],x['delta'],x['quota_final'])==('recovered_credit',10,'interrupted_after_credit')
        assert quota(one)['pending']==1 and ledger('alice')==(1,10)
        stop(two)
        two=start(app_process,terrain_db,quota_db,ds[1])
        assert recover(two,'corrected')['delta']==0
        assert quota(one)['credited']==1 and quota(two)['pending']==0
        assert audit(ds,'corrected')['http_reads']==1
        reports['receipt_after_http_and_restart']={'render':'exact HTTP and Chromium DOM' if browser_enabled else 'exact HTTP bytes, not DOM','http_reads':1,'simulated_credits':1}
        reports['interrupted_accounting_reconciled_without_second_credit']=True

        enroll(one,'unknown')
        n=submit(two,'unknown',v='unverified')
        assert (n['action'],n['delta'],n['quota_final'])==('withheld',0,'released'),n
        fallback=body(ds,'unknown')
        assert 'Je ne peux pas confirmer' in fallback.decode()
        assert fixture.OK.encode()!=fallback
        assert quota(one)['remaining']==1
        reports['documentary_refusal_releases_slot']=True

        work=[(one if i%2==0 else two,f'parallel-{i}') for i in range(12)]
        for s,t in work:
            enroll(s,t)
        with ThreadPoolExecutor(max_workers=12) as pool:
            res=list(pool.map(lambda args:submit(*args),work))
        issued=[t for (_s,t),r in zip(work,res) if r['status']=='awaiting_receipt']
        assert len(issued)==1 and sum(r['status']=='denied_quota' for r in res)==11,res
        turn=issued[0]
        assert quota(one)['pending']==1 and quota(two)['remaining']==0
        txt=body(ds,turn)
        assert txt==fixture.OK.encode()
        assert observe(ds,turn,txt.decode())['status']=='observed'
        with ThreadPoolExecutor(max_workers=12) as pool:
            events=list(pool.map(lambda i:recover(one if i%2==0 else two,turn),range(12)))
        assert sum(r['delta'] for r in events)==10,events
        assert ledger('alice')==(2,20) and quota(one)['credited']==2 and quota(two)['pending']==0
        assert audit(ds,turn)['http_reads']==1
        reports['shared_race']={'offers':12,'admitted':1,'quota_denials':11,'recover_attempts':12,'new_credits':1,'actor_total':2}

        enroll(two,'independent','bob')
        assert submit(two,'independent','bob')['status']=='awaiting_receipt'
        assert quota(one,'bob')['used']==1 and quota(two)['used']==2
        assert recover(one,'independent','bob')['delta']==0
        assert req(one,'revoke','independent','bob')['quota_final']=='released'
        assert quota(two,'bob')['used']==0 and ledger('bob')==(0,0)
        assert quota(one)['credited']==2
        reports['separate_profile_and_revoked_reservation']=True
        reports['service_topology']='2 HTTP app processes + 1 separate delivery HTTP process, one machine'
        return reports
    finally:
        for process in processes:
            if process.is_alive():
                process.terminate()
            process.join(5)


if __name__=='__main__':
    with TemporaryDirectory(prefix='terrain-transport-local-') as folder:
        print(json.dumps(run(Path(folder)),ensure_ascii=False,sort_keys=True))
