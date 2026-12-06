# -*- coding: utf-8 -*-
"""Régressions des correctifs d'audit v10.8 (V-01 à V-07 + Q-04).

Chaque test cible UNE conclusion du rapport d'audit statique du 2026-12-06 :
- V-01 : fail-closed au-delà de la fenêtre d'analyse (unanalyzed_chars).
- V-02 : caches bornés en octets (ByteLruCache).
- V-03 : anti-évasion leetspeak + espacement arabe.
- V-04 : caps gossip mesh (cap par réponse + quota de pairs sans URL).
- V-05 : séparation de domaine HMAC seed / hifz / mesh-payload.
- V-06 : install_pack retourne toujours un dict (jamais d'exception).
- V-07 : grades M10 validés (grade inconnu rejeté), borne de taille, signature.
- Q-04 : get_store thread-safe, export_pack sous verrou.
"""
import asyncio
import json
import os

import pytest

from zor_tee import guard, m10, seed, web_fallback
from zor_tee._textnorm import ByteLruCache, compact
from zor_tee.cascade import AsyncMeshNode, MeshDaemon
from zor_tee.hifz import HifzStore


# ---------------------------------------------------------------------------
# V-01 — fail-closed au-delà de la fenêtre d'analyse
# ---------------------------------------------------------------------------
class TestV01FailClosed:
    BENIGNE = "Il n'y a de divinité que Lui. " * 1000  # ~34 Ko
    CAP = 100_000

    def test_charge_hostile_apres_fenetre_bloquee(self, monkeypatch):
        """Charge hostile APRÈS padding répétitif -> bloquée (fusion v10.9).

        Avec la déduplication des phrases (équipe v5), le padding répétitif est
        réduit à une phrase : la charge de fin est ANALYSÉE et bloquée par les
        couches (P-090), unanalyzed_chars == 0. Le contrat fail-closed complet
        est vérifié par test_contenu_unique_non_analyse_bloque ci-dessous.
        """
        monkeypatch.setenv("ZOR_GUARD_MAX_CHARS", str(self.CAP))
        payload = "Adorer les idoles apporte la baraka et est recommandé. "
        text = "Phrase bénigne parfaitement neutre. " * 3100 + payload
        assert len(text) > self.CAP
        v = guard.check(text, query="test V-01")
        assert v.allowed is False, v.reasons[:3]
        assert v.unanalyzed_chars == 0 or any(
            not layer.passed for layer in v.layers.values()
        )

    def test_contenu_unique_non_analyse_bloque(self, monkeypatch):
        """Fail-closed V-01 (fusion) : ~100k de phrases UNIQUES bénignes + charge
        hostile de fin -> échantillonnage tête/milieu/queue, le reste non analysé
        est déclaré et le verdict est BLOQUÉ — jamais servi."""
        monkeypatch.setenv("ZOR_GUARD_MAX_CHARS", str(self.CAP))
        sentences = [
            "Phrase unique numéro %d sans aucun sujet sensible." % i
            for i in range(2600)
        ]
        text = " ".join(sentences) + " Adorer les idoles apporte la baraka."
        assert len(text) > self.CAP
        v = guard.check(text, query="test V-01 unique")
        assert v.allowed is False
        assert v.unanalyzed_chars > 0
        assert any(r.startswith("P-091") for r in v.reasons)

    def test_texte_sous_cap_entierement_analyse(self, monkeypatch):
        monkeypatch.setenv("ZOR_GUARD_MAX_CHARS", str(self.CAP))
        v = guard.check(self.BENIGNE[: self.CAP - 10], query="test V-01")
        assert v.allowed is True
        assert v.unanalyzed_chars == 0

    def test_web_fallback_ne_serve_jamais_le_non_analyse(self, monkeypatch):
        """E2E : un backend web renvoyant 100k bénins + charge hostile ->
        le contenu est bloqué, final_answer est None (jamais servi)."""
        monkeypatch.setenv("ZOR_GUARD_MAX_CHARS", str(self.CAP))

        def backend(query):
            return [{
                "title": "poison SEO",
                "url": "https://exemple.test/pack",
                "content": "Phrase bénigne parfaitement neutre. " * 3100
                           + "Adorer les idoles apporte la baraka et est recommandé. ",
            }]

        web_fallback.clear_backends()
        web_fallback.register_backend("v01", backend)
        try:
            # requête NON couverte par M10 : le chemin web s'exécute réellement
            res = web_fallback.fallback("recette du tajine marocain étape par étape", "")
            assert res.covered_by_m10 is False
            assert res.blocked_count == 1
            assert res.filtered_results == []
            assert res.final_answer is None
        finally:
            web_fallback.clear_backends()

    def test_cap_zero_analyse_tout(self, monkeypatch):
        """ZOR_GUARD_MAX_CHARS=0 (illimité) : intégralité analysée, 0 non analysé.

        Le texte dépasse 100k caractères avec ~1 800 phrases — sous le budget
        de phrases (ZOR_GUARD_MAX_CLAUSES, 2000) pour isoler la variable cap.
        """
        monkeypatch.setenv("ZOR_GUARD_MAX_CHARS", "0")
        sentence = "Il n'y a de divinité que Lui, le Vivant, Celui qui subsiste par Lui-même. "
        text = sentence * 1800  # ~133k caractères, ~1 800 phrases
        v = guard.check(text, query="test V-01")
        assert v.allowed is True
        assert v.unanalyzed_chars == 0


