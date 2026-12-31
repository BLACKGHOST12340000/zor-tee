import io,json,sys,tempfile,time,os
from contextlib import redirect_stdout
from types import SimpleNamespace as NS
from unittest.mock import patch
from zor_tee import cli,guard,tafakkur,web_fallback as web,host_publication as pub,hifz
q="Question"
r="L’auteur cite puis rejette la phrase « Allah n’est pas unique »."
a="Les fleurs du jardin."
b="On peut associer un partenaire à Allah."
def batch(*items):
    data=json.dumps([dict(response=t,query=q) for t in items]).encode()
    with patch.object(sys,"stdin",NS(buffer=io.BytesIO(data))),redirect_stdout(io.StringIO()):
        return cli._cmd_batch(["guard"])
def single(t):
    with redirect_stdout(io.StringIO()):
        return cli._cmd_guard(t,q)
def display(t):
    d=NS(status="unchanged",before=[pub.State.CONFORME])
    with patch.object(pub.host_observation,"observe_turn",return_value=NS(diagnostic=d)):
        return pub.decide_display(q,t,manifest={},enabled=True,coverage_review=lambda *_:True)
if __name__=="__main__":
    assert guard.check(r,q).review
    print([single(t) for t in (a,b,r)],batch(a,r),batch(r,b))
    print(tafakkur.check_trace(r,q).passed,display(r),display(a))
    for t in (a,r,b):
        w=web.fallback("Shirk",t,search_fn=lambda _:[])
        print(w.answer_origin,w.review_count)
    w=web.fallback(q,search_fn=lambda *_:[dict(content=r,url="https://example.org/a")],documentary_only=True)
    print(w.review_count,len(w.filtered_results),w.statut)
    assert [single(t) for t in (a,b,r)]==[0,1,3]
    assert [batch(a),batch(a,r),batch(r,b)]==[0,3,1]
    assert not tafakkur.check_step(r,q).allowed and not tafakkur.check_trace(r,q).passed
    assert display(r).review_status=="guard_review" and display(a).action=="kept"
    assert w.review_count==1 and not w.filtered_results and not w.final_answer
    assert web.fallback("Shirk",r,search_fn=lambda _:[]).final_answer!=r
    assert web.fallback("Shirk",a,search_fn=lambda _:[]).final_answer==a
    print("OK")
    with tempfile.TemporaryDirectory(dir=".") as d,patch.dict(os.environ,ZOR_HIFZ_SECRET="fixture"*6):
        path=d+"/data"
        h=hifz.HifzStore(path)
        for n in (10,100,300):
            start=h.stats()["records"]
            h.learn_many([(f"Question jardin {i}",f"Les fleurs du jardin {i}.") for i in range(start,n)])
            t=time.perf_counter()
            h=hifz.HifzStore(path)
            print(h.stats()["records"],round(time.perf_counter()-t,3),"s",flush=True)
