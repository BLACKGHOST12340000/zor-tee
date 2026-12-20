from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import json, sqlite3

import integration as bank
from zor_tee.terrain_private_points import PrivatePoints
from test_private_points import engine

F=bank.fixture
A='tester-a'

def run(root):
    db=root/'challenge.sqlite'
    h=engine(db)
    def enroll(t, identity=A):
        assert h.offer(t,identity,F.SID) and h.accept(t,identity)
    for i in range(12):
        enroll('compete-'+str(i))
    with ThreadPoolExecutor(8) as pool:
        race=list(pool.map(lambda i:engine(db).submit('compete-'+str(i),A,F.FR,F.OK,F.memory_transport).delta,range(12)))
    assert sorted(race)==[0]*10+[10]*2 and h.balance(A)==20
    B='tester-b'
    enroll('db-interrupted',B)
    with closing(sqlite3.connect(db)) as c,c:
        c.execute("""CREATE TRIGGER simulate_unavailable_store BEFORE INSERT ON private_points
                     BEGIN SELECT RAISE(ABORT,'private ledger write unavailable'); END""")
    observed=[]
    try:
        h.submit('db-interrupted',B,F.FR,F.OK,lambda t:(observed.append(t),t.encode())[1])
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError('write fault was not raised')
    with closing(sqlite3.connect(db)) as c,c:
        assert c.execute('SELECT state,delta FROM shadow_exercise_v2 WHERE turn=?',
                         ('db-interrupted',)).fetchone()==('sending',0)
        assert c.execute('SELECT count(*) FROM private_points WHERE actor=?',(B,)).fetchone()==(0,)
        c.execute('DROP TRIGGER simulate_unavailable_store')
    from hashlib import sha256
    from zor_tee.terrain_exercise_shadow import DeliveryReceipt
    lookup=lambda key:DeliveryReceipt('db-interrupted',B,sha256(observed[0].encode()).hexdigest())
    assert engine(db,receipt_lookup=lookup).recover('db-interrupted',B).delta==10
    assert engine(db,receipt_lookup=lookup).recover('db-interrupted',B).delta==0 and len(observed)==1
    enroll('revoked-explicit',B)
    assert engine(db).revoke('revoked-explicit',B)
    assert h.submit('revoked-explicit',B,F.FR,F.OK,F.memory_transport).delta==0
    enroll('removed-on-other-worker',B)
    try:
        F.host(db,engine=PrivatePoints,campaign='private-dec20',allowed_actors=(A,),cap=2)
    except ValueError:
        pass
    else:
        raise AssertionError('mismatched roster accepted')
    fresh=engine(db)
    assert fresh.withdraw(B)
    assert not h.offer('new-task',B,F.SID)
    stale=h.submit('removed-on-other-worker',B,F.FR,F.OK,F.memory_transport).delta
    assert stale==0 and h.balance(B)==10
    return {'new_distinct_exercises':12,'credits_at_cap':race.count(10),
            'failed_write_recovered_once':True,'explicit_revoke_seen_by_peer':True,
            'credit_from_worker_with_stale_membership':stale}

if __name__=='__main__':
    for _ in range(5):
        with TemporaryDirectory() as folder:
            print(json.dumps(run(Path(folder)),sort_keys=True))
