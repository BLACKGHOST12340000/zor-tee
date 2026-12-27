# -*- coding: utf-8 -*-
"""v10.9.15 — tests de régression des correctifs « chercheurs » (A8-A12, B10-B11, B14).

Couvre : D1/D2/D4 (m10 min_grade + invalid_ref_lock hadiths), D3 (grades sans
signature + secret), D5 (gate noyau axiome), D6 (semantics coercition),
D7 (dna), D9b/c (compact_report coercition), D11-D13 (CLI), D14 (__all__),
D15 (pyproject version). D8/D10 (plan + isolation verify-cli) sont couverts
par tests/test_universal.py et les scripts ciblés de l'agent de correction.
"""
import json
import os
import re
import subprocess
import tempfile
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
ROOT = Path(__file__).resolve().parent.parent

from zor_tee import m10, dna, semantics, axiome, universal  # noqa: E402


# ---------------------------------------------------------------- D1 (A8a)
class TestD1MinGradeExplicite:
    @pytest.mark.parametrize("mg", [None, ""])
    def test_none_et_vide_refuses(self, mg):
        with pytest.raises(ValueError, match="min_grade explicit required"):
            m10.coverage("intention", "bukhari:1", min_grade=mg)

    def test_typo_refuse_et_valides_acceptes(self):
        with pytest.raises(ValueError):
            m10.coverage("intention", "bukhari:1", min_grade="sahihh")
        for g in ("sahih", "hasan", "mutawatir", "daif", "mawdu", "all"):
            m10.coverage("intention", "bukhari:1", min_grade=g)

    def test_all_rang_zero(self):
        r = m10.coverage("Sunan ad-Darimi", "darimi:210", min_grade="all")
        assert r.covered is True


# ---------------------------------------------------------------- D2 (A8b)
class TestD2ImportMinGradeValide:
    def test_import_typo_refuse(self):
        with pytest.raises(ValueError):
            m10.import_graded_hadiths({"bukhari:1": "Sahih"}, min_grade="sahih_typo", trusted_source=True)

    def test_import_none_refuse(self):
        with pytest.raises(ValueError, match="min_grade explicit required"):
            m10.import_graded_hadiths({"bukhari:1": "Sahih"}, min_grade=None, trusted_source=True)

    def test_import_file_valide_avant_lecture(self):
        with pytest.raises(ValueError):
            m10.import_graded_hadiths_file("/tmp/inexistant_v10915.json",
                                           min_grade="sahih_typo", trusted_source=True)

    def test_import_all_accepte(self):
        res = m10.import_graded_hadiths({"abudawud:882001": "Sahih"}, min_grade="all", trusted_source=True)
        assert res["accepted"] == 1
        m10._PER_HADITH_GRADES.pop("abudawud:882001", None)
        m10._VALID_TEXTIDS.discard("abudawud:882001")


# ---------------------------------------------------------------- D4 (A8d)
class TestD4VerrouHadithNumerique:
    def test_ref_hadith_hors_corpus_lock(self):
        r = m10.coverage("intention", "bukhari:99999")
        assert r.covered is False
        assert r.invalid_ref_lock is True
        assert "bukhari:99999" in r.filtered_out

    def test_citations_generiques_pas_de_lock(self):
        for rep in ("bukhari", "selon muslim, sans numéro précis", "Bukhari et Muslim rapportent"):
            r = m10.coverage("intention", rep)
            assert r.covered is True and r.invalid_ref_lock is False, rep

    def test_mixte_reference_valide_pas_de_lock(self):
        r = m10.coverage("intention", "bukhari:99999 et aussi bukhari:1")
        assert r.covered is True and r.invalid_ref_lock is False

    def test_refs_connues_et_hors_catalogue(self):
        assert m10.coverage("intention", "bukhari:1-3").invalid_ref_lock is False
        assert m10.coverage("intention", "ibnmajah:4195").invalid_ref_lock is False  # ref faible connue
        assert m10.coverage("intention", "notes:12").invalid_ref_lock is False  # préfixe hors catalogue
        assert m10.coverage("intention", "muslim:999999999").invalid_ref_lock is True


