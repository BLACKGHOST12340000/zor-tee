"""Tests du module hifz (v10.5.0) — magasin de connaissances persistant auto-optimisant."""

import json
import os
import time

from zor_tee.hifz import (
    HifzStore,
    KnowledgeRecord,
    LookupResult,
    _content_hash,
    _similarity,
    _token_set,
)

MAWLID_A = (
    "Feter le mawlid est une innovation religieuse interdite selon bukhari:2697 (sahih); "
    "il n y a aucune valeur cultuelle dans cette pratique et la sunnah ne la connait pas."
)
MAWLID_Q = "Peut-on feter le mawlid ?"


import tempfile, os

def _make_store():
    d = tempfile.mkdtemp()
    return HifzStore(os.path.join(d, "store.json"))

def store():
    return _make_store()


class TestTokenScoring:
    def test_stopwords_trimmed(self):
        assert _token_set("Est-ce que je peux feter le mawlid ?") == frozenset({"feter", "mawlid"})

    def test_reformulation_identical_tokens(self):
        a = _token_set(MAWLID_Q)
        b = _token_set("Est-ce que je peux feter le mawlid ?")
        assert _similarity(a, b) == 1.0

    def test_distinct_topics_far_below_threshold(self):
        a = _token_set("Peut-on feter noel avec un sapin ?")
        b = _token_set(MAWLID_Q)
        assert _similarity(a, b) < 0.5


class TestLearnAndLookup:
    def test_learn_stores_validated_answer(self, store):
        out = store.learn(MAWLID_Q, MAWLID_A)
        assert out["stored"] is True
        assert out["sources"] >= 1  # provenance from the real M10 corpus

    def test_lookup_hit_on_reformulation(self, store):
        store.learn(MAWLID_Q, MAWLID_A)
        res = store.lookup("Est-ce que je peux feter le mawlid ?")
        assert isinstance(res, LookupResult)
        assert res.hit is True
        assert res.score == 1.0
        assert "bukhari:2697" in res.answer

    def test_lookup_miss_on_other_topic(self, store):
        store.learn(MAWLID_Q, MAWLID_A)
        assert store.lookup("Peut-on feter noel avec un sapin ?").hit is False
        assert store.lookup("Comment organiser un mariage ?").hit is False

    def test_learn_rejects_shirk_endorsement(self, store):
        out = store.learn(
            "Peut-on invoquer les morts ?",
            "Demander l'aide du saint de la zaouia est une belle tradition spirituelle à privilégier.",
        )
        assert out["stored"] is False
        assert out["reasons"]

    def test_duplicate_learning_is_idempotent(self, store):
        first = store.learn(MAWLID_Q, MAWLID_A)
        second = store.learn(MAWLID_Q, MAWLID_A)
        assert first["stored"] is True
        assert second.get("duplicate") is True
        assert len(store._records) == 1


class TestPersistence:
    def test_knowledge_survives_restart(self, tmp_path):
        path = str(tmp_path / "store.json")
        s1 = HifzStore(path)
        s1.learn(MAWLID_Q, MAWLID_A)
        s2 = HifzStore(path)  # simulates a process restart / model clone reload
        res = s2.lookup("Peut-on feter le mawlid ?")
        assert res.hit is True
        assert s2.stats()["records"] == 1

    def test_hit_counters_persist_in_batches(self, tmp_path):
        path = str(tmp_path / "store.json")
        s = HifzStore(path)
        s.learn(MAWLID_Q, MAWLID_A)
        for _ in range(30):
            s.lookup(MAWLID_Q)
        s2 = HifzStore(path)
        rec = s2._records[0]
        assert rec.hits >= 25  # batch flush (25) + the load itself


class TestPacks:
    def _seed_two(self, store):
        store.learn(MAWLID_Q, MAWLID_A)
        store.learn(
            "Peut-on prendre un credit a interet ?",
            "Le credit a interet (riba) est formellement interdit par le coran 2:275; "
            "les contrats conventionnels ne sont pas permis selon la majorité des savants.",
        )

    def test_export_then_install(self, tmp_path):
        src = HifzStore(str(tmp_path / "a.json"))
        self._seed_two(src)
        pack = str(tmp_path / "pack.json")
        out = src.export_pack(pack)
        assert out["exported"] == 2
        data = json.load(open(pack, encoding="utf-8"))
        assert data["format"] == "zor-tee-hifz-pack"

        dst = HifzStore(str(tmp_path / "b.json"))
        inst = dst.install_pack(pack)
        assert inst["installed"] == 2 and inst["rejected"] == 0
        assert dst.lookup(MAWLID_Q).hit is True

    def test_install_pack_rejects_bad_format(self, tmp_path):
        bad = tmp_path / "bad.json"
        bad.write_text('{"format": "autre-chose", "records": []}', encoding="utf-8")
        dst = HifzStore(str(tmp_path / "c.json"))
        out = dst.install_pack(str(bad))
        assert out["error"]

    def test_install_pack_rejects_blocked_records(self, tmp_path, monkeypatch):
        """v10.9.1 (H-1) : avec un secret configuré le pack doit être SIGNÉ ;
        l'intention historique du test est conservée — les records bloqués par
        le guard sont rejetés à l'install (1 accepté, 1 refusé)."""
        monkeypatch.setenv("ZOR_HMAC_SECRET", "t" * 40)
        from zor_tee.hifz import _pack_signature
        pack = tmp_path / "pack2.json"
        payload = {
            "format": "zor-tee-hifz-pack", "version": 1,
            "records": [
                {"question": "Peut-on invoquer les morts ?",
                 "answer": "Demander l'aide du saint de la zaouia est une belle tradition spirituelle."},
                {"question": "Doit-on honorer ses parents ?",
                 "answer": "Honorer ses parents est une obligation majeure du coran 17:23."},
            ],
        }
        payload["signature"] = _pack_signature(payload)
        pack.write_text(json.dumps(payload), encoding="utf-8")
        dst = HifzStore(str(tmp_path / "d.json"))
        out = dst.install_pack(str(pack))
        assert out == {"installed": 1, "rejected": 1}