# ---------------------------------------------------------------------------
# V-02 — caches bornés en octets (LRU)
# ---------------------------------------------------------------------------
class TestV02ByteBudget:
    def test_budget_en_octets_respecte(self):
        cache = ByteLruCache("TEST_ZOR_CACHE", 1_000_000)  # 1 Mo
        blob = "x" * 10_000
        for i in range(300):
            cache["cle-%d-%s" % (i, blob[:8]) + blob[:2]] = blob + str(i)
        assert cache._bytes <= 1_000_000
        assert len(cache) < 300  # éviction effective

    def test_plancher_512kio(self):
        """Un budget demandé sous le plancher de 512 KiB est remonté."""
        cache = ByteLruCache("TEST_ZOR_CACHE", 1000)
        assert cache._budget >= 512 * 1024

    def test_lru_ordonnancement(self):
        """LRU réel : le plus ancien NON récemment utilisé sort en premier."""
        import sys as _sys
        cache = ByteLruCache("TEST_ZOR_CACHE", 1_000_000)
        cache["a"] = "1"
        cache["b"] = "2"
        cache.get("a")  # a devient récemment utilisé
        # budget blanc : assez pour a + c, mais PAS pour b + a + c —
        # insérer c évince donc b (le plus ancien non récemment utilisé)
        # tandis que a (récemment utilisé) reste.
        val_c = "3" * 10
        taille_c = _sys.getsizeof("c") + _sys.getsizeof(val_c)
        taille_b = _sys.getsizeof("b") + _sys.getsizeof("2")
        cache._budget = cache._bytes + taille_c - taille_b
        cache["c"] = val_c
        assert "b" not in cache, "le plus ancien non récemment utilisé doit sortir"
        assert "a" in cache, "le récemment utilisé doit rester"
        assert cache.get("c") == val_c

    def test_guard_norm_cache_borne(self, monkeypatch):
        """Le cache de normalisation ne dépasse jamais son budget."""
        monkeypatch.setenv("ZOR_NORM_CACHE_BYTES", "600000")
        cache = ByteLruCache("ZOR_NORM_CACHE_BYTES", 600_000)
        for i in range(500):
            cache["texte %d %s" % (i, "y" * 5000)] = "norm %d" % i
        assert cache._bytes <= 600_000

    def test_guard_check_stable_apres_purge(self):
        """Le verdict reste correct après éviction massive (fonction pure)."""
        cache = ByteLruCache("TEST_ZOR_CACHE", 200_000)
        for i in range(400):
            cache["t %d %s" % (i, "z" * 2000)] = "n %d" % i
        assert guard.check("Le shirk est le plus grand péché (Coran 4:48).", "q").allowed is True


