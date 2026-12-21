"""End-to-end private points test; fixed answers and reviewer, actual loopback HTTP."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from multiprocessing import get_context
import sqlite3
from tempfile import TemporaryDirectory
from pathlib import Path
from threading import Thread
from unittest.mock import Mock, patch
from urllib.request import urlopen

import integration as bank
from zor_tee import host_publication
from zor_tee.terrain_private_points import PrivatePoints
from zor_tee.terrain_exercise_shadow import DeliveryReceipt


def engine(db, **kwargs):
    return bank.fixture.host(db, engine=PrivatePoints, campaign='private-dec20',
                             allowed_actors=('tester-a','tester-b'), cap=2, **kwargs)


def reopen(db, out):
    out.send(engine(db).balance('tester-a'))
    out.close()


def run(db):
    h=engine(db)
    F=bank.fixture
    actor='tester-a'
    queued=[]
    def serve(text):
        body=text.encode('utf-8')
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)
            def log_message(self,*_): pass
        with HTTPServer(('127.0.0.1',0),Handler) as http:
            t=Thread(target=http.handle_request)
            t.start()
            try:
                with urlopen(f'http://127.0.0.1:{http.server_port}',timeout=3) as r:
                    observed=r.read()
                queued.append(observed)
                return observed
            finally:
                t.join(4)
    def enrolled(turn):
        assert h.offer(turn,actor,F.SID) and h.accept(turn,actor)
    assert h.balance(actor)==0 and not h.offer('outside','stranger',F.SID)
    assert h.offer('no-consent',actor,F.SID)
    assert h.submit('no-consent',actor,F.FR,F.OK,serve).delta==0
    enrolled('no-source')
    # The exercise was admitted with a pinned catalogue. Model an unavailable
    # passage at review time, not a missing outline or invalid host manifest.
    decide = host_publication.decide_display
    absent = Mock(return_value=None)
    def review_without_passage(*args, **kwargs):
        kwargs['resolve_passage'] = absent
        return decide(*args, **kwargs)
    before = len(queued)
    with patch.object(host_publication, 'decide_display', review_without_passage), \
            patch.object(h, 'judge', wraps=h.judge) as judge:
        missing = h.submit('no-source', actor, F.FR, F.OK, serve)
    absent.assert_called_once_with(F.REF)
    judge.assert_not_called()
    assert (missing.action, missing.review_status, missing.delta, h.balance(actor)) == (
        'withheld', 'source_unverified', 0, 0)
    assert len(queued) == before + 1 and F.OK.encode() not in queued[-1]

    enrolled('no-outline')
    incomplete = engine(db, outline_reviewer=lambda _: None)
    unplanned = incomplete.submit('no-outline', actor, F.FR, F.OK, serve)
    assert (unplanned.action, unplanned.review_status, unplanned.delta, h.balance(actor)) == (
        'withheld', 'outline_unverified', 0, 0)
    enrolled('corrected')
    out=h.submit('corrected',actor,F.FR,F.FALSE,serve)
    assert (out.delta,out.action,queued[-1],h.balance(actor))==(10,'corrected',F.OK.encode(),10)
    for _ in range(12):
        assert h.submit('corrected',actor,F.FR,F.OK,serve).delta==0
    assert queued.count(F.OK.encode())==1
    enrolled('recovered')
    receipts={}
    def lost(text):
        delivered=serve(text)
        receipts['recovered']=DeliveryReceipt('recovered',actor,sha256(delivered).hexdigest())
        return None
    assert h.submit('recovered',actor,F.FR,F.OK,lost).delta==0 and h.balance(actor)==10
    def recover(_):
        return engine(db,receipt_lookup=lambda k:receipts.get(k.turn)).recover('recovered',actor).delta
    with ThreadPoolExecutor(8) as pool:
        trials=list(pool.map(recover,range(16)))
    assert sorted(trials)==[0]*15+[10] and h.balance(actor)==20
    enrolled('over-cap')
    assert h.submit('over-cap',actor,F.FR,F.OK,serve).delta==0
    enrolled('revoked')
    assert h.revoke('revoked',actor) and h.submit('revoked',actor,F.FR,F.OK,serve).delta==0
    assert h.balance('tester-b')==0
    ctx=get_context('spawn')
    r,w=ctx.Pipe(False)
    p=ctx.Process(target=reopen,args=(db,w))
    p.start(); w.close()
    with closing(r):
        assert r.poll(10) and r.recv()==20
    p.join(10)
    assert p.exitcode==0
    with closing(sqlite3.connect(db)) as c:
        assert c.execute('select turn,points from private_points order by turn').fetchall()==[('corrected',10),('recovered',10)]
    try:
        bank.fixture.host(db)
    except ValueError:
        pass
    else:
        raise AssertionError('shadow should not open a private credit store')
    return {'credits_recorded':2,'balance_reopened_process':20,'other_actor_balance':0,
            'concurrent_recovery_calls':16,'duplicate_credits':0,
            'http_transport':'loopback','model_calls':0,
            'missing_passage_status':missing.review_status,'missing_passage_judge_calls':judge.call_count,
            'missing_outline_status':unplanned.review_status}


if __name__=='__main__':
    for n in range(3):
        with TemporaryDirectory() as p:
            result=run(Path(p)/'private.sqlite')
            print(json.dumps(result, sort_keys=True))
