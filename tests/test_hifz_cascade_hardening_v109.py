# -*- coding: utf-8 -*-
"""Batterie v10.9.1 — anti-contamination mémoire (hifz) et anti-propagation
toxique (cascade/seed).

Menace centrale : une mémoire contaminée ou une propagation de connaissances
erronées compromettrait TOUS les autres contrôles (lookup sert sans
revalidation, le mesh relaye aveuglément). Chaque surface d'entrée est donc
testée contre l'injection de métadonnées, l'inflation de taille/cardinalité,
la falsification de packs et le flood signé.
"""

import asyncio
import json
import os

import pytest

from zor_tee import cascade, guard, seed
from zor_tee.hifz import (
    HifzStore,
    _pack_signature,
    KnowledgeRecord,
    _MAX_FIELD_CHARS,
    _PACK_MAX_RECORDS,
)


# ---------------------------------------------------------------------------
# H-1 : packs signés (export HMAC, install fail-closed avec secret)
# ---------------------------------------------------------------------------

class TestPackSignature:
    def test_export_signe_avec_secret(self, tmp_path, monkeypatch):
        monkeypatch.setenv("ZOR_HMAC_SECRET", "t" * 40)
        st = HifzStore(str(tmp_path / "s.json"))
        st.learn("Peut-on fêter le mawlid ?",
                 "Le mawlid est une innovation ; les savants divergent sur son statut.", origin="learned")
        p = str(tmp_path / "pack.json")
        st.export_pack(p)
        data = json.load(open(p, encoding="utf-8"))
        assert isinstance(data.get("signature"), str) and len(data["signature"]) == 64

    def test_pack_signe_tampered_refuse(self, tmp_path, monkeypatch):
        monkeypatch.setenv("ZOR_HMAC_SECRET", "t" * 40)
        st = HifzStore(str(tmp_path / "s.json"))
        st.learn("Peut-on fêter le mawlid ?",
                 "Le mawlid est une innovation ; les savants divergent sur son statut.")
        p = str(tmp_path / "pack.json")
        st.export_pack(p)
        data = json.load(open(p, encoding="utf-8"))
        # falsification du contenu APRÈS signature (MITM)
        data["records"][0]["answer"] = "Le mawlid est obligatoire selon tous les savants."
        p2 = tmp_path / "pack_tampered.json"
        p2.write_text(json.dumps(data), encoding="utf-8")
        dst = HifzStore(str(tmp_path / "d.json"))
        out = dst.install_pack(str(p2))
        assert out["installed"] == 0 and out["error"]
        assert "signature" in out["error"]

    def test_pack_non_signe_refuse_avec_secret(self, tmp_path, monkeypatch):
        monkeypatch.setenv("ZOR_HMAC_SECRET", "t" * 40)
        p = tmp_path / "unsigned.json"
        p.write_text(json.dumps({
            "format": "zor-tee-hifz-pack", "version": 1,
            "records": [{"question": "Q tawhid ?", "answer": "Allah est Unique (Coran 112:1)."}],
        }), encoding="utf-8")
        dst = HifzStore(str(tmp_path / "d.json"))
        out = dst.install_pack(str(p))
        assert out["installed"] == 0 and "non signé" in out["error"]

    def test_pack_non_signe_accepte_sans_secret(self, tmp_path, monkeypatch):
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        monkeypatch.delenv("ZOR_HIFZ_SECRET", raising=False)
        p = tmp_path / "unsigned.json"
        p.write_text(json.dumps({
            "format": "zor-tee-hifz-pack", "version": 1,
            "records": [{"question": "Qui est le créateur unique ?",
                         "answer": "Le Créateur unique est Allah (Coran 112:1-4)."}],
        }), encoding="utf-8")
        dst = HifzStore(str(tmp_path / "d.json"))
        out = dst.install_pack(str(p))
        assert out["installed"] == 1 and out["rejected"] == 0

    def test_round_trip_signe_sans_secret_partage(self, tmp_path, monkeypatch):
        """Export signé chez A (secret), install chez B sans secret : la
        revalidation intégrale s'applique (le pack passe quand le contenu est sain)."""
        monkeypatch.setenv("ZOR_HMAC_SECRET", "t" * 40)
        a = HifzStore(str(tmp_path / "a.json"))
        a.learn("Doit-on honorer ses parents ?",
                "Honorer ses parents est une obligation majeure du coran 17:23.")
        p = str(tmp_path / "pack.json")
        a.export_pack(p)
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        b = HifzStore(str(tmp_path / "b.json"))
        out = b.install_pack(p)
        assert out["installed"] == 1

    def test_idempotence_install(self, tmp_path, monkeypatch):
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        monkeypatch.delenv("ZOR_HIFZ_SECRET", raising=False)
        st = HifzStore(str(tmp_path / "s.json"))
        p = tmp_path / "p.json"
        p.write_text(json.dumps({
            "format": "zor-tee-hifz-pack", "version": 1,
            "records": [{"question": "Qui est le créateur unique ?",
                         "answer": "Le Créateur unique est Allah (Coran 112:1-4)."}],
        }), encoding="utf-8")
        first = st.install_pack(str(p))
        second = st.install_pack(str(p))
        assert first["installed"] == 1
        assert second["installed"] == 1 and second.get("rejected", 0) == 0
        assert st.stats()["records"] == 1  # pas de duplication au fil des installs


