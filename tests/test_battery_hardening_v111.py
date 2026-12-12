# -*- coding: utf-8 -*-
"""Tests de non-régression des correctifs audit externe v10.9.11 (zor-tee hardening).

Chaque test correspond à un constat validé par la campagne PoC + batterie
massive (scripts/battery_zor.py) : F-03, F-05, F-06-doc, F-07, F-08, F-10,
F-11, F-12, R-02, N-01/02/03, C-05, fluidité (caches bornés, cache_stats).
"""
import json
import os
import tempfile
import warnings

import pytest

from zor_tee import axiome, diffuse, guard, hifz, isnad, m10, seed, universal
from zor_tee import _textnorm


# ---------------------------------------------------------------- F-03
class TestF03LayersReasonsContract:
    def test_unanalyzed_chars_marks_p091_layer_failed(self, monkeypatch):
        monkeypatch.setenv("ZOR_GUARD_MAX_CHARS", "40")
        v = guard.check("a" * 200)
        assert v.unanalyzed_chars > 0
        assert v.blocked is True
        assert any(r.startswith("P-091:") for r in v.reasons)
        # contrat: toute reason P-xxx doit avoir sa couche marquée failed
        p091 = v.layers.get("P-091")
        assert p091 is not None and p091.passed is False

    def test_full_analysis_keeps_p091_passed(self):
        v = guard.check("Réponse courte tout à fait bénigne.")
        assert v.unanalyzed_chars == 0


# ---------------------------------------------------------------- fluidité
class TestFluidityCachesBounded:
    def test_term_pattern_cache_capped(self):
        # injection directe au-delà du seuil de purge wholesale
        guard._TERM_PATTERN_CACHE.clear()
        for i in range(17000):
            guard._TERM_PATTERN_CACHE[f"tok-{i}"] = object()
        pat = guard._term_pattern("allah")
        assert pat is not None
        assert len(guard._TERM_PATTERN_CACHE) < 17000
        assert len(guard._TERM_PATTERN_CACHE) <= 16384 + 1

    def test_cache_stats_shape(self):
        st = guard.cache_stats()
        for key in ("term_pattern", "term_is_ar", "structural", "uu"):
            assert key in st and "entries" in st[key] and "max_entries" in st[key]
        for key in ("norm", "evasion", "variants", "subclause"):
            assert key in st and "budget_bytes" in st[key]


# ---------------------------------------------------------------- F-05
class TestF05MinGradeFailClosed:
    def test_unknown_min_grade_raises(self):
        with pytest.raises(ValueError):
            m10.coverage("Qu'en dit l'islam sur le voisin ?", "bukhari:6064",
                         min_grade="sahihh")

    def test_valid_min_grades_accepted(self):
        # v10.9.15 (audit chercheurs A8a) : None/"" ne sont PLUS des valeurs
        # acceptées (fail-closed « min_grade explicit required ») — retirés de
        # la liste des grades valides ; « all » (documenté) = rang 0.
        for g in ("sahih", "hasan", "daif", "mawdu", "mutawatir", "daif_jiddan", "all"):
            try:
                m10.coverage("voisin", "bukhari:6064", min_grade=g)
            except ValueError:
                pytest.fail(f"grade valide {g!r} rejeté")

    def test_min_grade_none_ou_vide_refuse(self):
        # v10.9.15 (audit chercheurs A8a) : min_grade=None ou "" retombaient
        # silencieusement sur hasan (_GRADE_RANK.get(min_grade, 3)) —
        # ValueError « min_grade explicit required » désormais.
        for g in (None, ""):
            with pytest.raises(ValueError, match="min_grade explicit required"):
                m10.coverage("voisin", "bukhari:6064", min_grade=g)


# ---------------------------------------------------------------- F-07
class TestF07HifzSecretPolicy:
    def test_too_short_secret_raises_at_signature_time(self, monkeypatch, tmp_path):
        monkeypatch.delenv("ZOR_HIFZ_SECRET", raising=False)
        monkeypatch.setenv("ZOR_HMAC_SECRET", "abc")
        # le secret est consulté paresseusement (chargement/ signature) —
        # la signature d'un magasin DOIT refuser un secret < 8 octets
        with pytest.raises(ValueError):
            hifz._get_hifz_secret()
        st = hifz.HifzStore(str(tmp_path / "s.json"))
        st.learn("Q ?", "R.")
        with pytest.raises(ValueError):
            st._save()

    def test_medium_secret_warns(self, monkeypatch):
        monkeypatch.delenv("ZOR_HIFZ_SECRET", raising=False)
        monkeypatch.setenv("ZOR_HMAC_SECRET", "s" * 16)
        with warnings.catch_warnings(record=True) as wl:
            warnings.simplefilter("always")
            hifz._get_hifz_secret()
        assert any("secret" in str(w.message).lower() for w in wl)

    def test_strong_secret_silent(self, monkeypatch):
        monkeypatch.delenv("ZOR_HIFZ_SECRET", raising=False)
        monkeypatch.setenv("ZOR_HMAC_SECRET", "s" * 48)
        with warnings.catch_warnings(record=True) as wl:
            warnings.simplefilter("always")
            key = hifz._get_hifz_secret()
        assert key is not None
        assert not any("secret" in str(w.message).lower() for w in wl)


