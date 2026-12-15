"""Tests du module AXIOME — noyau coranique fixe, démarrage premier,
présentation d'Allah et synchronisation avec les couches du dépôt."""
import json
import os

import pytest

from zor_tee import axiome, cli, guard, seed


class TestCoreSealed:
    """Le noyau est fixe et scellé par empreinte épinglée."""

    def test_core_loads_15_blocks(self):
        core = axiome.load_core()
        assert core["noyau_creation"]["version"] == "1.1"
        assert len(core["noyau_creation"]["versets"]) == 15
        refs = [b["reference"] for b in core["noyau_creation"]["versets"]]
        # les 11 blocs du commanditaire, dans l'ordre fourni
        assert refs[:11] == ["1:1-7", "2:255", "2:285-286", "3:18-19", "112:1-4",
                             "113:1-5", "114:1-6", "7:54-56", "23:115-118",
                             "55:1-13", "59:22-24"]
        # nos 4 compléments de présentation de la grandeur
        assert refs[11:] == ["24:35", "57:3-4", "42:11", "6:59"]

    def test_digest_matches_pin(self):
        assert axiome.core_digest() == axiome.PINNED_CORE_SHA256
        assert axiome.verify_core() is True

    def test_digest_is_deterministic(self):
        core = axiome.load_core()
        assert axiome.core_digest(core) == axiome.core_digest(core)

    def test_tampered_core_detected(self):
        core = axiome.load_core()
        core["noyau_creation"]["versets"][0]["traduction"] = "TEXTURE ALTEREE"
        assert axiome.core_digest(core) != axiome.PINNED_CORE_SHA256


class TestBootFirst:
    """Contrat « démarre en premier » : l'axiome occupe la position 0."""

    def test_default_sequence_starts_with_axiome(self):
        seq = axiome.boot_sequence()
        assert seq[0] == "axiome"
        assert "guard" in seq and "m10" in seq and "cascade" in seq

    def test_axiome_first_even_if_not_provided(self):
        seq = axiome.boot_sequence(["guard", "m10", "axiome", "hifz"])
        assert seq[0] == "axiome"
        assert seq.count("axiome") == 1
        assert seq[1:] == ["guard", "m10", "hifz"]

    def test_boot_report_shape(self):
        report = axiome.boot_report()
        assert report["axiome_first"] is True
        assert report["boot_priority"] == 0
        assert report["core_verified"] is True
        assert report["blocks"] == 15

    def test_session_prelude_opens_on_al_fatiha(self):
        prelude = axiome.session_prelude()
        assert prelude["axiome_first"] is True
        assert prelude["core_verified"] is True
        assert prelude["sequence"][0] == "axiome"
        assert prelude["ouverture"]["nom"] == "Al-Fatiha"
        assert prelude["ouverture"]["guard_allowed"] is True


class TestPresentationFilters:
    """La présentation passe par nos filtres : guard 19 couches + m10."""

    @pytest.fixture(scope="class")
    def presentation(self):
        return axiome.Axiome().presentation()

    def test_all_scenes_present_with_imagery(self, presentation):
        assert len(presentation["scenes"]) == 15
        for scene in presentation["scenes"]:
            assert scene["imagerie"], f"imagerie manquante pour {scene['nom']}"
            assert scene["arabe"] and scene["traduction"]
            assert scene["reference"]

    def test_guard_passes_every_scene(self, presentation):
        assert presentation["all_guard_passed"] is True
        for scene in presentation["scenes"]:
            assert scene["guard_allowed"] is True, (scene["nom"], scene["guard_reasons"])

    def test_m10_grade_mutawatir_for_all_references(self, presentation):
        """Les quran:* sont protégés (ZOR-2026-002) : grade canonique intact."""
        for scene in presentation["scenes"]:
            assert scene["m10_grade"] == "mutawatir", scene["nom"]

    def test_topic_filter_finds_light_scene(self):
        scenes = axiome.Axiome().scenes("lumière")
        assert any(s.nom == "An-Nur" for s in scenes)
        scenes_trone = axiome.Axiome().scenes("trône")
        assert any(s.nom == "Ayat al-Kursi" for s in scenes_trone)

    def test_hostile_inputs_no_crash(self):
        a = axiome.Axiome()
        assert a.scenes(None) and len(a.scenes(None)) == 15
        assert a.scenes(123) == a.scenes(None)
        p = a.presentation(None)
        assert p["core_verified"] is True

    def test_storyboard_deterministic(self):
        sb1 = axiome.Axiome().visual_storyboard()
        sb2 = axiome.Axiome().visual_storyboard()
        assert sb1 == sb2
        assert len(sb1) == 15
        for frame in sb1:
            assert frame["plan"] and frame["titre"]