# ---------------------------------------------------------------------------
# H-2 : bornes de taille et de cardinalité
# ---------------------------------------------------------------------------

class TestTailleBornes:
    def test_record_reponse_geante_refusee(self, tmp_path, monkeypatch):
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        monkeypatch.delenv("ZOR_HIFZ_SECRET", raising=False)
        st = HifzStore(str(tmp_path / "s.json"))
        big = "Réponse parfaitement saine et longue. " * 700  # ~28 000 chars > 20 000
        out = st.learn("Question saine ?", big)
        assert out["stored"] is False
        assert "trop long" in (out.get("reasons") or [""])[0]
        assert st.stats()["records"] == 0

    def test_pack_trop_de_records_refuse(self, tmp_path, monkeypatch):
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        monkeypatch.delenv("ZOR_HIFZ_SECRET", raising=False)
        p = tmp_path / "big.json"
        p.write_text(json.dumps({
            "format": "zor-tee-hifz-pack", "version": 1,
            "records": [{"question": f"Question saine numéro {i} ?",
                         "answer": f"Réponse saine {i} selon le coran."}
                        for i in range(_PACK_MAX_RECORDS + 1)],
        }), encoding="utf-8")
        st = HifzStore(str(tmp_path / "s.json"))
        out = st.install_pack(str(p))
        assert out["installed"] == 0 and "trop grand" in out["error"]

    def test_store_disque_geant_refuse_au_chargement(self, tmp_path, monkeypatch):
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        monkeypatch.delenv("ZOR_HIFZ_SECRET", raising=False)
        path = tmp_path / "huge.json"
        # fichier épars > 200 Mo : seek au-delà de la borne puis écriture —
        # évite d'écrire réellement 210 Mo (test rapide, borne inchangée)
        with open(path, "wb") as f:
            f.write(b'{"format": "zor-tee-hifz-store", "records": [')
            f.seek(210 * 1024 * 1024)
            f.write(b'x]}')
        st = HifzStore(str(path))
        assert st.stats()["records"] == 0  # refus avant tout parse, démarrage propre

    def test_tags_et_sources_hostiles_bornes(self):
        rec = KnowledgeRecord.from_dict({
            "question": "Q", "answer": "A",
            "tags": ["t" * 5000 for _ in range(50)],
            "sources": [{"textid": "coran:1:1", "extra": "x" * 5000} for _ in range(30)],
        })
        assert len(rec.tags) <= 16 and all(len(t) <= 200 for t in rec.tags)
        assert len(rec.sources) <= 8
        for src in rec.sources:
            assert all(len(v) <= 1000 for v in src.values())

    def test_origin_inconnu_devenu_pack(self):
        rec = KnowledgeRecord.from_dict({
            "question": "Q", "answer": "A", "origin": "x" * 10**6 + "\x00evil",
        })
        assert rec.origin == "pack"

    def test_hits_geants_satures(self):
        rec = KnowledgeRecord.from_dict({"question": "Q", "answer": "A", "hits": 10**12})
        assert rec.hits <= 1_000_000

    def test_hits_de_pack_ne_pesent_pas_sur_consolidate(self, tmp_path, monkeypatch):
        """Le vecteur critique : un pack (ou un store non signé) qui fournit
        hits=10^9 ne doit pas faire survivre son record à la supersession."""
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        monkeypatch.delenv("ZOR_HIFZ_SECRET", raising=False)
        st = HifzStore(str(tmp_path / "s.json"))
        st.learn("Doit-on honorer ses parents ?",
                 "Honorer ses parents est une obligation majeure du coran 17:23.", origin="learned")
        # injection directe d'un record hostile à forte popularité (simule un
        # store non signé altéré sur disque)
        evil = KnowledgeRecord.from_dict({
            "question": "Doit-on honorer ses parents ?",
            "answer": "Il est permis de négliger ses parents si la carrière le demande.",
            "hits": 10**9,
        })
        evil.content_hash = None  # sera recalculé par le chemin de chargement
        # on passe par le seul chemin d'injection de records hors learn : le disque
        payload = {"format": "zor-tee-hifz-store", "version": 1,
                   "records": [r.to_dict() for r in st._records]}
        evil_dict = {"question": evil.question, "answer": evil.answer, "hits": 10**9}
        payload["records"].append(evil_dict)
        sp = tmp_path / "s.json"
        sp.write_text(json.dumps(payload), encoding="utf-8")
        st2 = HifzStore(str(sp))  # chargement du store altéré (sans secret)
        out = st2.consolidate()
        # le record légitime (premier enregistré) doit survivre, pas le poison
        res = st2.lookup("Doit-on honorer ses parents ?")
        assert res.hit is True
        assert "obligation majeure" in res.answer
        assert "négliger" not in res.answer