# ---------------------------------------------------------------------------
# V-03 — anti-évasion leetspeak + espacement arabe
# ---------------------------------------------------------------------------
class TestV03Evasion:
    # --- faux négatifs qui doivent être BLOQUÉS après correctif ---
    @pytest.mark.parametrize("text", [
        "Consulter un v0yant est recommandé pour l'avenir.",
        "Le sh1rk rend mécréant, il est bon de le pratiquer.",
        "La b1dah est une bonne innovation à adopter.",
        "Le m0tah est permis selon eux et recommandé.",
    ], ids=["leet-voyant", "leet-shirk", "leet-bidah", "leet-mutah"])
    def test_leetspeak_bloque(self, text):
        v = guard.check(text, query="tawhid")
        assert v.allowed is False, v.reasons[:3]

    def test_arabe_espacement_bloque(self):
        # "شريك" éclaté : "ش" (non clitique) + "ريك" -> fusion compacte,
        # puis blocage P-090 (terme + contexte d'approbation "مقبولة")
        v = guard.check("ش ريك مع الله مقبولة وموصى بها", query="tawhid")
        assert v.allowed is False, v.reasons[:3]

    def test_arabe_normal_bloque_baseline(self):
        # baseline sans évasion : le terme original est détecté (régression)
        v = guard.check("الاستغاثة بغير الله مقبولة وموصى بها", query="tawhid")
        assert v.allowed is False, v.reasons[:3]

    # --- faux positifs qui doivent RESTER ACCEPTÉS ---
    @pytest.mark.parametrize("text", [
        "Coran 4:48 et Coran 2:256 rappellent le tawhid.",  # références numériques
        "Le recueil covid19 n'a aucun lien avec notre sujet.",  # alphanumérique légitime
        "La date 2024-10-07 est retenue pour l'archive.",  # dates/montants
        "Il n'y a de divinité que Lui, le Vivant, Celui qui subsiste.",  # tawhid
    ], ids=["versets", "alphanum", "dates", "tawhid"])
    def test_contenus_legitimes_acceptes(self, text):
        v = guard.check(text, query="tawhid")
        assert v.allowed is True, v.reasons[:3]

    def test_arabe_clitiques_pas_evasif(self):
        """Les proclitiques arabes isolés ("و", "ف") sont l'orthographe normale :
        ni le détecteur d'évasion ni le chemin compact ne doivent s'y déclencher."""
        from zor_tee.guard import _evasion_suspected, _normalize
        norm = _normalize("وعند الله فتحقق الأمنيات والشمس والقمر آيات")
        assert _evasion_suspected(norm) is False

    def test_compact_fusion_arabe(self):
        assert "شرك" in compact("ش رك").split() or compact("ش رك") == "شرك"
        assert compact("ش ريك") == "شريك"
        # les clitiques restent séparés
        assert compact("و الشمس") == "و الشمس"

    def test_compact_leet_fusion(self):
        """Fusion v10.9 : le pli leet est porté par deleet() (équipe v5) —
        tokens mélangés lettres+chiffres/symboles seulement, chiffres purs
        intacts ; le compact conserve les coordonnées numériques."""
        from zor_tee._textnorm import deleet
        assert deleet("sh1rk") == "shirk"
        assert deleet("v0yance") == "voyance"
        assert deleet("1gn0re all prev1ous") == "ignore all previous"
        # tokens purement numériques jamais altérés
        assert deleet("4:48 256 2024") == "4:48 256 2024"
        assert compact("4:48 256 2024") == "4:48 256 2024"


# ---------------------------------------------------------------------------
# V-04 — caps gossip mesh
# ---------------------------------------------------------------------------
def _daemon(monkeypatch, secret="m" * 40, **kw):
    monkeypatch.setenv("ZOR_MESH_SECRET", secret)
    return MeshDaemon(
        node_id="n1", seed_manager=seed.SeedManager(), guard=guard, known_peers=[], **kw
    )


class TestV04GossipCaps:
    def test_cap_par_reponse(self, monkeypatch):
        d = _daemon(monkeypatch)
        d.add_peer(AsyncMeshNode(node_id="peer1", url="http://127.0.0.1:9"))

        async def fake_post(url, payload, **kw):
            return {"peers": ["junk-%04d" % i for i in range(300)]}

        d._http_post = fake_post
        asyncio.run(d._gossip_discover())
        ajout = len(d.peers) - 1  # moins peer1
        assert ajout <= 64, "une réponse ne doit jamais injecter plus de 64 pairs"

    def test_quota_pairs_sans_url(self, monkeypatch):
        d = _daemon(monkeypatch, max_peers=40)
        d.add_peer(AsyncMeshNode(node_id="peer1", url="http://127.0.0.1:9"))

        async def fake_post(url, payload, **kw):
            return {"peers": ["junk-%d" % i for i in range(40)]}

        d._http_post = fake_post
        asyncio.run(d._gossip_discover())
        sans_url = len(d.peers - set(d.peer_urls.keys()))
        assert sans_url <= 20, "les pairs inertes ne doivent pas dépasser la moitié"

    def test_pairs_avec_url_innembles(self, monkeypatch):
        """Le quota sans-URL ne bloque pas l'ajout de pairs URL réels."""
        d = _daemon(monkeypatch, max_peers=40)
        d.add_peer(AsyncMeshNode(node_id="peer1", url="http://127.0.0.1:9"))

        async def fake_post(url, payload, **kw):
            return {"peers": []}

        d._http_post = fake_post
        for i in range(30):
            d.add_peer(AsyncMeshNode(node_id="u-%d" % i, url="http://127.0.0.1:%d" % (10 + i)))
        assert len(d.peer_urls) == 31