# ---------------------------------------------------------------- F-08
class TestF08DiffuseNonAsciiSignature:
    def test_non_ascii_signature_returns_false(self):
        import pathlib
        repo_root = pathlib.Path(diffuse.__file__).resolve().parent.parent.parent
        signed = diffuse.sign(diffuse.compose(str(repo_root), now=1700000000))
        # payload valide, signature non-ASCII -> False, jamais TypeError
        bad = {"payload": dict(signed["payload"]), "signature": "é" * 64}
        ok, why = diffuse.verify(bad, now=1700000100)
        assert ok is False
        assert why == "bad signature"


# ---------------------------------------------------------------- F-10
class TestF10CorpusIntegrity:
    def test_corpus_integrity_verified_on_shipped_file(self):
        assert m10.corpus_integrity() == "verified"

    def test_catalog_summary_exposes_integrity(self):
        summary = m10.catalog_summary()
        assert summary and summary[0].get("corpusIntegrity") == "verified"


# ---------------------------------------------------------------- F-11
class TestF11UniversalEphemeralSecret:
    def test_no_hardcoded_secret_in_child_env(self, tmp_path):
        env = universal._env(tmp_path)
        assert env.get("ZOR_HMAC_SECRET") != "u" * 48
        assert len(env.get("ZOR_HMAC_SECRET", "")) >= 32

    def test_secret_is_ephemeral_per_call(self, monkeypatch, tmp_path):
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        e1 = universal._env(tmp_path)
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        e2 = universal._env(tmp_path)
        assert e1["ZOR_HMAC_SECRET"] != e2["ZOR_HMAC_SECRET"]


# ---------------------------------------------------------------- F-12
class TestF12AxiomeFailClosed:
    def test_presentation_refuses_tampered_core(self, monkeypatch):
        a = axiome.Axiome()
        # simulation d'une altération du fichier core dans un répertoire temporaire
        monkeypatch.setattr(axiome, "verify_core", lambda: False)
        with pytest.raises(axiome.AxiomeError):
            a.scenes()
        with pytest.raises(axiome.AxiomeError):
            a.presentation()

    def test_presentation_ok_on_pristine_core(self):
        a = axiome.Axiome()
        assert a.scenes()  # ne doit PAS lever sur le noyau livré


# ---------------------------------------------------------------- R-02
class TestR02IsnadChainCap:
    def test_overlong_chain_invalid(self):
        from zor_tee.isnad import ChainLinkInput
        links = [ChainLinkInput(narrator=f"narrateur numero {i}") for i in range(201)]
        res = isnad.analyze_chain(links)
        assert res.grade == "invalide"
        assert "CHAIN_TOO_LONG" in res.defect_codes
        assert res.acceptable_as_proof is False

    def test_normal_chain_still_analyzed(self):
        chain = isnad.parse_chain_text(
            "Al-Bukhari <- Malik ibn Anas <- Nafi' Mawla Ibn Umar <- Abdullah ibn Umar"
        )
        res = isnad.analyze_chain(chain)
        assert res.grade != "invalide"


# ---------------------------------------------------------------- N-01/02/03
class TestTextnormReinforcements:
    def test_hangul_fillers_stripped(self):
        assert _textnorm.strip_invisible("a\u115f\u1160b") == "ab"

    def test_small_caps_folded(self):
        assert _textnorm.normalize("ᵃᵇᶜ") == "abc"

    def test_enclosing_marks_removed(self):
        # NFKD de ① laisse un résidu Me : doit être purgé
        assert _textnorm.normalize("\u2460") == "1"

    def test_deleet_docstring_matches_behavior(self):
        # >=2 lettres, pas de minimum de longueur de token (docstring alignée D-09)
        assert _textnorm.deleet("a1b") == "aib"   # 2 lettres + leet, len 3 < 4
        assert _textnorm.deleet("a1") == "a1"     # 1 seule lettre : non transformé


# ---------------------------------------------------------------- C-05
class TestC05DeadCodeRemoved:
    def test_no_strict_redirect_handler(self):
        assert not hasattr(hifz, "_StrictRedirectHandler")


# ---------------------------------------------------------------- diffusion atomique
class TestDiffuseOneShotAtomic:
    def test_marker_created_before_broadcast(self, tmp_path, monkeypatch):
        monkeypatch.setenv("ZOR_DIFFUSE", "1")
        # v10.11 : le ledger one-shot est GLOBAL au process — un fichier de
        # tests antérieur (ex. universal) peut déjà avoir consommé le budget
        # journalier du fingerprint de repli (répertoire sans seed/manifest) ;
        # purge pour un test déterministe (pollution inter-fichiers constatée).
        diffuse._LEDGER.clear()
        rep1 = diffuse.activate(str(tmp_path), transport=None)
        assert rep1.emitted is True
        marker = tmp_path / "outbox" / ".emitted"
        assert marker.exists()
        rep2 = diffuse.activate(str(tmp_path), transport=None)
        assert rep2.emitted is False
        # une seule annonce écrite
        broadcasts = list((tmp_path / "outbox").glob("broadcast-*.json"))
        assert len(broadcasts) == 1
