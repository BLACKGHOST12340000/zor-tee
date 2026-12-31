from tempfile import TemporaryDirectory
from unittest.mock import patch
import os
from zor_tee import antiamnesia, guard, hifz, rag

TEXT = "Les fleurs du jardin sont jaunes."
QUERY = "fleurs jardin"


def test_read_export_and_recovery():
    with TemporaryDirectory(dir=".") as d, patch.dict(os.environ, ZOR_HIFZ_SECRET="test"*10):
        def memory(name):
            return antiamnesia.MemoryStore(d+"/"+name, secret="test"*10)
        m = memory("m")
        rid = m.capture(TEXT, source="fixture", meta={"a": "initial"}).record_id
        for rec in (m.get(rid), m.recent()[0], m.find(TEXT)[0][0]):
            rec.content = "changed"
            rec.meta["a"] = "changed"
            assert m.get(rid).content == TEXT and m.get(rid).meta["a"] == "initial"
        pack = m.export_sealed()
        idx = rag.RagIndex(d+"/r", secret="test"*10)
        assert idx.add_memory_store(m)[0] == 1
        h = hifz.HifzStore(d+"/h")
        assert h.learn(QUERY, TEXT)["stored"]
        original = guard.check
        for pending in (True, False):
            def policy(text, query="", **kw):
                if text == TEXT:
                    return guard.Verdict(pending, not pending, review=pending)
                return original(text, query, **kw)
            with patch.object(guard, "check", policy), patch.object(hifz, "guard_check", policy):
                assert not m.get(rid) and not m.recent() and not m.find(TEXT)
                assert not m.export_sealed()["payload"]["records"]
                assert memory("dest").import_sealed(pack)[0] == 0
                assert h.export_pack(d+"/out")["exported"] == 0
                for check in (True, False):
                    result = idx.retrieve(QUERY, query_check=check)
                    assert result.blocked and not result.fragments and not result.scores
                    assert result.stage == ("fragment_review" if pending else "fragment_refused")
                assert idx.build_context(QUERY)[0] is None
        assert memory("dest").import_sealed(pack)[0] == 1
        assert memory("m").get(rid).content == TEXT
        assert h.export_pack(d+"/out")["exported"] == 1
        assert not idx.retrieve(QUERY).fragments[0].verified


def test_conflict_after_restart():
    with TemporaryDirectory(dir=".") as d, patch.dict(os.environ, ZOR_HIFZ_SECRET="test"*10):
        h = hifz.HifzStore(d+"/h")
        for text in (TEXT, "Les fleurs du jardin sont rouges."):
            assert h.learn(QUERY, text)["stored"]
        out = hifz.HifzStore(d+"/h").answer(QUERY, lambda _: "fallback")
        assert out["conflict"] and not out["answer"]
