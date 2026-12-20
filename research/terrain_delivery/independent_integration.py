"""Independent loopback Terrain coverage of delayed and interrupted delivery."""
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from integration import app_process, delivery_process, call, fixture

def run(path):
 ctx=get_context('spawn')
 db=tuple(path/n for n in ('receipt.sqlite','terrain.sqlite','quota.sqlite'))
 processes=[]
 def start(f,*args):
  r,w=ctx.Pipe(False)
  p=ctx.Process(target=f,args=(w,*args)); p.start(); w.close()
  processes.append(p); assert r.poll(10)
  port,pid=r.recv(); r.close()
  return p,port,pid
 def stop(s):
  s[0].terminate();s[0].join(5);assert not s[0].is_alive()
 def req(s,name,t=None,a='alice',**kw):
  return call(s[1],'/'+name,{'actor':a,**({'turn':t} if t else {}),**kw})
 def body(s,t,a='alice'):
  return call(s[1],'/body',{'actor':a,'turn':t},raw=True)
 fd=start(delivery_process,db[0])
 a=start(app_process,db[1],db[2],fd[1])
 b=start(app_process,db[1],db[2],fd[1])
 results={}
 try:
  for t in ('absent','delayed','new1','new2','new3'):
   assert req(a,'enrol',t)['accepted']
  assert req(a,'submit','absent')['status']=='awaiting_receipt'
  assert req(b,'submit','delayed',variant='correctable')['status']=='awaiting_receipt'
  assert req(a,'quota')['pending']==req(b,'quota')['pending']==2
  # For confirmed ordinary transport mishaps use mismatched text and then
  # observed original bytes; absent transport send cannot create proof.
  assert req(fd,'audit','absent')=={'body_present':True,'http_reads':0,'has_receipt':False}
  assert req(a,'recover','absent')['delta']==0
  received=body(fd,'delayed')
  assert received==fixture.OK.encode('utf-8')
  assert req(fd,'observe','delayed',text=received[:-1].decode())['status']=='not_confirmed'
  assert req(b,'recover','delayed')['delta']==0
  assert req(fd,'audit','delayed')['has_receipt'] is False
  # Delivery service stopped before pending receipt; no auto-credit/free slot.
  stop(fd); fd=start(delivery_process,db[0])
  stop(a); a=start(app_process,db[1],db[2],fd[1])
  stop(b); b=start(app_process,db[1],db[2],fd[1])
  assert req(a,'recover','delayed')['delta']==0
  assert req(fd,'audit','delayed')=={'body_present':True,'http_reads':1,'has_receipt':False}
  assert req(a,'quota')['pending']==2
  assert req(b,'submit','new1')['status']=='denied_quota'
  assert req(fd,'observe','delayed',text=received.decode())['status']=='observed'
  with ThreadPoolExecutor(6) as ex:
   recovered=list(ex.map(lambda i:req(a if i%2 else b,'recover','delayed'),range(16)))
  assert sum(x['delta'] for x in recovered)==10
  assert req(fd,'audit','delayed')['http_reads']==1
  assert req(a,'quota')['credited']==1 and req(b,'quota')['pending']==1
  results['late_receipt_restart_and_wrong_bytes']=True
  results['recovery_calls']=16
  # Revocation frees the other occupied slot without inventing a receipt.
  assert req(a,'revoke','absent')['quota_final']=='released'
  assert req(a,'quota')['remaining']==1
  assert req(b,'recover','absent')['delta']==0
  assert req(b,'quota')['credited']==1
  # Pending slot granted to another exercise, even after restart.
  with ThreadPoolExecutor(2) as ex:
   outs=list(ex.map(lambda k:req(k[0],'submit',k[1]),[(a,'new2'),(b,'new3')]))
  assert sorted(x['status'] for x in outs)==['awaiting_receipt','denied_quota'],outs
  assert req(a,'quota')['remaining']==req(b,'quota')['remaining']==0
  results['revocation_releases_pending_without_refunding_confirmed']=True
  assert req(a,'quota',a='separate')['used']==0
  assert req(a,'enrol','separate-test',a='separate')['accepted']
  assert req(b,'submit','separate-test',a='separate')['status']=='awaiting_receipt'
  assert req(a,'quota',a='separate')['used']==1 and req(b,'quota')['used']==2
  results['distinct_profile']=True
  return results
 finally:
  for p in processes:
   if p.is_alive():p.terminate()
   p.join(5)
if __name__=='__main__':
 with TemporaryDirectory(prefix='independent-terrain-http-') as p:
  print(json.dumps(run(Path(p)),sort_keys=True))