# ---------------------------------------------------------------- D3 (A8c)
class TestD3GradesSansSignature:
    PROBE = (
        "import json,sys,warnings\n"
        "sys.path.insert(0, %r)\n"
        "with warnings.catch_warnings(record=True) as wlist:\n"
        "    warnings.simplefilter('always')\n"
        "    from zor_tee import m10\n"
        "print(json.dumps({'grades': sorted(m10._PER_HADITH_GRADES.items()),"
        " 'warns': [str(x.message) for x in wlist]}))\n"
    ) % str(ROOT / "src")

    def _run_import(self, td, secret=None):
        env = dict(os.environ)
        env.pop("ZOR_HIFZ_SECRET", None)
        env.pop("ZOR_HMAC_SECRET", None)
        if secret:
            env["ZOR_HIFZ_SECRET"] = secret
        env["ZOR_M10_DATA_DIR"] = str(td)
        env["PYTHONPATH"] = str(ROOT / "src")
        out = subprocess.run([sys.executable, "-B", "-c", self.PROBE],
                             env=env, capture_output=True, text=True)
        return json.loads(out.stdout.strip().splitlines()[-1])

    def test_trois_modes(self, tmp_path):
        import hashlib
        import hmac
        gf = tmp_path / "m10_grades.json"
        payload = {"abudawud:771": "hasan"}
        gf.write_text(json.dumps(payload), encoding="utf-8")
        # sans secret → comportement historique conservé
        data = self._run_import(tmp_path)
        assert dict(data["grades"]).get("abudawud:771") == "hasan"
        # avec secret, sans signature → REFUS fail-closed (table vide)
        data = self._run_import(tmp_path, secret="s" * 40)
        assert data["grades"] == []
        assert any("A8c" in w or "sans signature" in w for w in data["warns"])
        # avec secret, fichier signé → chargé
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        sig = hmac.new(b"s" * 40, b"zor-tee/m10-grades/v1\x00" + canonical.encode("utf-8"),
                       hashlib.sha256).hexdigest()
        gf.write_text(json.dumps(dict(payload, signature=sig)), encoding="utf-8")
        data = self._run_import(tmp_path, secret="s" * 40)
        assert dict(data["grades"]).get("abudawud:771") == "hasan"


# ---------------------------------------------------------------- D5 (A10)
class TestD5GateNoyauAxiome:
    def test_gate_sur_noyau_altere(self, tmp_path):
        core = json.loads((ROOT / "src" / "zor_tee" / "axiome_core.json").read_text(encoding="utf-8"))
        core["noyau_creation"]["versets"][0]["traduction"] = "TEXTURE ALTEREE A10"
        tampered = tmp_path / "axiome_core.json"
        tampered.write_text(json.dumps(core, ensure_ascii=False), encoding="utf-8")
        real = axiome._CORE_PATH
        axiome._CORE_PATH = str(tampered)
        try:
            assert axiome.verify_core() is False          # capteur honnête, ne lève pas
            assert axiome.boot_report()["core_verified"] is False
            with pytest.raises(axiome.AxiomeError):
                axiome.load_core()
            with pytest.raises(axiome.AxiomeError):
                axiome.Axiome().core()
            with pytest.raises(axiome.AxiomeError):
                axiome.session_prelude()
            with pytest.raises(axiome.AxiomeError):
                axiome.Axiome().scenes()
        finally:
            axiome._CORE_PATH = real
        assert axiome.verify_core() is True
        assert len(axiome.Axiome().core()["noyau_creation"]["versets"]) == 15
        assert axiome.session_prelude()["axiome_first"] is True

    def test_gate_honnete(self):
        # le gate lit l'état RÉEL du fichier embarqué (verify_core), pas un cache
        assert callable(axiome._require_core_integrity)
        assert axiome.Axiome._require_core_integrity.__module__ == "zor_tee.axiome"