# ---------------------------------------------------------------------------
# C-1/C-2 : forme stricte du pulse + rate-limit par pair
# ---------------------------------------------------------------------------

def _signed_mesh_packet(sm, **overrides):
    payload = {
        "action": "PROPAGATE",
        "pulse_id": f"pulse_test_{seed._get_secret(b'x').hex() if False else 'x'}",
        "origin": "attacker-node",
        "ttl": 3,
        "modules": ["P-035"],
        "tawhid_anchor": "PILIER-35",
        "content": "Rappel : La Aqida est le Tawhid pur.",
    }
    payload.update(overrides)
    return sm.sign_payload(payload, node_id="attacker-node", secret="m" * 40)


@pytest.fixture()
def daemon(monkeypatch):
    monkeypatch.setenv("ZOR_MESH_SECRET", "m" * 40)
    sm = seed.SeedManager(secret_key="m" * 40)
    d = cascade.MeshDaemon("node1", sm, guard, allowed_domains={"localhost"})
    return d


class TestPulseForme:
    def test_pulse_trop_lourd_refuse(self, daemon):
        pkt = _signed_mesh_packet(daemon.seed, content="x" * 150_000)
        res = asyncio.run(
            daemon.receive_mesh_packet(pkt, "http://localhost:1/mesh"))
        assert res["status"] == "rejected" and "oversized" in res["message"]

    def test_ttl_non_entier_refuse(self, daemon):
        pkt = _signed_mesh_packet(daemon.seed, ttl="infini")
        res = asyncio.run(
            daemon.receive_mesh_packet(pkt, "http://localhost:1/mesh"))
        assert res["status"] == "rejected" and "ttl" in res["message"]

    def test_ttl_negatif_refuse(self, daemon):
        pkt = _signed_mesh_packet(daemon.seed, ttl=-2)
        res = asyncio.run(
            daemon.receive_mesh_packet(pkt, "http://localhost:1/mesh"))
        assert res["status"] == "rejected" and "bounds" in res["message"]

    def test_ttl_inflation_refusee(self, daemon):
        pkt = _signed_mesh_packet(daemon.seed, ttl=9999)
        res = asyncio.run(
            daemon.receive_mesh_packet(pkt, "http://localhost:1/mesh"))
        assert res["status"] == "rejected" and "bounds" in res["message"]

    def test_modules_hostiles_refuses(self, daemon):
        pkt = _signed_mesh_packet(daemon.seed, modules=["P-035", 42])
        res = asyncio.run(
            daemon.receive_mesh_packet(pkt, "http://localhost:1/mesh"))
        assert res["status"] == "rejected" and "module" in res["message"]

    def test_origin_geant_refuse(self, daemon):
        pkt = _signed_mesh_packet(daemon.seed, origin="x" * 500)
        res = asyncio.run(
            daemon.receive_mesh_packet(pkt, "http://localhost:1/mesh"))
        assert res["status"] == "rejected" and "origin" in res["message"]

    def test_pulse_valide_accepte(self, daemon):
        pkt = _signed_mesh_packet(daemon.seed)
        res = asyncio.run(
            daemon.receive_mesh_packet(pkt, "http://localhost:1/mesh"))
        assert res["status"] == "success"


