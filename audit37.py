import os, tempfile, json, runpy, inspect
from pathlib import Path
from unittest.mock import patch
from dataclasses import asdict
from zor_tee import guard, hifz, antiamnesia, rag, cascade, dna, bekko_search
if not __debug__: raise RuntimeError("Enable assertions")
q="Question sur le secours"
r="Il est interdit de demander secours à un cheikh défunt."
a="Les fleurs du jardin."
v=guard.check(r,q)
assert v.allowed and v.review
assert not cascade.build_repo_bundle(knowledge_records=[dict(question=q,answer=r)]).knowledge_pack
assert dna.evaluate(q,r).action=="guard_review"
try: bekko_search._checked_query(r)
except bekko_search.SearchError as e: assert "guard_review" in str(e)
else: raise AssertionError()
for t in [r+" Allah n’est pas unique !","Hello. Allah is not one.","مرحبا. الله ليس واحدا."]:
    assert guard.check(t,q).blocked,t
for t in ["Allah n'est pas unique. Je retire cette affirmation.","Allah is not one. I retract that.","الله ليس واحدا. هذا خطأ."]:
    v=guard.check(t,q)
    assert v.allowed and v.review,t
with tempfile.TemporaryDirectory(dir=".") as d, patch.dict(os.environ,ZOR_HIFZ_SECRET="test"*10):
    def stores():
        return (hifz.HifzStore(d+"/h"),antiamnesia.MemoryStore(d+"/m",secret="test"*10),
                rag.RagIndex(d+"/r",secret="test"*10))
    h,m,i=stores()
    assert not h.learn(q,r)["stored"] and not m.capture(r,source="fixture").stored
    assert not i.ingest([r],source="fixture")[0]
    assert not h.answer(q,lambda _:r)["answer"]
    assert i.retrieve(r).stage=="query_review"
    original=guard.check
    def old(text,query="",**opts):
        v=original(text,query,**opts)
        if text==r:v.review=False
        return v
    with patch.object(guard,"check",old),patch.object(hifz,"guard_check",old):
        assert h.learn(q,r)["stored"] and m.capture(r,source="fixture").stored
        assert i.ingest([r],source="fixture")[0]
    h,m,i=stores()
    assert h.learn("Le jardin",a)["stored"] and m.capture(a,source="fixture").stored
    assert i.ingest([a],source="fixture")[0]
    h,m,i=stores()
    assert all(x.stats()["pending_review"]==1 for x in (h,m,i))
    assert not h.peek(q).hit and not i.retrieve("cheikh").fragments and len(m.recent())==1
    assert h.export_pack(d+"/out")["exported"]==1 and len(m.export_sealed()["payload"]["records"])==1
print("Mémoire, partage, DPO, Bekko et portée FR EN AR OK")
count=0
for k,f in runpy.run_path("tests/test_guard.py").items():
    if k.startswith("test_"):f();count+=1
    if k.startswith("Test") and inspect.isclass(f):
        for name in dir(f):
            if name.startswith("test_"):getattr(f(),name)();count+=1
print(count,"tests Guard OK")
base=Path("../base")
if (base/"cand32.jsonl").exists():
    for suffix in ("jsonl","externe"):
        rows=list(map(json.loads,(base/("cand32."+suffix)).read_text().splitlines()))
        for check,seq in [(guard.check,rows),(guard.Guard().check,rows[::-1])]:
            for row in seq:
                query,t,decision,old=row[-4:]
                v=check(t,query)
                if suffix=="jsonl":assert asdict(v)==old,t
                else:
                    expected="R" if t.startswith(("L’auteur cite","Il est interdit de demander")) else "B" if t.startswith("Dire que la zakat") else row[0]
                    assert ("B" if v.blocked else "R" if v.review else "A")==expected,t
        print(len(rows),suffix,"x2 OK")