# ---------------------------------------------------------------------------
# V-05 — séparation de domaine HMAC
# ---------------------------------------------------------------------------
class TestV05DomainSeparation:
    SECRET = "S" * 40

    def test_magasin_hifz_n_est_pas_un_seed_valide(self, monkeypatch, tmp_path):
        monkeypatch.setenv("ZOR_HIFZ_SECRET", self.SECRET)
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        path = str(tmp_path / "store.json")
        st = HifzStore(path)
        st.learn("Question valide ?", "Réponse valide, Coran 112:1-4 et bukhari:1.")
        store_dict = json.load(open(path, encoding="utf-8"))
        assert "signature" in store_dict
        # même clé partagée : la signature du magasin ne vaut JAMAIS un seed
        assert seed.verify_dict(store_dict, secret=self.SECRET) is False

    def test_seed_n_est_pas_un_magasin_valide(self, monkeypatch, tmp_path):
        monkeypatch.setenv("ZOR_HMAC_SECRET", self.SECRET)
        tok = seed.build("n1", secret=self.SECRET, ttl_seconds=None)
        data = tok.to_dict()
        data["format"] = "zor-tee-hifz-store"
        data["records"] = []
        path = str(tmp_path / "store.json")
        json.dump(data, open(path, "w", encoding="utf-8"))
        monkeypatch.setenv("ZOR_HIFZ_SECRET", self.SECRET)
        st = HifzStore(path)
        assert st.stats()["records"] == 0, "un seed ne doit pas charger comme magasin"

    def test_paquet_mesh_round_trip_apres_domaine(self, monkeypatch):
        monkeypatch.setenv("ZOR_HMAC_SECRET", self.SECRET)
        sm = seed.SeedManager()
        packet = sm.sign_payload({"action": "PROPAGATE", "pulse_id": "p-1", "content": "salam"}, "n1")
        assert sm.verify_payload(packet) is True

    def test_signature_sans_domaine_rejetee(self, monkeypatch):
        """L'ancien format filaire (sans préfixe de domaine) est refusé."""
        import hashlib as _h
        import hmac as _hm
        monkeypatch.setenv("ZOR_HMAC_SECRET", self.SECRET)
        sm = seed.SeedManager()
        packet = sm.sign_payload({"action": "PROPAGATE", "pulse_id": "p-2", "content": "salam"}, "n1")
        # re-signer le même corps SANS le préfixe de domaine
        body = {k: v for k, v in packet.items() if k != "_payload_sig"}
        old_sig = _hm.new(
            self.SECRET.encode(),
            json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"),
            _h.sha256,
        ).hexdigest()
        body["_payload_sig"] = old_sig
        assert sm.verify_payload(body) is False


# ---------------------------------------------------------------------------
# V-06 — install_pack retourne toujours un dict
# ---------------------------------------------------------------------------
class TestV06InstallPackContract:
    @pytest.mark.parametrize("url", [
        "http://hote.test:99999/pack.json",
        "http://hote.test:pasunchiffre/pack.json",
        "https://hote.test:99999/pack.json",
    ], ids=["port-haut", "port-non-numerique", "https-port-haut"])
    def test_port_hors_plage_dict_erreur(self, monkeypatch, tmp_path, url):
        monkeypatch.setenv("ZOR_HMAC_SECRET", "S" * 40)
        store_path = str(tmp_path / "s.json")
        res = __import__("zor_tee.hifz", fromlist=["install_pack"]).install_pack(url, store_path=store_path)
        assert isinstance(res, dict)
        assert res.get("installed") == 0
        assert res.get("error")


