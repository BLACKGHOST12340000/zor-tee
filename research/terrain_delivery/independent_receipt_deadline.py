"""Local Terrain V2 receipt deadline with two independent HTTP authorities."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json, os, sqlite3
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

import integration as I
from zor_tee import terrain_exercise_shadow as M

NS=10**9
T=1_800_000_000*NS
WINDOW=900*NS

def set_clock(path,value):
 tmp=path.with_suffix('.tmp')
 tmp.write_text(str(value),encoding='ascii')
 os.replace(tmp,path)

def timed_app(ready,terrain,quota,delivery,clock,held=None,release=None):
 M.time_ns=lambda:int(clock.read_text(encoding='ascii'))
 if held is not None:
  original=I.call
  def receive(port,route,data=None,**options):
   result=original(port,route,data,**options)
   if route=='/receipt' and data and data['turn']=='inflight' and result.get('receipt'):
    held.set()
    assert release.wait(10), 'test did not advance its simulated clock'
   return result
  I.call=receive
 I.app_process(ready,terrain,quota,delivery)

def run(dir):
 ctx=get_context('spawn')
 paths=[dir/n for n in ('deliveries.sqlite','terrain.sqlite','quota.sqlite','time.ns')]
 delivery_db,terrain_db,quota_db,clock=paths
 apps=[]; entered=ctx.Event(); release=ctx.Event()
 set_clock(clock,T)
 def start(f,*args):
  r,w=ctx.Pipe(False)
  p=ctx.Process(target=f,args=(w,*args));p.start();w.close()
  apps.append(p);assert r.poll(10),'loopback service did not start'
  port,pid=r.recv();r.close()
  return port,pid
 def req(s,op,actor,turn=None,**kw):
  return I.call(s[0],'/'+op,{'actor':actor,**({'turn':turn} if turn else {}),**kw})
 def count(actor):
  with closing(sqlite3.connect(terrain_db)) as c:
   return c.execute('SELECT count(*),sum(delta) FROM shadow_exercise_v2 WHERE actor=?',(actor,)).fetchone()
 def observe(s,actor,turn):
  text=I.call(s[0],'/body',{'actor':actor,'turn':turn},raw=True)
  assert text==I.fixture.OK.encode()
  assert req(s,'observe',actor,turn,text=text.decode())['status']=='observed'
 def prepared(app,actor,turn):
  assert req(app,'enrol',actor,turn)['accepted']
  r=req(app,'submit',actor,turn,variant='correctable')
  assert (r['status'],r['action'],r['review_status'],r['delta'])==('awaiting_receipt','corrected','suggestion_reviewed',0),r
  assert req(app,'quota',actor)['pending']==1
  assert req(d,'audit',actor,turn)=={'body_present':True,'http_reads':0,'has_receipt':False}

 try:
  d=start(I.delivery_process,delivery_db)
  a=start(timed_app,terrain_db,quota_db,d[0],clock,entered,release)
  b=start(timed_app,terrain_db,quota_db,d[0],clock)
  assert len({d[1],a[1],b[1]})==3
  results={}
  cases=[
   ('before',WINDOW-1,WINDOW-1,10),
   ('exact',WINDOW,WINDOW,0),
   ('after',WINDOW+1,WINDOW+1,0),
   ('early_receipt_late_apply',WINDOW-1,WINDOW,0),
  ]
  for i,(tag,observe_at,recover_at,want) in enumerate(cases):
   start_at=T+i*3600*NS
   actor=f'profile-{tag}';turn=f'turn-{tag}'
   set_clock(clock,start_at)
   prepared(a,actor,turn)
   assert req(b,'recover',actor,turn)['status']=='receipt_unconfirmed'
   set_clock(clock,start_at+observe_at); observe(d,actor,turn)
   set_clock(clock,start_at+recover_at)
   with ThreadPoolExecutor(8) as pool:
    attempts=list(pool.map(lambda j:req(a if j%2 else b,'recover',actor,turn),range(12)))
   assert sum(x['delta'] for x in attempts)==want,(tag,attempts)
   assert all(x['delta'] in (0,10) for x in attempts)
   assert req(d,'audit',actor,turn)=={'body_present':True,'http_reads':1,'has_receipt':True}
   quota=req(a,'quota',actor)
   assert quota==req(b,'quota',actor)
   assert (quota['credited'],quota['pending'],quota['released'])==((1,0,0) if want else (0,0,1)),quota
   assert count(actor)==(1,want)
   # Moving backwards after applying the policy cannot revive or double-credit.
   set_clock(clock,start_at+WINDOW-1)
   assert req(b,'recover',actor,turn)['delta']==0
   results[tag]={'credit':want,'recover_calls':12,'http_reads':1,'quota_state':'credited' if want else 'released'}

  start_at=T+5*3600*NS;actor='profile-inflight';turn='inflight'
  set_clock(clock,start_at);prepared(a,actor,turn)
  set_clock(clock,start_at+WINDOW-1);observe(d,actor,turn)
  with ThreadPoolExecutor(2) as ex:
   pending=ex.submit(req,a,'recover',actor,turn)
   try:
    assert entered.wait(5),'source1 did not confirm its HTTP lookup'
    set_clock(clock,start_at+WINDOW)
    later=req(b,'recover',actor,turn)
    assert (later['status'],later['delta'])==('closed_unconfirmed',0),later
   finally:
    release.set()
   early=pending.result(10)
  assert early['delta']==0 and early['status']=='not_finalized',early
  assert count(actor)==(1,0)
  assert req(a,'quota',actor)['released']==1
  assert req(d,'audit',actor,turn)['http_reads']==1
  results['http_lookup_crosses_deadline']={'source1':early['status'],'source2':later['status'],'credit':0,'recovery_reads_of_payload':0}
  return results
 finally:
  release.set()
  for p in apps:
   if p.is_alive(): p.terminate()
   p.join(5)

if __name__=='__main__':
 with TemporaryDirectory(prefix='terrain-two-authorities-deadline-') as p:
  print(json.dumps(run(Path(p)),ensure_ascii=False,sort_keys=True))