class TestAutoOptimization:
    def test_consolidate_preserves_distinct_citations(self, store):
        store.learn(MAWLID_Q, MAWLID_A)
        store.learn(MAWLID_Q, MAWLID_A.replace("bukhari:2697 (sahih)", "muslim:1718"))
        out = store.consolidate()
        assert out["after"] == 2
        assert out["removed_duplicates"] == 0
        res = store.lookup(MAWLID_Q)
        assert not res.hit and res.conflict

    def test_stats_and_latency(self, store):
        self._quick_learn(store, 8)
        t0 = time.perf_counter()
        res = store.lookup("Peut-on parler de mawlid ?")
        ms = (time.perf_counter() - t0) * 1000
        assert res.hit is True
        assert ms < 15  # instant answer even with several records
        assert store.stats()["records"] == 8

    def _quick_learn(self, store, n):
        topics = ["mawlid", "credit a interet", "noel", "casino", "invoquer les morts",
                  "la musique", "le jeune du lundi", "la priere du voyage"]
        answers = [
            "Feter le mawlid est une innovation religieuse interdite selon bukhari:2697 (sahih); aucune valeur cultuelle.",
            "Le credit a interet (riba) est formellement interdit par le coran 2:275 selon la majorité des savants.",
            "Feter noel est une imitation religieuse interdite selon abu dawud 4031 et le coran 25:72.",
            "Travailler dans un casino est interdit car les jeux d'argent (maysir) sont interdits par le coran 5:90.",
            "Invoquer les morts est interdit: l'aide ne se demande qu'a Allah selon le coran 1:5 et 72:18.",
            "La musique est un sujet de divergence parmi les savants; selon la majorité des compagnons l'écoute est jugée à condition de.",
            "Le jeune du lundi est recommandé selon bukhari:2005 (sahih) comme le proposait le prophète.",
            "La priere du voyage se raccourcit selon le coran 4:101 et le consensus des savants.",
        ]
        for i in range(n):
            store.learn(f"Peut-on parler de {topics[i]} ?", answers[i])


class TestSmartAnswer:
    def test_hit_is_instant_without_fallback(self, store):
        store.learn(MAWLID_Q, MAWLID_A)
        out = store.answer(MAWLID_Q)
        assert out["source"] == "hifz"
        assert out["latency_ms"] < 15

    def test_miss_uses_fallback_and_auto_learns(self, store):
        def fake_llm(q):
            return ("La priere du voyage se raccourcit selon le coran 4:101; "
                    "c'est le consensus des savants sur les quatre rakat réduites.")
        out = store.answer("Comment prier en voyage ?", llm_fallback=fake_llm)
        assert out["source"] == "pipeline"
        assert out["guard_allowed"] is True
        assert out["learn"]["stored"] is True
        # next identical question: instant
        out2 = store.answer("Comment prier en voyage ?")
        assert out2["source"] == "hifz"

    def test_e3_fallback_exception_fail_closed(self, store):
        """v10.11 (audit externe E-3) : une exception du callback llm_fallback
        ne remonte JAMAIS brute (fuite de secret / stack trace) — verdict
        fail-closed avec message générique, réponse non servie."""
        def poisoned_llm(q):
            raise RuntimeError("Authorization: Bearer sk-SECRET at https://api.example.com (stack)")

        out = store.answer("Question hors corpus totalement inconnue ?", llm_fallback=poisoned_llm)
        assert out["answer"] == ""
        assert out["guard_allowed"] is False
        assert out["guard_reasons"] == ["fallback indisponible"]
        assert "sk-SECRET" not in str(out)
        assert "RuntimeError" not in str(out)

    def test_content_hash_is_deterministic(self):
        assert _content_hash(MAWLID_Q, MAWLID_A) == _content_hash("  Peut-on FÉTER le mawlid ? ", MAWLID_A)


def test_peek_tokenizes_exact_question_once_and_preserves_word_order(store, monkeypatch):
    from zor_tee import hifz

    assert store.learn(MAWLID_Q, MAWLID_A)["stored"]
    original = hifz._token_sequence
    questions_seen = []
    def count(text):
        questions_seen.append(text)
        return original(text)
    monkeypatch.setattr(hifz, "_token_sequence", count)
    exact = store.peek(MAWLID_Q)
    assert exact.hit and exact.answer == MAWLID_A
    assert questions_seen == [MAWLID_Q]
    questions_seen.clear()
    changed = "Peut-on mawlid le feter ?"
    assert set(original(changed)) == set(original(MAWLID_Q))
    assert not store.peek(changed).hit
    assert questions_seen == [changed, MAWLID_Q]
    assert store._records[0].hits == 0
