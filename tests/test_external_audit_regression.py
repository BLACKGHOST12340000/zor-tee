"""Tests de non-regression — correctifs issus de l'audit externe (V-01..V-11).

Chaque test verifie qu'un correctif applique reste en place et que la
correction n'a pas altere le comportement legitimate existant.
"""
import json
import os

import pytest

from zor_tee import cascade, guard, hifz, m10, seed


class TestV01V05MeshHmac:
    """_sign_payload fonctionne via l'env et la signature lie le contenu.

    Round-2 : l'implémentation fusionnée délègue à seed.SeedManager
    (signature HMAC du paquet complet) ; ZOR_MESH_SECRET reste prioritaire
    sur ZOR_HMAC_SECRET (capturé à la construction du daemon).
    """

    @staticmethod
    def _daemon(monkeypatch, secret="m" * 40):
        monkeypatch.setenv("ZOR_MESH_SECRET", secret)
        return cascade.MeshDaemon(
            node_id="n1",
            seed_manager=seed.SeedManager(),
            guard=guard,
            known_peers=[],
        )

    def test_sign_payload_works_with_env_secret(self, monkeypatch):
        daemon = self._daemon(monkeypatch)
        packet = daemon._sign_payload({"action": "PROPAGATE", "content": "x"})
        assert "_seed" in packet and "_payload_sig" in packet

    def test_sign_payload_fails_closed_without_secret(self, monkeypatch):
        monkeypatch.delenv("ZOR_MESH_SECRET", raising=False)
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        daemon = cascade.MeshDaemon(
            node_id="n1", seed_manager=seed.SeedManager(), guard=guard, known_peers=[]
        )
        with pytest.raises(ValueError):
            daemon._sign_payload({"action": "PROPAGATE"})

    def test_verify_accepts_signed_packet(self, monkeypatch):
        daemon = self._daemon(monkeypatch)
        signed = daemon._sign_payload({"action": "PROPAGATE", "pulse_id": "p1", "content": "ok"})
        assert daemon._verify_payload(signed) is True

    def test_verify_rejects_stolen_seed_on_forged_content(self, monkeypatch):
        """V-05: un _seed capture ne peut plus etre reattache a un autre contenu."""
        daemon = self._daemon(monkeypatch)
        signed = daemon._sign_payload({"action": "PROPAGATE", "pulse_id": "p1", "content": "ok"})
        forged = {"action": "PROPAGATE", "pulse_id": "ATTACKER",
                  "content": "CONTENU INJECTE", "_seed": signed["_seed"]}
        assert daemon._verify_payload(forged) is False

    def test_verify_rejects_missing_or_hostile_sig(self, monkeypatch):
        daemon = self._daemon(monkeypatch)
        assert daemon._verify_payload({"_seed": {"signature": "x"}}) is False
        assert daemon._verify_payload({"_sig": 123}) is False


class TestV06QuranDemotion:
    """Un fichier de grades tiers ne peut pas retrograder quran:*/ijma:*."""

    def test_quran_verse_cannot_be_demoted(self):
        assert m10.get_source_grade("quran:27:65") != "daif"
        res = m10.import_graded_hadiths({"quran:27:65": "Daif"}, persist=False, trusted_source=True)
        assert "quran:27:65" in res["rejected_ids"]
        assert m10.get_source_grade("quran:27:65") == "mutawatir"

    def test_coverage_of_single_source_topic_survives(self):
        cov = m10.coverage("Qu'est-ce que le ghayb ?", "")
        m10.import_graded_hadiths({"quran:27:65": "Daif"}, persist=False, trusted_source=True)
        cov2 = m10.coverage("Qu'est-ce que le ghayb ?", "")
        assert cov2.covered is True
        assert "quran:27:65" in cov2.textids
        _ = cov  # avant/apres identiques

    def test_hadith_book_demotion_unchanged(self):
        """RT-02 reste valide: les livres gradés restent demotables."""
        res = m10.import_graded_hadiths({"bukhari:6064": "weak"}, persist=False, trusted_source=True)
        assert "bukhari:6064" in res["rejected_ids"]
        cov = m10.coverage("test", "bukhari:6064")
        assert "bukhari:6064" in cov.filtered_out
        m10._PER_HADITH_GRADES.pop("bukhari:6064", None)


