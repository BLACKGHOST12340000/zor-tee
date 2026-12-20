"""Extra service-outage scenarios on private loopback and disposable stores."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import RemoteDisconnected
from multiprocessing import get_context
from pathlib import Path
import json
import os
import sqlite3
from tempfile import TemporaryDirectory
from urllib.error import URLError

import integration as bank
from partition import relay_process, DELIVERY_ROUTES
from zor_tee import terrain_exercise_shadow as shadow

ACTOR='fictif'
NS=1_000_000_000
T0=1_800_000_000*NS


def authority(ready, terrain_db, quota_db, port, clock, stop_after=None):
    shadow.time_ns=lambda:clock.value
    if stop_after:
        class CutBetweenStores(bank.Quota):
            def reserve(self, actor, turn):
                out=super().reserve(actor,turn)
                if turn==stop_after and out=='reserved':
                    # Test-only abrupt termination after the durable reservation.
                    os._exit(75)
                return out
        bank.Quota=CutBetweenStores
    bank.app_process(ready,terrain_db,quota_db,port)


def run(path):
    ctx=get_context('spawn')
    clock=ctx.Value('q',T0)
    services=[]
    terr=path/'terrain.sqlite'
    quota_db=path/'quota.sqlite'

    def start(target,*args):
        receive,send=ctx.Pipe(False)
        p=ctx.Process(target=target,args=(send,*args))
        p.start()
        send.close()
        services.append(p)
        assert receive.poll(10),('could not start service',target)
        with closing(receive):
            port,_pid=receive.recv()
        return p,port

    def rpc(service, op, turn=None, **opts):
        req={'actor':ACTOR,**({'turn':turn} if turn else {}),**opts}
        try:
            return bank.call(service[1],'/'+op,req)
        except (RemoteDisconnected, ConnectionResetError, BrokenPipeError, URLError):
            return {'transport':'connection_lost'}

    def set_fault(service, mode, route=None):
        assert rpc(service,'_fault',kind=mode,route=route)=={'configured':True}

    def quota(app):
        n=rpc(app,'quota')
        return n['pending'],n['credited'],n['remaining']

    def row(turn):
        with closing(sqlite3.connect(terr)) as c:
            return c.execute('SELECT state,delta FROM shadow_exercise_v2 WHERE actor=? AND turn=?',(ACTOR,turn)).fetchone()

    def enrolled(app, t):
        assert rpc(app,'enrol',t)=={'accepted':True}

    def fetch_body(s,t):
        body=bank.call(s[1],'/body',{'actor':ACTOR,'turn':t},raw=True)
        assert body==bank.fixture.OK.encode()
        return body.decode('utf-8')

    try:
        delivery=start(bank.delivery_process,path/'delivery.sqlite')
        link=start(relay_process,delivery[1],DELIVERY_ROUTES)
        observations=start(relay_process,delivery[1],{'/observe'})
        a=start(authority,terr,quota_db,link[1],clock,'interstage')
        b=start(authority,terr,quota_db,link[1],clock)
        assert len({p.pid for p,_ in (delivery,link,observations,a,b)})==5

        enrolled(a,'interstage')
        assert rpc(a,'submit','interstage')=={'transport':'connection_lost'}
        a[0].join(5)
        assert a[0].exitcode==75
        assert row('interstage')==('accepted',0)
        assert quota(b)==(1,0,1)
        assert not rpc(delivery,'audit','interstage')['body_present']
        a=start(authority,terr,quota_db,link[1],clock)
        assert rpc(a,'submit','interstage')['status']=='pending'
        assert rpc(b,'recover','interstage')['delta']==0
        clock.value=T0+300*NS-1
        assert quota(a)==(1,0,1)
        clock.value=T0+300*NS
        # Expiry alone triggers no worker in this prototype.
        assert quota(b)==(1,0,1)
        out=rpc(a,'recover','interstage')
        assert (out['status'],out['quota_final'],out['delta'])==('expired','released',0),out
        assert quota(b)==(0,0,2) and row('interstage')==('expired',0)

        # Cut before queueing the payload. Quota is deliberately conservative
        # until reconciliation after expiry proves that credit cannot happen.
        turn='no-payload'
        when=T0+400*NS
        clock.value=when
        enrolled(a,turn)
        set_fault(link,'cut_before','/queue')
        out=rpc(a,'submit',turn)
        assert (out['status'],out['quota_final'],out['delta'])==('awaiting_receipt','pending',0),out
        assert not rpc(delivery,'audit',turn)['body_present']
        set_fault(link,'normal')
        clock.value=when+900*NS-1
        assert rpc(b,'recover',turn)['status']=='receipt_unconfirmed'
        assert quota(a)==(1,0,1)
        clock.value=when+900*NS
        assert quota(a)==(1,0,1)
        out=rpc(b,'recover',turn)
        assert (out['status'],out['quota_final'],out['delta'])==('closed_unconfirmed','released',0),out
        assert quota(a)==(0,0,2)

        turn='receipt-ack-lost'
        clock.value=T0+1_400*NS
        enrolled(a,turn)
        assert rpc(b,'submit',turn)['status']=='awaiting_receipt'
        value=fetch_body(delivery,turn)
        set_fault(observations,'cut_after','/observe')
        assert rpc(observations,'observe',turn,text=value)=={'transport':'connection_lost'}
        assert rpc(delivery,'audit',turn)['has_receipt']
        assert rpc(observations,'_counts')['cut_after']==1
        pools=[a,b]*8
        with ThreadPoolExecutor(max_workers=8) as pool:
            got=list(pool.map(lambda s:rpc(s,'recover',turn),pools))
        assert sorted(x['delta'] for x in got)==[0]*15+[10]
        assert quota(a)==(0,1,1)
        assert rpc(delivery,'audit',turn)['http_reads']==1

        # A later successful transfer remains valid as a transfer, not as an
        # in-window reward receipt. Record it but do not promote it.
        turn='receipt-too-late'
        when=T0+1_500*NS
        clock.value=when
        enrolled(b,turn)
        assert rpc(a,'submit',turn)['status']=='awaiting_receipt'
        clock.value=when+900*NS+1
        value=fetch_body(delivery,turn)
        assert rpc(delivery,'observe',turn,text=value)=={'status':'observed'}
        out=rpc(b,'recover',turn)
        assert (out['status'],out['quota_final'],out['delta'])==('closed_unconfirmed','released',0),out
        assert rpc(a,'recover',turn)['delta']==0
        assert quota(a)==(0,1,1)==quota(b)
        assert row(turn)==('closed_unconfirmed',0)
        assert rpc(delivery,'audit',turn)['http_reads']==1
        return {
            'topology':'two local HTTP authorities, one delivery service, two independent fault relays',
            'crash_after_quota_before_submission':'slot held, then released by offer expiry and reconciliation',
            'queue_link_cut_before_payload':'slot held, then released at receipt deadline',
            'observer_ack_lost':'stored receipt; 16 concurrent recoveries, one credit, one HTTP read',
            'receipt_arrives_after_deadline':'recorded by delivery, no credit, quota released',
            'deadline_by_itself_does_not_release_until_reconciliation':True,
            'credited_turns':1,'pending_at_end':0,
            'clock':'injected UTC time in nanoseconds; actual HTTP and real application process termination',
        }
    finally:
        for p in reversed(services):
            if p.is_alive():
                p.terminate()
            p.join(3)


if __name__=='__main__':
    with TemporaryDirectory(prefix='terrain-deep-faults-') as tmp:
        print(json.dumps(run(Path(tmp)),ensure_ascii=False,sort_keys=True))
