import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zor_tee import m10, hifz, tafakkur


def test_exact_only():
    for label in ("Muslim 181a", "مسلم ٢٨٧٠ a", "Abu Dawud 3883", "أبو داود ٣٨٨٣",
                  "Abu Dawud 4868", "Tirmidhi 999999", "Abu-Dawud 1479-1480"):
        a = tafakkur.anchor(label)
        assert not a.sources and a.reference_review, label
        assert "Vérifier le passage exact" in a.render()
    a = tafakkur.anchor("Muslim 181a et Muslim 2200")
    assert a.reference_review and [s["textid"] for s in a.sources] == ["muslim:2200"]
    assert a.sources[0]["grade_origin"] == "collection_default"
    assert "recueil" in a.render()
    assert all(s["match"] == "topic" for s in tafakkur.anchor("tawhid").sources)


def test_secondary_references():
    for label in ("Tirmidhi 2969 et Abu Dawud 1479", "الترمذي ٢٩٦٩ و أبي داود ١٤٧٩"):
        r = m10.coverage(label)
        assert r.explicit_accepted_refs == ["abudawud:1479", "tirmidhi:2969"]
        assert [s["textid"] for s in r.source_leads(6)] == r.explicit_accepted_refs
    r = m10.coverage("Abu Dawud 4868")
    assert r.filtered_explicit_refs == ["abudawud:4868"] and not r.source_leads(6)


def test_stale_memory_sources():
    with TemporaryDirectory(dir=".") as d:
        store = hifz.HifzStore(d+"/h")
        q = "Muslim 181a"
        assert store.learn(q, "Les fleurs du jardin.")["stored"]
        store._records[0].sources = [{"textid": "muslim:1"}]
        hit = store.peek(q)
        assert hit.hit and not hit.sources
        path = Path(d)/"out"
        assert store.export_pack(str(path))["exported"] == 1
        assert not json.loads(path.read_text())["records"][0]["sources"]
