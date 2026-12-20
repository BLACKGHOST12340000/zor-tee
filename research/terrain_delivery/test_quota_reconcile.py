"""Isolated integration tests for the opt-in periodic reconciler."""
from contextlib import closing
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import json
import sqlite3

import integration as bank
from quota import Quota
from quota_reconcile import Sweep
from zor_tee import terrain_exercise_shadow as shadow

NS=10**9
BASE=1_800_000_000*NS


def warm_app(ready, db, qdb, delivery, clock, interval):
    shadow.time_ns=lambda:clock.value
    bank.app_process(ready,db,qdb,delivery,interval)


def await_value(check, wanted):
    end=monotonic()+8
    while monotonic()<end:
        last=check()
        if last==wanted:
            return
        sleep(.02)
    raise AssertionError((last,wanted))


def run(folder):
    ctx=get_context('spawn')
    clock=ctx.Value('q',BASE)
    services=[]
    db=folder/'terrain.db'
    qb=folder/'quota.db'
    def start(target,*args):
        r,w=ctx.Pipe(False)
        p=ctx.Process(target=target,args=(w,*args))
        p.start()
        w.close()
        services.append(p)
        assert r.poll(10)
        with closing(r):
            port,_=r.recv()
        return p,port

    def stop(app):
        app[0].terminate()
        app[0].join(4)
        assert not app[0].is_alive()

    def rpc(s,which,actor,turn=None,**more):
        return bank.call(s[1],'/'+which,{'actor':actor,**({'turn':turn} if turn else {}),**more})

    def used(actor):
        q=Quota(qb).snapshot(actor)
        return q['pending'],q['credited'],q['released']

    def ledger():
        with closing(sqlite3.connect(db)) as c:
            return c.execute('SELECT turn,state,delta FROM shadow_exercise_v2 ORDER BY turn').fetchall()

    try:
        delivery=start(bank.delivery_process,folder/'delivery.db')
        hot=start(warm_app,db,qb,delivery[1],clock,.03)
        peer=start(warm_app,db,qb,delivery[1],clock,.03)
        assert len({delivery[0].pid,hot[0].pid,peer[0].pid})==3
        q=Quota(qb)
        assert rpc(hot,'enrol','profile-offer','offer-expiry')['accepted']
        assert q.reserve('profile-offer','offer-expiry')=='reserved'
        assert q.reserve('profile-unknown','missing-authority')=='reserved'
        assert rpc(peer,'enrol','profile-delivery','queued-expiry')['accepted']
        assert rpc(hot,'submit','profile-delivery','queued-expiry')['status']=='awaiting_receipt'
        assert used('profile-delivery')==(1,0,0)

        clock.value=BASE+300*NS-1
        assert used('profile-offer')==(1,0,0)
        clock.value=BASE+300*NS
        await_value(lambda:used('profile-offer'),(0,0,1))
        assert ledger()==[('offer-expiry','expired',0),('queued-expiry','awaiting_receipt',0)]
        assert rpc(delivery,'audit','profile-offer','offer-expiry')['body_present'] is False

        # Neither replica runs when the second deadline elapses.
        stop(hot)
        stop(peer)
        clock.value=BASE+900*NS
        assert used('profile-delivery')==(1,0,0)
        hot=start(warm_app,db,qb,delivery[1],clock,.03)
        peer=start(warm_app,db,qb,delivery[1],clock,.03)
        await_value(lambda:used('profile-delivery'),(0,0,1))
        assert ledger()==[('offer-expiry','expired',0),('queued-expiry','closed_unconfirmed',0)]
        assert rpc(delivery,'audit','profile-delivery','queued-expiry')['http_reads']==0
        assert used('profile-unknown')==(1,0,0)

        # The sweeper should repair a committed simulated credit in quota,
        # never refund it, and never treat a receipt as permission to auto-award.
        actor='profile-paid'; turn='accounting-gap'
        assert rpc(hot,'enrol',actor,turn)['accepted']
        assert rpc(peer,'submit',actor,turn)['status']=='awaiting_receipt'
        text=bank.call(delivery[1],'/body',{'actor':actor,'turn':turn},raw=True)
        assert text==bank.fixture.OK.encode()
        assert rpc(delivery,'observe',actor,turn,text=text.decode())=={'status':'observed'}
        # Run a local sweep eagerly with no receipt provider, to prove that
        # even a receipt already recorded by delivery does not trigger credit.
        original=shadow.time_ns
        shadow.time_ns=lambda:clock.value
        try:
            Sweep(q,bank.fixture.host(db)).scan()
        finally:
            shadow.time_ns=original
        assert used(actor)==(1,0,0)
        assert ('accounting-gap','awaiting_receipt',0) in ledger()
        recovered=rpc(peer,'recover',actor,turn,interrupt_accounting=True)
        assert (recovered['status'],recovered['delta'])==('recovered_credit',10)
        await_value(lambda:used(actor),(0,1,0))
        assert rpc(hot,'recover',actor,turn)['delta']==0
        assert rpc(delivery,'audit',actor,turn)['http_reads']==1
        assert sum(row[2] for row in ledger())==10
        assert used('profile-unknown')==(1,0,0)

        return {
            'automatic_two_replicas':True,
            'offer_deadline_auto_released_without_recovery_request':True,
            'queue_deadline_auto_released_after_service_restart':True,
            'unknown_authoritative_record_stays_reserved':True,
            'sweeper_does_not_award_from_receipt':True,
            'already_committed_simulated_credit_reconciled_no_refund':True,
            'http_body_reads_on_rewarded_turn':1,
        }
    finally:
        for service in reversed(services):
            if service.is_alive():
                service.terminate()
            service.join(4)


def test_pages():
    with TemporaryDirectory() as tmp:
        d=Path(tmp)
        q=Quota(d/'q.db')
        h=bank.fixture.host(d/'t.db',offer_ttl_s=1)
        before=shadow.time_ns
        now=[BASE]
        shadow.time_ns=lambda:now[0]
        try:
            assert q.reserve('a','a-ambiguous')=='reserved'
            assert h.offer('z-expired','b',bank.fixture.SID)
            assert q.reserve('b','z-expired')=='reserved'
            now[0]+=NS
            w=Sweep(q,h,batch_size=1)
            assert w.scan()==1 and q.snapshot('a')['pending']==1 and q.snapshot('b')['pending']==1
            assert w.scan()==1 and q.snapshot('b')['released']==1
            assert w.scan()==0
            assert w.scan()==1 and q.snapshot('a')['pending']==1
        finally:
            shadow.time_ns=before


if __name__=='__main__':
    test_pages()
    with TemporaryDirectory(prefix='terrain-auto-quota-') as tmp:
        print(json.dumps({'bounded_page_does_not_starve_other_profiles':True, **run(Path(tmp))},
                         ensure_ascii=False,sort_keys=True))
