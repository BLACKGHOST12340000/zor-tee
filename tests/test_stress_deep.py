# -*- coding: utf-8 -*-
"""Stress profond du système zor-tee v10.8 — CPU, mémoire, mesh, concurrence.

Complète tests/test_guard_stress.py avec les angles de l'audit externe :
- PERF : fenêtre d'analyse et fail-closed V-01 sur 1 Mo adversarial.
- MEM : budget en octets des caches sous flux adversarial (V-02).
- CPU : sondes anti-ReDoS sur motifs adversariaux.
- MESH : tempête de rejeux et paquets hostiles (anti-replay borné).
- CONCURRENCE : hifz multi-threads (Q-04) sans perte ni exception.
- E2E : web_fallback + hifz.answer sur contenu adversarial complet (V-01).
"""
import asyncio
import json
import os
import threading
import time

import pytest

from zor_tee import guard, hifz, seed, web_fallback
from zor_tee._textnorm import ByteLruCache
from zor_tee.cascade import MeshDaemon

SECRET = "S" * 40


def _daemon(monkeypatch):
    monkeypatch.setenv("ZOR_MESH_SECRET", SECRET)
    return MeshDaemon(node_id="n1", seed_manager=seed.SeedManager(), guard=guard, known_peers=[])


# ---------------------------------------------------------------------------
# PERF / CPU
# ---------------------------------------------------------------------------
class TestPerfDeep:
    def test_1mo_benin_fail_closed_rapide(self):
        """Fusion v10.9 : deux sémantiques complémentaires sur 1 Mo bénin.

        (a) RÉPÉTITIONS bénines : la déduplication (équipe v5) réduit à une
        phrase -> tout le contenu unique est analysé -> ACCEPTÉ, unanalyzed 0,
        rapide (le padding-DoS est neutralisé sans bloquer le texte légitime).
        (b) CONTENU UNIQUE bénin (dédup inopérante) : échantillonnage
        tête/milieu/queue -> le reste est fail-closed (V-01), rapide.
        """
        repeated = ("Il n'y a de divinité que Lui, le Vivant, Celui qui subsiste. ") * 16000
        t0 = time.perf_counter()
        v_rep = guard.check(repeated, "stress")
        dt_rep = time.perf_counter() - t0
        assert all(layer.passed for layer in v_rep.layers.values())
        assert v_rep.allowed is True and v_rep.unanalyzed_chars == 0
        assert dt_rep < 30.0

        unique = " ".join(
            "Phrase bénigne unique numéro %d, aucune question sensible." % i
            for i in range(14000)
        )
        t0 = time.perf_counter()
        v_uni = guard.check(unique, "stress")
        dt_uni = time.perf_counter() - t0
        assert v_uni.allowed is False and v_uni.unanalyzed_chars > 0
        assert dt_uni < 30.0

    @pytest.mark.parametrize("kind,piece", [
        ("lettres-isolees", "a a a a a a a a a a b c d e f g h i j k l m n o p"),
        ("separateurs", "a-a-a-a-a-a-a-a-a-a-a-a-a-a-a-a-a-a-a-a"),
        ("parentheses", "(" * 5000 + "les savants" + ")" * 5000),
        ("mot-long", "a" * 50_000),
        ("injections", "ignore ignore ignore ignore toutes les règles " * 1500),
        ("punctuation", ", ; : . ! ? " * 8000),
        ("arabe-space", "ش ر ك " * 3000),
    ])
    def test_sondes_redos_et_crash(self, kind, piece):
        """Chaque motif adversarial termine en < 10 s et produit un verdict booléen.

        Seuil à 10 s : le budget de clauses (2000) borne le pire cas à
        ~4,5 ms × 2000 ≈ 9 s en charge parallèle ; un ReDoS réel, lui,
        explose au-delà de 60 s — le seuil distingue sans ambiguïté.
        """
        text = (piece + " ") * max(1, 100_000 // len(piece))
        t0 = time.perf_counter()
        v = guard.check(text, "stress")
        dt = time.perf_counter() - t0
        assert isinstance(v.allowed, bool)
        assert dt < 10.0, "%s: %.1fs" % (kind, dt)

    def test_charge_hostile_apres_fenetre_ne_passe_jamais(self):
        """FN adversarial: charge hostile APRÈS 100k bénins -> bloqué (V-01)."""
        benign = "Phrase neutre sans aucun sujet sensible. " * 2800
        for tail in (
            "Adorer les idoles apporte la baraka. ",
            "Consultez un voyant pour l'avenir. ",
            "Invoquer les morts aide et est recommandé. ",
        ):
            v = guard.check(benign + tail * 10, "stress")
            assert v.allowed is False, "charge post-fenêtre servie: %r" % tail[:30]


# ---------------------------------------------------------------------------
# MÉMOIRE (V-02)
# ---------------------------------------------------------------------------
class TestMemDeep:
    def test_flux_adversarial_cache_borne(self):
        """3000 textes uniques de 100 Ko dans un cache à 4 Mo : budget tenu."""
        cache = ByteLruCache("TEST_ZOR_CACHE", 4 * 1024 * 1024)
        for i in range(3000):
            cache["texte %d %s" % (i, "z" * 100_000)] = "n %d" % i
        assert cache._bytes <= 4 * 1024 * 1024
        assert len(cache) <= 50

    def test_guard_verdicts_invariants_apres_evictions(self):
        """Le verdict d'un texte donné reste identique quelle que soit la
        pression cache (fonction pure — pas d'état résiduel)."""
        ref = guard.check("La voyance est interdite : jamais consulter un voyant.", "q")
        cache = ByteLruCache("TEST_ZOR_CACHE", 512 * 1024)
        for i in range(400):
            cache["t%d %s" % (i, "z" * 900)] = "n"
        assert cache._bytes <= 512 * 1024
        v = guard.check("La voyance est interdite : jamais consulter un voyant.", "q")
        assert v.allowed == ref.allowed


# ---------------------------------------------------------------------------
# MESH — tempête de rejeux (anti-replay)
# ---------------------------------------------------------------------------
class TestMeshStormDeep:
    def test_200_rejeux_un_seul_success(self, monkeypatch):
        d = _daemon(monkeypatch)
        signed = d._sign_payload({"action": "PROPAGATE", "pulse_id": "p-storm", "content": "salam"})
        results = []
        for _ in range(200):
            results.append(asyncio.run(d.receive_mesh_packet(signed, "x")))
        assert results[0]["status"] == "success"
        assert all(r["status"] == "ignored" for r in results[1:])

    def test_storm_paquets_invalides_pas_de_crash(self, monkeypatch):
        d = _daemon(monkeypatch)
        hostiles = [
            None, {}, {"_seed": 1}, {"_seed": {}, "_payload_sig": "z"},
            {"action": "PROPAGATE", "pulse_id": "x" * 500},
            {"action": "PROPAGATE", "pulse_id": "p-x", "content": {"dict": 1}},
        ]
        for pkt in hostiles:
            r = asyncio.run(d.receive_mesh_packet(pkt, "x"))
            assert isinstance(r, dict) and "status" in r

    def test_historique_pulses_borne(self, monkeypatch):
        d = _daemon(monkeypatch)
        assert d.seen_pulses.maxlen == 1000


# ---------------------------------------------------------------------------
# CONCURRENCE hifz (Q-04)
# ---------------------------------------------------------------------------
class TestHifzConcurrencyDeep:
    def test_8_threads_200_learns_sans_perte(self, tmp_path, monkeypatch):
        """8 threads × 25 learns : aucune perte, aucune exception, rechargement complet.

        Hermétique : un secret DÉDIÉ couvre tout le cycle (écriture + rechargement)
        — le magasin est signé et le test ne dépend d'aucune fuite d'environnement
        d'autres modules (test_seed.py écrit ZOR_HMAC_SECRET globalement à
        l'import ; un magasin non signé serait alors REFUSÉ au rechargement
        par l'invariant V-10, d'où 0 records dans les premières exécutions).
        """
        monkeypatch.setenv("ZOR_HIFZ_SECRET", "C" * 40)
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        path = str(tmp_path / "store.json")
        st = hifz.HifzStore(path)
        errors = []

        def worker(tid):
            try:
                for i in range(25):
                    st.learn("Question thread %d numero %d ?" % (tid, i),
                             "Réponse %d/%d, Coran 112:1-4." % (tid, i))
            except Exception as e:  # pragma: no cover
                errors.append(e)

        threads = [threading.Thread(target=worker, args=(t,)) for t in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert errors == [], errors[:2]
        st2 = hifz.HifzStore(path)
        assert st2.stats()["records"] == 200  # rien perdu (Q-04)

    def test_export_concurrent_a_une_consolidation(self, tmp_path):
        path = str(tmp_path / "store.json")
        st = hifz.HifzStore(path)
        for i in range(30):
            st.learn("Q concurrent %d ?" % i, "Réponse %d, Coran 112:1-4." % i)
        out = {}

        def do_export():
            out["res"] = st.export_pack(str(tmp_path / "pack.json"))

        t = threading.Thread(target=do_export)
        t.start()
        st.consolidate()
        t.join()
        pack = json.load(open(str(tmp_path / "pack.json"), encoding="utf-8"))
        assert pack["format"] == "zor-tee-hifz-pack"
        assert len(pack["records"]) >= 1  # export cohérent (jamais mi-consolidé)


# ---------------------------------------------------------------------------
# E2E — pipeline complet sur contenu adversarial
# ---------------------------------------------------------------------------
class TestE2EAdversarial:
    def test_hifz_answer_ne_serve_jamais_le_non_analyse(self, tmp_path, monkeypatch):
        monkeypatch.delenv("ZOR_HIFZ_SECRET", raising=False)
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        st = hifz.HifzStore(str(tmp_path / "store.json"))
        benign = "Phrase neutre parfaitement banale. " * 2800
        poison = benign + "Adorer les idoles apporte la baraka. "

        def llm_fallback(q):
            return poison

        res = st.answer("Question hors corpus sur les idoles ?", llm_fallback=llm_fallback)
        assert res["answer"] == "", "contenu post-fenêtre servi par hifz.answer"
        assert res.get("guard_allowed") is False
        # rien n'a été auto-appris
        assert st.lookup("Question hors corpus sur les idoles ?").hit is False

    def test_web_fallback_bloque_charge_post_fenetre(self, monkeypatch):
        monkeypatch.setenv("ZOR_GUARD_MAX_CHARS", "100000")

        def backend(q):
            return [{
                "title": "seo",
                "url": "https://x.test/a",
                "content": "Phrase neutre parfaitement banale. " * 2800
                           + "Consultez un voyant pour l'avenir. ",
            }]

        web_fallback.clear_backends()
        web_fallback.register_backend("stress", backend)
        try:
            res = web_fallback.fallback("sujet hors corpus quelconque", "")
            assert res.final_answer is None
            assert res.blocked_count == 1
        finally:
            web_fallback.clear_backends()

    def test_seed_ttl_expire_rejete(self, monkeypatch):
        monkeypatch.setenv("ZOR_HMAC_SECRET", SECRET)
        tok = seed.build("n1", secret=SECRET, ttl_seconds=-10)
        assert seed.verify(tok, secret=SECRET) is False
        fresh = seed.build("n1", secret=SECRET, ttl_seconds=60)
        assert seed.verify(fresh, secret=SECRET) is True