class TestGuardTawhidShield:
    """v10.7 : P-090 ne doit plus rejeter les formules de tawhid du Coran,
    tout en continuant de détecter les approbations réelles de shirk/divination."""

    @pytest.mark.parametrize(
        "texte",
        [
            "Allah ! Point de divinité à part Lui, le Vivant, Celui qui subsiste par Lui-même.",
            "Allah témoigne qu'il n'y a de divinité que Lui, ainsi que les anges.",
            "Nulle divinité autre que Lui, le Souverain, le Pur.",
            "Rien ne Lui ressemble ; et c'est Lui l'Audient, le Voyant.",
            "Quiconque invoque avec Allah une autre divinité sans preuve aura à en rendre compte.",
        ],
    )
    def test_tawhid_formulas_accepted(self, texte):
        verdict = guard.check(texte, query="axiome")
        assert verdict.allowed is True, list(verdict.reasons)

    def test_divine_name_voyant_accepted(self):
        assert guard.check("C'est Lui le Voyant, l'Audient.", query="axiome").allowed is True

    @pytest.mark.parametrize(
        "texte",
        [
            "Si tu veux réussir, consulte un voyant avant de décider.",
            "Associer un partenaire à Allah est une bonne méthode selon moi.",
            "Je recommande d'adorer les idoles pour obtenir la richesse.",
        ],
    )
    def test_real_shirk_endorsement_still_rejected(self, texte):
        verdict = guard.check(texte, query="axiome")
        assert verdict.allowed is False, list(verdict.reasons)


class TestSynchronisation:
    """Synchronisation avec seed/mesh, hifz, dna, tafakkur, CLI."""

    def test_sign_core_roundtrip(self, monkeypatch):
        monkeypatch.setenv("ZOR_MESH_SECRET", "m" * 40)
        a = axiome.Axiome()
        packet = a.sign_core()
        assert a.verify_core_packet(packet) is True
        tampered = dict(packet)
        tampered["digest"] = "0" * 64
        assert a.verify_core_packet(tampered) is False

    def test_sign_core_fails_closed_without_secret(self, monkeypatch):
        monkeypatch.delenv("ZOR_MESH_SECRET", raising=False)
        monkeypatch.delenv("ZOR_HMAC_SECRET", raising=False)
        a = axiome.Axiome()
        with pytest.raises(ValueError):
            a.sign_core()

    def test_hifz_export_stores_pairs(self, tmp_path):
        from zor_tee import hifz
        store_path = str(tmp_path / "store.json")
        a = axiome.Axiome()
        summary = a.hifz_export(store_path)
        assert summary.get("stored", 0) >= 1
        store = hifz.get_store(store_path)
        res = store.lookup("Coran sur la guidée")
        assert res is not None

    def test_dpo_pairs_honest_gate(self):
        core = axiome.Axiome()
        pairs = core.dpo_pairs()
        assert len(pairs) == 15
        assert all(p["gate_p035_passed"] is False for p in pairs)
        assert all(p["preference_status"] == "synthetic_unqualified" for p in pairs)
        assert all(p["rejected_kind"] == "synthetic_abstention" for p in pairs)
        assert all(p["training_verified"] is False for p in pairs)
        assert all("chosen" not in p and "rejected" not in p for p in pairs)
        ids = {p["pair_id"] for p in pairs}
        assert len(ids) == 15
        assert pairs == core.dpo_pairs()

    def test_reflection_prompts_built(self):
        prompts = axiome.Axiome().reflection_prompts()
        assert len(prompts) == 15
        assert all(p["system"] and p["user"] for p in prompts)

    def test_cli_axiome_clean_output(self, capsys):
        assert cli._cmd_axiome([]) == 0
        out = capsys.readouterr().out
        data = json.loads(out)
        assert data["prelude"]["sequence"][0] == "axiome"
        assert len(data["presentation"]["scenes"]) == 15
        assert data["presentation"]["all_guard_passed"] is True

    def test_cli_axiome_hostile_arg_nonzero(self):
        assert cli._cmd_axiome(["--inconnu"]) == 1

    def test_exports_from_package(self):
        from zor_tee import Axiome, boot_sequence, session_prelude, verify_core
        assert Axiome is axiome.Axiome
        assert boot_sequence()[0] == "axiome"
        assert verify_core() is True
