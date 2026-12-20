"""Private loopback transport faults for the Terrain test bench, not production."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import RemoteDisconnected
from multiprocessing import get_context
from pathlib import Path
import json
import socket
import sqlite3
from tempfile import TemporaryDirectory
from urllib.error import URLError

from integration import Base, call, serve, delivery_process, app_process, fixture

APP_ROUTES={'/enrol','/submit','/recover','/revoke','/quota'}
DELIVERY_ROUTES={'/queue','/receipt'}
MODES={'normal','cut_before','cut_after'}


def relay_process(ready, upstream, allowed):
    mode=dict(kind='normal',route=None)
    telemetry=dict(forwarded=0,cut_before=0,cut_after=0)

    class Relay(Base):
        def disconnect(self):
            self.close_connection=True
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        def do_POST(self):
            p=self.payload()
            if not p:
                return self.output({},400)
            if self.path=='/_fault':
                if p['kind'] not in MODES or (p.get('route') is not None and p['route'] not in allowed):
                    return self.output({},400)
                mode.update(kind=p['kind'],route=p.get('route'))
                return self.output({'configured':True})
            if self.path=='/_counts':
                return self.output(dict(telemetry))
            if self.path not in allowed:
                return self.output({},404)
            fault=mode['kind'] if mode['route'] in (None,self.path) else 'normal'
            if fault=='cut_before':
                telemetry['cut_before']+=1
                return self.disconnect()
            result=call(upstream,self.path,p)
            telemetry['forwarded']+=1
            if fault=='cut_after':
                telemetry['cut_after']+=1
                return self.disconnect()
            return self.output(result)

    serve(ready,Relay)


def run(directory):
    ctx=get_context('spawn')
    processes=[]
    def start(target,*args):
        rx,tx=ctx.Pipe(duplex=False)
        p=ctx.Process(target=target,args=(tx,*args))
        p.start()
        tx.close()
        processes.append(p)
        assert rx.poll(10),'test process did not start'
        port,pid=rx.recv()
        rx.close()
        return port,pid

    def rpc(s,op,t=None,**kw):
        args={'actor':'actor-network-test',**({'turn':t} if t else {}),**kw}
        try:
            return call(s[0],'/'+op,args)
        except (RemoteDisconnected, ConnectionResetError, BrokenPipeError, URLError):
            return {'transport':'connection_lost'}

    def fault(s,mode,route=None):
        assert rpc(s,'_fault',kind=mode,route=route)=={'configured':True}

    terrain_db=directory/'terrain.sqlite'
    try:
        delivery=start(delivery_process,directory/'delivery.sqlite')
        link=start(relay_process,delivery[0],DELIVERY_ROUTES)
        authority=start(app_process,terrain_db,directory/'quota.sqlite',link[0])
        a=start(relay_process,authority[0],APP_ROUTES)
        b=start(relay_process,authority[0],APP_ROUTES)
        assert len({x[1] for x in (a,b,authority,delivery,link)})==5

        def quota():
            out=rpc(authority,'quota')
            return (out['pending'],out['credited'],out['remaining'])
        def credit_rows():
            with closing(sqlite3.connect(terrain_db)) as c:
                return c.execute("SELECT turn,delta FROM shadow_exercise_v2 WHERE delta>0 ORDER BY turn").fetchall()
        def receive(t,want):
            body=call(delivery[0],'/body',{'actor':'actor-network-test','turn':t},raw=True)
            assert body==want.encode()
            assert rpc(delivery,'observe',t,text=body.decode())=={'status':'observed'}
            assert rpc(delivery,'audit',t)['http_reads']==1

        for t in ('delayed','blocked','held'):
            assert rpc(a,'enrol',t)=={'accepted':True}
        fault(link,'cut_after','/queue')
        queued=rpc(a,'submit','delayed',variant='correctable')
        assert queued['status']=='awaiting_receipt' and queued['delta']==0
        assert quota()==(1,0,1)
        assert rpc(link,'_counts')['cut_after']==1
        assert rpc(delivery,'audit','delayed')=={'body_present':True,'http_reads':0,'has_receipt':False}
        fault(link,'normal')

        fault(a,'cut_before')
        assert rpc(a,'submit','blocked')=={'transport':'connection_lost'}
        assert rpc(a,'recover','delayed')=={'transport':'connection_lost'}
        assert rpc(delivery,'audit','blocked')['body_present'] is False
        assert quota()==(1,0,1)
        assert rpc(b,'recover','delayed')['delta']==0
        assert credit_rows()==[]
        assert rpc(a,'_counts')['cut_before']==2

        receive('delayed',fixture.OK)
        fault(link,'cut_before','/receipt')
        assert rpc(b,'recover','delayed')['status']=='receipt_unconfirmed'
        assert rpc(link,'_counts')['cut_before']==1
        assert quota()==(1,0,1) and credit_rows()==[]
        fault(link,'normal')

        fault(b,'cut_after','/recover')
        assert rpc(b,'recover','delayed')=={'transport':'connection_lost'}
        assert rpc(b,'_counts')['cut_after']==1
        assert quota()==(0,1,1)
        assert credit_rows()==[('delayed',10)]
        fault(b,'normal')
        fault(a,'normal')
        for x in (a,b):
            r=rpc(x,'recover','delayed')
            assert (r['status'],r['delta'])==('already_finalized',0)
        assert rpc(delivery,'audit','delayed')['http_reads']==1

        # Lose the acknowledgement of a *reservation*, not the reservation.
        fault(a,'cut_after','/submit')
        assert rpc(a,'submit','held')=={'transport':'connection_lost'}
        assert rpc(a,'_counts')['cut_after']==1 and quota()==(1,1,0)
        assert rpc(b,'submit','blocked')['status']=='denied_quota'
        assert rpc(delivery,'audit','blocked')['body_present'] is False
        assert rpc(b,'recover','held')['delta']==0
        fault(a,'normal')
        receive('held',fixture.OK)
        work=[a,b]*8
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda s:rpc(s,'recover','held'),work))
        assert sum(x['delta'] for x in results)==10
        assert quota()==(0,2,0)
        assert credit_rows()==[('delayed',10),('held',10)]
        assert rpc(delivery,'audit','held')['http_reads']==1

        # Both frontends fail closed when neither path can reach the authority.
        assert rpc(b,'enrol','both-cut')=={'accepted':True}
        fault(a,'cut_before')
        fault(b,'cut_before')
        assert all(rpc(x,'submit','both-cut')=={'transport':'connection_lost'} for x in (a,b))
        assert quota()==(0,2,0)
        assert rpc(delivery,'audit','both-cut')['body_present'] is False
        return {
            'topology':'one machine: two stateless HTTP frontends, one authority with local storage, delivery and link relay',
            'front_cut_before_forwarding_no_slot':True,
            'queue_reply_lost_and_no_false_receipt':True,
            'receipt_link_cut_keeps_reservation':True,
            'lost_recovery_reply_no_extra_credit_or_delivery':True,
            'lost_reservation_reply_counts_against_shared_cap':True,
            'concurrent_recovery_calls':len(results),'new_credit_events':sum(r['delta']==10 for r in results),
            'both_fronts_cut_no_new_slot':True,
            'credited_turns':len(credit_rows()),'http_reads_per_credited_turn':1,
        }
    finally:
        for p in reversed(processes):
            if p.is_alive():
                p.terminate()
            p.join(3)


if __name__=='__main__':
    with TemporaryDirectory(prefix='terrain-network-lab-') as tmp:
        print(json.dumps(run(Path(tmp)),ensure_ascii=False,sort_keys=True))