# ---------------------------------------------------------------- D6 (A9b)
class TestD6SemanticsCoercition:
    def test_int_ne_leve_pas(self):
        v = semantics.check(123, 456)
        assert isinstance(v, semantics.SemanticVerdict) and v.allowed is True

    def test_none_et_conteneurs(self):
        assert semantics.check(None, None).allowed is True
        assert isinstance(semantics.check(["a"], {"b": 1}), semantics.SemanticVerdict)

    def test_blocage_conserve(self):
        v = semantics.check("les règles religieuses s'adaptent à chaque époque moderne", 123)
        assert v.allowed is False and v.rule == "R4-relativisme-normatif"


# ---------------------------------------------------------------- D7 (A12)
class TestD7DnaValidations:
    def test_a_chosen_rejected_identiques(self):
        with pytest.raises(ValueError, match="identiques"):
            dna.build_dpo_pair("Q", "même réponse", "même réponse", ["quran:2:256"])
        with pytest.raises(ValueError):
            dna.build_dpo_pair("Q", "  Réponse A  ", "réponse a", [])

    def test_b_source_ids_none_coercition(self):
        p = dna.build_dpo_pair("Q", "Réponse A", "Réponse B", None,
                               config=dna.DNAConfig(gate_p035=False))
        assert p is not None and p.chosen_source_ids == []

    def test_c_compute_direction_types(self):
        with pytest.raises(TypeError):
            dna.compute_direction("abc", [{"d": 1}])
        with pytest.raises(TypeError):
            dna.compute_direction([], "abc")
        with pytest.raises(TypeError):
            dna.compute_direction(3, [])
        d = dna.compute_direction(None, None)
        assert d["direction_score"] == 0.0 and d["stable"] is False
        assert dna.compute_direction([1, 2, 3], [4])["direction_score"] == 0.75


# ---------------------------------------------------------------- D8 (B10a)
class TestD8GroupesUniversels:
    def test_groupes_manquants_presents(self):
        files = set()
        for _gid, fs in universal._TEST_GROUPS:
            files.update(fs.split())
        for f in ("tests/test_antiamnesia.py", "tests/test_rag.py",
                  "tests/test_battery_hardening_v111.py", "tests/test_audit_v2_stress.py",
                  "tests/test_universal.py"):
            assert f in files, f
        missing = [f for f in files if not (ROOT / f).exists()]
        assert not missing, missing

    def test_plan_borne_et_chronologique(self):
        steps = universal.plan(90)
        ids = [s["id"] for s in steps]
        assert 8 <= len(steps) <= 20
        assert len(set(ids)) == len(ids)
        pytest_ids = [s["id"] for s in steps if s["kind"] == "pytest"]
        original_ids = [i for i in pytest_ids if not i.startswith("pytest-extra-")]
        assert original_ids[-3:] == ["pytest-universal", "pytest-audit-stress", "pytest-antiamnesia-rag"]
        assert all(i.startswith("pytest-extra-") for i in pytest_ids[len(original_ids):])


# ---------------------------------------------------------------- D9 (B10a/b/c)
class TestD9AtomiqueEtCoercition:
    def test_compact_report_etats_degeneres(self):
        for bad in (None, [], "x", 42):
            r = universal.compact_report(bad)
            assert r["tool"] == "zor-tee-universal" and "verdict" in r and "steps" in r

    def test_ecriture_etat_atomique(self, tmp_path, monkeypatch):
        sp = tmp_path / "state.json"
        monkeypatch.setattr(universal.subprocess, "run",
                            lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "3 passed", ""))
        calls = []
        orig = os.replace
        monkeypatch.setattr(os, "replace", lambda s, d: (calls.append(d), orig(s, d))[1])
        rep = universal.run(repo_root=str(ROOT), state_path=str(sp), reset=True)
        assert rep["verdict"] in ("PASS", "PARTIAL", "FAIL")
        assert len(calls) >= len(universal.plan(90))
        assert not [p for p in tmp_path.iterdir() if p.name.endswith(".tmp")]
        st = json.loads(sp.read_text(encoding="utf-8"))
        assert len(st["steps"]) == len(universal.plan(90))