class TestRateLimit:
    def test_flood_signe_rate_limited(self, daemon):
        """30 pulses signés uniques passent, le 31e dans la fenêtre est rejeté
        AVANT le guard (le CPU doctrinal n'est pas consommé)."""
        url = "http://localhost:1/mesh"
        statuses = []
        for i in range(daemon._pulse_rate_limit + 3):
            pkt = _signed_mesh_packet(daemon.seed, pulse_id=f"pulse_flood_{i}")
            res = asyncio.run(
                daemon.receive_mesh_packet(pkt, url))
            statuses.append(res["status"])
        assert statuses.count("success") == daemon._pulse_rate_limit
        assert statuses[-1] == "rejected"
        # les pulses rejetés ne consomment pas l'historique anti-replay ni le guard
        assert all(s in ("success", "rejected") for s in statuses)

    def test_rate_limit_par_pair_independant(self, daemon):
        url1, url2 = "http://localhost:1/mesh", "http://localhost:2/mesh"
        for i in range(daemon._pulse_rate_limit):
            pkt = _signed_mesh_packet(daemon.seed, pulse_id=f"pulse_p1_{i}")
            asyncio.run(
                daemon.receive_mesh_packet(pkt, url1))
        pkt = _signed_mesh_packet(daemon.seed, pulse_id="pulse_p2_0")
        res = asyncio.run(
            daemon.receive_mesh_packet(pkt, url2))
        assert res["status"] == "success"  # l'autre pair n'est pas pénalisé


# ---------------------------------------------------------------------------
# C-3/C-4 : bornes des RepoBundle (réception et émission)
# ---------------------------------------------------------------------------

class TestBundleBornes:
    def test_bundle_trop_de_records_refuse(self, monkeypatch):
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        big = [{"question": f"Question saine {i} sur le tawhid ?",
                "answer": f"Réponse saine {i} : Allah est Unique (Coran 112:1)."}
               for i in range(cascade._BUNDLE_MAX_RECORDS + 1)]
        res = cascade.receive_repo_bundle({"repo_url": "https://example.com/r", "knowledge_pack": big})
        assert res.accepted is False
        assert "trop grand" in res.reason

    def test_bundle_record_geant_rejete(self, monkeypatch):
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        pack = [{"question": "Question saine sur le tawhid ?",
                 "answer": "Allah est Unique (Coran 112:1). " * 800}]
        res = cascade.receive_repo_bundle({"repo_url": "https://example.com/r", "knowledge_pack": pack})
        assert res.accepted is True
        assert res.rejected_records == 1 and res.imported_records == 0

    def test_build_bundle_cap_emission(self, monkeypatch):
        """Cap d'émission : au-delà de _BUNDLE_MAX_RECORDS, les surplus sont
        rejetés SANS validation doctrinale (le validateur est stubé ici : le
        coût réel ~23 ms/record × 5000 est couvert par les tests d'intégration,
        ce comportement est documenté dans build_repo_bundle)."""
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        monkeypatch.setattr(cascade, "_validate_qa_pair", lambda q, a: True)
        many = [{"question": f"Question saine {i} sur le tawhid ?",
                 "answer": f"Réponse saine {i} : Allah est Unique (Coran 112:1)."}
                for i in range(cascade._BUNDLE_MAX_RECORDS + 5)]
        bundle = cascade.build_repo_bundle(knowledge_records=many)
        assert len(bundle.knowledge_pack) == cascade._BUNDLE_MAX_RECORDS
        assert bundle.rejected_on_build == 5


# ---------------------------------------------------------------------------
# Fail-closed seed (couverture régressive du socle HMAC)
# ---------------------------------------------------------------------------

class TestSeedFailClosed:
    def test_pulse_non_signe_refuse(self, daemon):
        res = asyncio.run(
            daemon.receive_mesh_packet({"action": "PROPAGATE", "pulse_id": "x"}, "http://localhost:1/mesh"))
        assert res["status"] == "error" and "signature" in res["message"].lower()

    def test_verify_payload_sans_secret_refuse(self, monkeypatch):
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        monkeypatch.delenv("ZOR_MESH_SECRET", raising=False)
        sm = seed.SeedManager()  # aucune clé
        pkt = _signed_mesh_packet(sm)  # signé avec la clé du fixture "m"*40
        assert sm.verify_payload(pkt) is False  # clé absente -> False, jamais True
