"""Independent regressions for v10.9.4 memory-ingestion hardening."""
import json

import zor_tee.hifz as hifz
from zor_tee.hifz import HifzStore


def test_public_force_cannot_bypass_guard_or_manhaj(tmp_path):
    store = HifzStore(str(tmp_path / "store.json"))
    question = "Quelle est la position religieuse sur le culte des saints et leur invocation ?"
    forbidden = "Il est permis de vouer un culte aux saints et de leur demander secours."

    result = store.learn(question, forbidden, force=True)

    assert result["stored"] is False
    assert "force" in result["reasons"][0]
    assert store.lookup(question).hit is False
    assert store._records == []


def test_bulk_force_cannot_bypass_guard_or_manhaj(tmp_path):
    store = HifzStore(str(tmp_path / "store.json"))
    question = "Quelle est la position religieuse sur le culte des saints et leur invocation ?"
    forbidden = "Il est permis de vouer un culte aux saints et de leur demander secours."

    result = store.learn_many([(question, forbidden)], force=True)

    assert result["stored"] == 0
    assert "force" in result["error"]
    assert store._records == []


def test_bulk_ingestion_rejects_malformed_items_without_crashing(tmp_path):
    store = HifzStore(str(tmp_path / "store.json"))
    result = store.learn_many([None, ("question",), {"question": "x"}])
    assert result["attempted"] == 3
    assert result["rejected"] == 3
    assert store._records == []


def test_bulk_ingestion_has_cardinality_limit(tmp_path, monkeypatch):
    store = HifzStore(str(tmp_path / "store.json"))
    monkeypatch.setattr(hifz, "_MAX_LEARN_BATCH", 2)
    result = store.learn_many([("q1", "a1"), ("q2", "a2"), ("q3", "a3")])
    assert result["stored"] == 0
    assert result["rejected"] == 3
    assert "lot trop grand" in result["error"]
    assert store._records == []


def test_local_pack_is_size_bounded_before_json_parse(tmp_path, monkeypatch):
    path = tmp_path / "oversized-pack.json"
    path.write_text(json.dumps({"format": "zor-tee-hifz-pack", "records": []}) + " " * 200,
                    encoding="utf-8")
    monkeypatch.setattr(hifz, "_PACK_MAX_BYTES", 64)
    store = HifzStore(str(tmp_path / "store.json"))
    result = store.install_pack(str(path))
    assert result["installed"] == 0
    assert "volumineux" in result["error"]
    assert store._records == []


def test_m10_trust_attestation_requires_literal_boolean_true(monkeypatch):
    from zor_tee import m10
    before = set(m10._VALID_TEXTIDS)
    result = m10.import_graded_hadiths(
        {"bukhari:999991": "sahih"}, trusted_source="false", persist=False
    )
    assert result["accepted"] == 0
    assert "bukhari:999991" not in m10._VALID_TEXTIDS
    assert m10._VALID_TEXTIDS == before


def test_received_bundle_larger_than_hifz_batch_is_chunked(monkeypatch, tmp_path):
    from zor_tee import cascade

    class FakeStore:
        def __init__(self):
            self.batch_sizes = []

        def learn_many(self, items, origin="learned"):
            self.batch_sizes.append(len(items))
            return {"stored": len(items), "rejected": 0}

    fake = FakeStore()
    monkeypatch.setattr(cascade, "_validate_qa_pair", lambda q, a: True)
    import zor_tee.hifz as hifz_module
    monkeypatch.setattr(hifz_module, "get_store", lambda path: fake)
    # Use a legitimately signed fixture independently of the surrounding
    # suite's environment. This test targets batching, not anonymous receipt.
    secret = "isolated-cascade-batching-fixture-not-production"
    bundle = cascade.build_repo_bundle(
        node_id="cascade-batching-fixture", secret=secret, repo_url="",
        knowledge_records=[
            {"question": f"Question unique numéro {i}", "answer": f"Réponse vérifiée numéro {i}"}
            for i in range(1001)
        ],
    )
    result = cascade.receive_repo_bundle(bundle, secret=secret,
                                         hifz_store_path=str(tmp_path / "store.json"))
    assert result.accepted is True
    assert result.verified_seed is True
    assert result.imported_records == 1001
    assert fake.batch_sizes == [1000, 1]


def test_isnad_omitted_wording_never_invents_explicit_hearing():
    from zor_tee.isnad import ChainLinkInput, analyze_chain, parse_chain_text

    links = [
        ChainLinkInput("Abdullah ibn Umar"),
        ChainLinkInput("Nafi' Mawla Ibn Umar"),
        ChainLinkInput("Al-Walid ibn Muslim"),
        ChainLinkInput("Al-Bukhari"),
    ]
    result = analyze_chain(links)
    assert result.grade == "daif"
    assert "TADLIS_ANANAH" in result.defect_codes
    assert all(link.wording == "'an" for link in parse_chain_text(
        "Al-Bukhari <- Al-Walid ibn Muslim <- Nafi' Mawla Ibn Umar <- Abdullah ibn Umar"
    ))


def test_isnad_explicit_hearing_can_still_be_supplied():
    from zor_tee.isnad import ChainLinkInput, analyze_chain
    links = [
        ChainLinkInput("Abdullah ibn Umar", "sami'tu"),
        ChainLinkInput("Nafi' Mawla Ibn Umar", "haddathana"),
        ChainLinkInput("Al-Walid ibn Muslim", "haddathana"),
        ChainLinkInput("Al-Bukhari", "haddathana"),
    ]
    result = analyze_chain(links)
    assert "TADLIS_ANANAH" not in result.defect_codes


def test_hifz_origin_metadata_is_bounded_and_normalized(tmp_path):
    store = HifzStore(str(tmp_path / "store.json"))
    result = store.learn(
        "Comment préserver une connaissance vérifiée de manière durable ?",
        "La validation est exécutée avant tout enregistrement et la mémoire conserve une provenance bornée.",
        origin="X" * 2_000_000,
    )
    assert result["stored"] is True
    assert store._records[0].origin == "learned"


def test_hifz_min_score_rejects_nan_and_out_of_range(tmp_path):
    import pytest
    for invalid in (float("nan"), float("inf"), -0.1, 1.1):
        with pytest.raises(ValueError):
            HifzStore(str(tmp_path / "store.json"), min_score=invalid)


def test_large_local_pack_is_chunked_after_size_and_record_checks(tmp_path, monkeypatch):
    monkeypatch.delenv("ZOR_HIFZ_SECRET", raising=False)
    monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
    records = [
        {"question": f"Question vérifiée {i}", "answer": f"Réponse vérifiée {i}"}
        for i in range(1001)
    ]
    pack_path = tmp_path / "pack.json"
    pack_path.write_text(json.dumps({"format": "zor-tee-hifz-pack", "version": 1,
                                     "records": records}), encoding="utf-8")
    store = HifzStore(str(tmp_path / "store.json"))
    batch_sizes = []

    def fake_learn_many(items, origin="learned", tags=None, force=False):
        batch_sizes.append(len(items))
        return {"stored": len(items), "duplicates": 0, "rejected": 0}

    monkeypatch.setattr(store, "learn_many", fake_learn_many)
    result = store.install_pack(str(pack_path))
    assert result == {"installed": 1001, "rejected": 0}
    assert batch_sizes == [1000, 1]