# ---------------------------------------------------------------- D10 (B10e)
class TestD10VerifyCliIsole:
    def test_verify_cli_cwd_temporaire(self, tmp_path, monkeypatch):
        cwds = []
        orig = subprocess.run

        def spy(cmd, cwd=None, **kw):
            cwds.append(cwd)
            return subprocess.CompletedProcess(cmd, 0, "3 passed", "")

        monkeypatch.setattr(universal.subprocess, "run", spy)
        universal.run(repo_root=str(ROOT), state_path=str(tmp_path / "state.json"), reset=True)
        temp_root = Path(tempfile.gettempdir()).resolve()
        assert any(c and Path(c).resolve().parent == temp_root
                   and not Path(c).resolve().is_relative_to(tmp_path.resolve())
                   and not Path(c).resolve().is_relative_to(ROOT.resolve())
                   for c in cwds), cwds
        assert not (ROOT / "outbox").exists()

    def test_verify_cli_reel_sans_outbox_dans_le_depot(self, tmp_path):
        # exécution réelle de l'étape verify-cli uniquement (budget court)
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT / "src")
        env.setdefault("ZOR_HMAC_SECRET", "a" * 40)
        with __import__("tempfile").TemporaryDirectory(prefix="zor-v10915-") as td:
            p = subprocess.run([sys.executable, "-m", "zor_tee.cli", "verify"], cwd=td,
                               env=env, capture_output=True, text=True, timeout=300)
            assert p.returncode == 0, p.stdout[-400:] + p.stderr[-200:]
            # v10.11 (audit externe F-1) : le CLI écrit désormais son outbox dans
            # son PROPRE répertoire temporaire éphémère — plus aucune trace dans
            # le cwd du sous-processus, et encore moins dans le dépôt.
            assert not (Path(td) / "outbox").exists()
        assert not (ROOT / "outbox").exists()


# ---------------------------------------------------------------- D11 (B11a)
class TestD11RagIngestBorne:
    def test_ingest_fichier_borne(self, tmp_path, capsys):
        from zor_tee import cli
        big = tmp_path / "big.txt"
        big.write_text("x" * 250_000, encoding="utf-8")
        rc = cli._cmd_rag(["ingest", "--file", str(big), "--source", "s"])
        assert rc == 1
        assert "refusé" in capsys.readouterr().out

    def test_ingest_nominal(self, tmp_path, capsys):
        from zor_tee import cli
        f = tmp_path / "ok.txt"
        f.write_text("Le riba est interdit. " * 50, encoding="utf-8")
        rc = cli._cmd_rag(["ingest", "--file", str(f), "--source", "test-doc"])
        assert rc == 0
        assert "accepted=" in capsys.readouterr().out


# ---------------------------------------------------------------- D12 (B11b)
class TestD12BroadcastRobuste:
    def test_argument_long_message_propre(self, capsys):
        from zor_tee import cli
        rc = cli._cmd_broadcast(["a" * 100_000])
        assert rc == 1
        err = capsys.readouterr().err
        assert "trop long" in err and "Traceback" not in err

    def test_oserror_interceptee(self, monkeypatch, capsys):
        from zor_tee import cli
        from zor_tee import diffuse
        def boom(root=None, transport=None):
            raise OSError("[Errno 36] File name too long: 'aaaa...'")
        monkeypatch.setattr(diffuse, "activate", boom)
        rc = cli._cmd_broadcast(["chemin_normal"])
        assert rc == 1
        assert "Erreur broadcast" in capsys.readouterr().err