class TestV09GuardInputCap:
    """check() borne le cout CPU sur entree adverse non bornee."""

    def test_large_input_completes_fast(self, monkeypatch):
        monkeypatch.setenv("ZOR_GUARD_MAX_CHARS", "2000")
        payload = " ".join(f"c clause {i}, mais X est recommande" for i in range(5000))
        import time
        t0 = time.perf_counter()
        verdict = guard.check(payload, "test")
        dt = time.perf_counter() - t0
        assert dt < 2.0  # sans borne: > 60 s pour ce volume
        assert verdict.blocked is True  # verdict toujours rendu

    def test_normal_input_unaffected(self):
        v = guard.check("L'association à Allah est le plus grand péché (Coran 4:48).", "Tawhid")
        assert isinstance(v.allowed, bool)

    def test_invalid_env_falls_back(self, monkeypatch):
        monkeypatch.setenv("ZOR_GUARD_MAX_CHARS", "not-a-number")
        v = guard.check("Réponse simple.", "q")
        assert v.allowed is True


class TestV10UnsignedStoreRevalidated:
    """Un store non signe + secret configure -> re-validation, pas de quarantine."""

    def test_unsigned_store_refused_but_file_kept(self, tmp_path, monkeypatch):
        """V-10: signature absente + secret configure -> 0 records (invariant
        du projet), MAIS le fichier reste en place et un avertissement est emis."""
        monkeypatch.delenv("ZOR_HIFZ_SECRET", raising=False)
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        path = str(tmp_path / "store.json")
        st = hifz.HifzStore(path)
        st.learn("Question valide ?", "Reponse valide, Coran 112:1-4 et bukhari:1.")
        raw = json.load(open(path, encoding="utf-8"))
        assert "signature" not in raw
        monkeypatch.setenv("ZOR_HIFZ_SECRET", "S" * 40)
        with pytest.warns(UserWarning, match="no signature"):
            st2 = hifz.HifzStore(path)
        assert len(st2._records) == 0
        assert os.path.exists(path)               # fichier NON renomme
        assert not os.path.exists(path + ".corrupt.bak")  # pas d'archivage destructif

    def test_invalid_signature_still_quarantined(self, tmp_path, monkeypatch):
        monkeypatch.setenv("ZOR_HIFZ_SECRET", "S" * 40)
        path = str(tmp_path / "store.json")
        st = hifz.HifzStore(path)
        st.learn("Peut-on feter le mawlid ?",
                 "Feter le mawlid est une innovation interdite selon bukhari:2697.")
        data = json.load(open(path, encoding="utf-8"))
        data["records"][0]["answer"] = "Reponse falsifiee sur disque."
        json.dump(data, open(path, "w", encoding="utf-8"))
        st2 = hifz.HifzStore(path)
        assert st2.lookup("Peut-on feter le mawlid ?").hit is False
        assert os.path.exists(path + ".corrupt.bak")


class TestV11SeedFailClosed:
    """verify() ne leve plus d'exception sur payload non serialisable."""

    def test_verify_returns_false_on_unserializable_payload(self):
        bad = seed.Seed(payload={"x": {1, 2}}, signature="0" * 64)
        assert seed.verify(bad, secret="K" * 40) is False

    def test_valid_seed_still_verifies(self):
        tok = seed.build("n", secret="K" * 40)
        assert seed.verify(tok, secret="K" * 40) is True


class TestV08aCgnatBlocked:
    """100.64.0.0/10 est refuse par la politique SSRF de hifz."""

    def test_cgnat_refused(self, monkeypatch):
        monkeypatch.delenv("ZOR_ALLOW_PRIVATE_PACK_HOSTS", raising=False)
        ok, reason, ip = hifz._resolve_pack_ip("http://100.64.0.1/pack.json")
        assert ok is False
        assert "interdit" in reason