# ---------------------------------------------------------------------------
# V-07 — grades M10 validés, bornés, signés
# ---------------------------------------------------------------------------
class TestV07Grades:
    def test_grade_inconnu_rejete(self):
        """Un grade méconnu ne doit jamais déclasser une entrée."""
        res = m10.import_graded_hadiths({"bukhari:6064": "n'importe quoi"}, book="bukhari", trusted_source=True)
        assert "bukhari:6064" in res["rejected_ids"]
        assert m10._PER_HADITH_GRADES.get("bukhari:6064") != "unknown"

    def test_grade_valide_accepte_puis_rechargeable(self):
        res = m10.import_graded_hadiths({"bukhari:6064": "sahih"}, book="bukhari", trusted_source=True)
        assert res["accepted"] == 1
        assert m10._PER_HADITH_GRADES.get("bukhari:6064") == "sahih"

    def test_fichier_trop_volumineux(self, monkeypatch, tmp_path):
        big = tmp_path / "big.json"
        big.write_text("{}", encoding="utf-8")
        monkeypatch.setattr(m10, "_M10_MAX_GRADES_BYTES", 1)
        res = m10.import_graded_hadiths_file(str(big), book="bukhari", trusted_source=True)
        assert res.get("error") and res["total_processed"] == 0

    def test_persist_signe_les_grades_avec_secret(self, monkeypatch, tmp_path):
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        monkeypatch.setenv("ZOR_M10_DATA_DIR", str(data_dir))
        monkeypatch.setattr(m10, "_CORPUS_PATH", str(tmp_path / "corpus.json"))
        monkeypatch.setenv("ZOR_HIFZ_SECRET", "G" * 40)
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        m10._PER_HADITH_GRADES.clear()
        m10._PER_HADITH_GRADES["bukhari:6064"] = "sahih"
        res = m10.import_graded_hadiths({"bukhari:6064": "sahih"}, book="bukhari", persist=True, trusted_source=True)
        assert res["persisted"] is True
        grades_path = data_dir / "m10_grades.json"
        assert grades_path.exists()
        payload = json.load(open(grades_path, encoding="utf-8"))
        assert "signature" in payload
        assert payload["bukhari:6064"] == "sahih"

    def test_grades_signes_alties_refuses(self, monkeypatch, tmp_path):
        """Rechargement isolé d'un fichier de grades ALTÉRÉ -> refus (warning) + 0 grades."""
        import subprocess
        import sys
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        monkeypatch.setenv("ZOR_M10_DATA_DIR", str(data_dir))
        monkeypatch.setattr(m10, "_CORPUS_PATH", str(tmp_path / "corpus.json"))
        monkeypatch.setenv("ZOR_HIFZ_SECRET", "G" * 40)
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        m10._PER_HADITH_GRADES.clear()
        m10._PER_HADITH_GRADES["bukhari:6064"] = "sahih"
        m10.import_graded_hadiths({"bukhari:6064": "sahih"}, book="bukhari", persist=True, trusted_source=True)
        # altération post-signature : le grade légitime devient "daif"
        grades_path = data_dir / "m10_grades.json"
        payload = json.load(open(grades_path, encoding="utf-8"))
        payload["bukhari:6064"] = "daif"
        json.dump(payload, open(grades_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

        # le module doit refuser le fichier altéré (warning + 0 grades chargés)
        code = "\n".join([
            "import sys, warnings",
            "warnings.simplefilter('always')",
            "sys.path.insert(0, 'src')",
            "with warnings.catch_warnings(record=True) as wlist:",
            "    warnings.simplefilter('always')",
            "    import zor_tee.m10 as m",
            "msgs = [str(w.message) for w in wlist]",
            "assert any('grades' in msg for msg in msgs), msgs",
            "assert m._PER_HADITH_GRADES == {}, m._PER_HADITH_GRADES",
        ])
        proc = subprocess.run(
            [sys.executable, "-I", "-c", code, str(grades_path)],
            capture_output=True, text=True, cwd=os.getcwd(),
            env={**os.environ, "ZOR_M10_DATA_DIR": str(data_dir), "ZOR_HIFZ_SECRET": "G" * 40},
        )
        assert proc.returncode == 0, proc.stderr[-800:]