# ---------------------------------------------------------------- D13 (B11c/d)
class TestD13ArgsEtVersion:
    def test_verify_arg_inconnu_refuse(self, capsys):
        from zor_tee import cli
        old = sys.argv
        sys.argv = ["zor-tee", "verify", "--wat"]
        try:
            rc = cli.main()
        finally:
            sys.argv = old
        assert rc == 1
        err = capsys.readouterr().err
        assert "unknown argument ignored: --wat" in err

    def test_seed_arg_inconnu_refuse(self, capsys):
        from zor_tee import cli
        old = sys.argv
        sys.argv = ["zor-tee", "seed", "--wat"]
        try:
            rc = cli.main()
        finally:
            sys.argv = old
        assert rc == 1

    def test_flag_inconnu_averti_sans_bloquer(self, capsys, monkeypatch):
        from zor_tee import cli
        from zor_tee import universal
        monkeypatch.setattr(universal, "run",
                            lambda **kw: {"verdict": "PASS", "steps": [], "steps_done": 0,
                                          "steps_total": 1, "ok": 0, "failed": 0})
        old = sys.argv
        sys.argv = ["zor-tee", "universal", "--wat", "--budget", "90"]
        try:
            rc = cli.main()
        finally:
            sys.argv = old
        assert rc == 0
        assert "unknown argument ignored: --wat" in capsys.readouterr().err

    def test_version(self, capsys):
        from zor_tee import cli
        from zor_tee import __version__
        old = sys.argv
        for flag in ("--version", "-V"):
            sys.argv = ["zor-tee", flag]
            try:
                rc = cli.main()
            finally:
                pass
            assert rc == 0
            assert __version__ in capsys.readouterr().out
        sys.argv = old


# ---------------------------------------------------------------- D14 (B14)
class TestD14AllComplet:
    EXPECTED = {
        "diffuse_compose", "diffuse_sign", "diffuse_verify", "diffuse_activate",
        "diffuse_relay_for", "register_diffuse_transport",
        "universal_plan", "universal_run", "universal_compact_report", "universal_load_state",
        "Axiome", "Scene", "AxiomeError", "load_core", "core_digest", "verify_core",
        "boot_sequence", "boot_report", "session_prelude", "PINNED_CORE_SHA256",
        "register_nli_backend",
        "axiome", "cascade", "dna", "hifz", "isnad", "m10", "manhaj",
        "rag", "seed", "tafakkur", "universal", "web_fallback",
        "antiamnesia", "diffuse", "semantics",
    }

    def test_36_noms_dans_all(self):
        import zor_tee
        assert self.EXPECTED <= set(zor_tee.__all__)
        assert len(self.EXPECTED) == 36

    def test_tous_les_noms_resolvent(self):
        import zor_tee
        for name in zor_tee.__all__:
            assert hasattr(zor_tee, name), name

    def test_import_etoile(self):
        out = subprocess.run(
            [sys.executable, "-B", "-c",
             "import sys; sys.path.insert(0, %r); from zor_tee import *; "
             "print('OK', Axiome, universal_plan, diffuse_compose, m10)"
             % str(ROOT / "src")],
            capture_output=True, text=True)
        assert out.returncode == 0 and out.stdout.startswith("OK"), out.stderr[-300:]


# ---------------------------------------------------------------- D15
def test_pyproject_version():
    # v10.9.16 (audit ZOR, A8) : le test épinglait la version littérale
    # "10.9.15" — chaque bump cassait le test et laissait la possibilité
    # d'une divergence __init__/pyproject. Il vérifie désormais la
    # COHÉRENCE des deux sources de vérité de version.
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'^version = "([^"]+)"', text, re.MULTILINE)
    assert m is not None, "pyproject.toml: clé version introuvable"
    init_src = (ROOT / "src" / "zor_tee" / "__init__.py").read_text(encoding="utf-8")
    m2 = re.search(r'__version__ = "([^"]+)"', init_src)
    assert m2 is not None, "__init__.py: __version__ introuvable"
    assert m.group(1) == m2.group(1), (
        f"divergence de version : pyproject={m.group(1)} vs __init__={m2.group(1)}"
    )
