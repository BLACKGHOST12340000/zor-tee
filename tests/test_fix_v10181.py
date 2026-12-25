# -*- coding: utf-8 -*-
"""Tests de régression v10.18.1 — audit complet du dépôt.

Chaque test verrouille un fix de l'audit : deux directions quand c'est
pertinent (le comportement corrigé ET le comportement historique préservé).
"""

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from zor_tee import cli  # noqa: E402
from zor_tee import guard, tafsir, terrain, web_fallback  # noqa: E402

Q_HORS_DOMAINE = "fumer est-il permis ?"
Q_COUVERT = "Est-il permis de souhaiter Joyeux Noël ?"
RESULTATS = [{"url": "https://islamqa.info/en/answers/947", "title": "avis",
              "content": "It is permissible provided that it does not involve endorsing."}]


def _run_cli(monkeypatch, capsys, argv):
    """Appelle cli.main() avec sys.argv simulé ; retourne (code, out, err)."""
    monkeypatch.setattr(sys, "argv", ["zor-tee"] + argv)
    code = cli.main()
    captured = capsys.readouterr()
    return code, captured.out, captured.err


# --------------------------------------------------------------------- A3 CLI ikhtilaf
class TestIkhtilafCliArgs:
    """v10.18.1 : les trois formes d'arguments donnent le MÊME appairage
    question/chemin — avant le fix, « --resultats f q » échangeait les deux."""

    def test_question_puis_resultats(self, monkeypatch, capsys, tmp_path):
        f = tmp_path / "res.json"
        f.write_text(json.dumps(RESULTATS), encoding="utf-8")
        code, out, _err = _run_cli(monkeypatch, capsys,
                                   ["ikhtilaf", Q_COUVERT, "--resultats", str(f)])
        payload = json.loads(out)
        assert payload["question"] == Q_COUVERT
        assert payload["avis"][0]["url"] == "https://islamqa.info/en/answers/947"

    def test_resultats_puis_question(self, monkeypatch, capsys, tmp_path):
        # la forme qui échangeait question et chemin avant v10.18.1
        f = tmp_path / "res.json"
        f.write_text(json.dumps(RESULTATS), encoding="utf-8")
        code, out, _err = _run_cli(monkeypatch, capsys,
                                   ["ikhtilaf", "--resultats", str(f), Q_COUVERT])
        payload = json.loads(out)
        assert payload["question"] == Q_COUVERT
        assert payload["avis"][0]["url"] == "https://islamqa.info/en/answers/947"

    def test_resultats_egal(self, monkeypatch, capsys, tmp_path):
        f = tmp_path / "res.json"
        f.write_text(json.dumps(RESULTATS), encoding="utf-8")
        code, out, _err = _run_cli(monkeypatch, capsys,
                                   ["ikhtilaf", Q_COUVERT, "--resultats=" + str(f)])
        payload = json.loads(out)
        assert payload["question"] == Q_COUVERT

    def test_positionnel_puis_positionnel(self, monkeypatch, capsys, tmp_path):
        f = tmp_path / "res.json"
        f.write_text(json.dumps(RESULTATS), encoding="utf-8")
        code, out, _err = _run_cli(monkeypatch, capsys,
                                   ["ikhtilaf", Q_COUVERT, str(f)])
        payload = json.loads(out)
        assert payload["question"] == Q_COUVERT

    def test_resultats_sans_valeur_refuse(self, monkeypatch, capsys):
        code, _out, err = _run_cli(monkeypatch, capsys,
                                   ["ikhtilaf", Q_COUVERT, "--resultats"])
        assert code == 1 and "usage:" in err

    def test_json_profond_message_proprie(self, monkeypatch, capsys, tmp_path):
        # RecursionError désormais contrôlé — pas de traceback nu.
        f = tmp_path / "deep.json"
        f.write_text("[" * 60000 + "]" * 60000, encoding="utf-8")
        code, _out, err = _run_cli(monkeypatch, capsys,
                                   ["ikhtilaf", Q_COUVERT, "--resultats", str(f)])
        assert code == 1
        assert "Erreur ikhtilaf" in err and "Traceback" not in err


# --------------------------------------------------------------------- A2 aide
class TestHelpComplete:
    """v10.18.1 : l'aide reflète la surface CLI réelle (12 commandes)."""

    _COMMANDES = ("verify", "guard", "seed", "import-m10", "axiome", "broadcast",
                  "universal", "report", "antiamnesia", "rag", "ikhtilaf", "ancrage", "m10-library", "m10-evidence")

    def test_help_liste_toutes_les_commandes(self, monkeypatch, capsys):
        code, out, _err = _run_cli(monkeypatch, capsys, ["--help"])
        assert code == 0
        for cmd in self._COMMANDES:
            assert cmd in out, f"commande absente de l'aide : {cmd}"

    def test_help_usage_ligne_complete(self, monkeypatch, capsys):
        _code, out, _err = _run_cli(monkeypatch, capsys, ["-h"])
        # la ligne d'usage annonce TOUTES les commandes (dérive v10.18.0 : 8/12)
        ligne_usage = out.splitlines()[0]
        for cmd in ("ikhtilaf", "ancrage", "antiamnesia", "rag"):
            assert cmd in ligne_usage


# --------------------------------------------------------------------- A5 ancrage
class TestAncragePrioriteEnv:
    """v10.18.1 : DATA_DIR PRIME sur ANCRAGE_DIR (ordre docstring rétabli —
    un seul registre chaîné quand les deux variables sont posées)."""

    def test_data_dir_prime(self, monkeypatch, tmp_path):
        d_data = tmp_path / "data"
        d_ancr = tmp_path / "ancrage"
        d_data.mkdir()
        d_ancr.mkdir()
        monkeypatch.setenv("ZOR_TERRAIN_DATA_DIR", str(d_data))
        monkeypatch.setenv("ZOR_TERRAIN_ANCRAGE_DIR", str(d_ancr))
        from zor_tee.ancrage import Ancrage, repertoire_etat
        assert repertoire_etat() == str(d_data)
        assert Ancrage().rep == str(d_data)

    def test_ancrage_dir_seul_toujours_honore(self, monkeypatch, tmp_path):
        # direction 2 : l'isolement de test par ANCRAGE_DIR (sans DATA_DIR)
        # reste valide — aucun comportement historique cassé.
        d_ancr = tmp_path / "ancrage_seul"
        d_ancr.mkdir()
        monkeypatch.delenv("ZOR_TERRAIN_DATA_DIR", raising=False)
        monkeypatch.setenv("ZOR_TERRAIN_ANCRAGE_DIR", str(d_ancr))
        from zor_tee.ancrage import Ancrage
        assert Ancrage().rep == str(d_ancr)


# --------------------------------------------------------------------- A4 exports
class TestExportsPaquet:
    """v10.18.1 : terrain et tafsir accessibles au niveau du paquet — tous
    les noms de __all__ se résolvent (audit D14 prolongé)."""

    def test_terrain_tafsir_presents(self):
        import zor_tee
        assert hasattr(zor_tee, "terrain")
        assert hasattr(zor_tee, "tafsir")
        assert zor_tee.terrain is terrain
        assert zor_tee.tafsir is tafsir

    def test_all_entierement_resolu(self):
        import zor_tee
        manquants = [n for n in zor_tee.__all__ if not hasattr(zor_tee, n)]
        assert manquants == []


# --------------------------------------------------------------------- A10 backends
class TestIkhtilafBackendPrecedence:
    """v10.18.1 : le contrat « backends > search_fn » s'applique aussi au
    mode ZOR_IKHTILAF=1 (avant : deux chemins, deux backends différents)."""

    def setup_method(self):
        web_fallback.clear_backends()

    def teardown_method(self):
        web_fallback.clear_backends()

    def test_backends_preferred_sur_search_fn(self, monkeypatch):
        monkeypatch.setenv("ZOR_IKHTILAF", "1")

        def backend(q):
            return [{"url": "https://islamqa.info/backend-a", "content": "permis"}]

        def search_fn(q):
            return [{"url": "https://islamqa.info/searchfn-b", "content": "permis"}]

        web_fallback.register_backend("probe", backend)
        res = web_fallback.fallback(Q_COUVERT, search_fn=search_fn)
        urls = [a["url"] for a in res.ikhtilaf["avis"]]
        assert "https://islamqa.info/backend-a" in urls
        assert "https://islamqa.info/searchfn-b" not in urls

    def test_search_fn_sans_backend_inchange(self, monkeypatch):
        # direction 2 : sans backends enregistrés, search_fn reste utilisé.
        monkeypatch.setenv("ZOR_IKHTILAF", "1")

        def search_fn(q):
            return [{"url": "https://islamqa.info/searchfn-b", "content": "permis"}]

        res = web_fallback.fallback(Q_COUVERT, search_fn=search_fn)
        urls = [a["url"] for a in res.ikhtilaf["avis"]]
        assert "https://islamqa.info/searchfn-b" in urls

    def test_backend_en_panne_ne_tombe_pas(self, monkeypatch):
        # un backend qui lève est absorbé (mêmes règles que le chemin historique)
        monkeypatch.setenv("ZOR_IKHTILAF", "1")

        def backend_ko(q):
            raise RuntimeError("panne")

        def backend_ok(q):
            return [{"url": "https://islamqa.info/ok-c", "content": "permis"}]

        web_fallback.register_backend("ko", backend_ko)
        web_fallback.register_backend("ok", backend_ok)
        res = web_fallback.fallback(Q_COUVERT, search_fn=None)
        urls = [a["url"] for a in res.ikhtilaf["avis"]]
        assert "https://islamqa.info/ok-c" in urls

    def test_sans_backend_ni_search_fn_chemin_historique(self, monkeypatch):
        # ni backend ni search_fn : le mode ikhtilaf ne s'active pas —
        # chemin historique. Question hors M10 → aucun résultat de web →
        # statut explicite « aucun_resultat » (6a).
        monkeypatch.setenv("ZOR_IKHTILAF", "1")
        res = web_fallback.fallback(Q_HORS_DOMAINE)
        assert res.statut == "aucun_resultat"
        assert res.ikhtilaf is None


# --------------------------------------------------------------------- A7 couches
class TestComptageCouches:
    """v10.18.1 : le moteur exécute 19 couches P-* + SEM — les documents
    « 18 couches » sont alignés sur la réalité mesurée."""

    def test_19_couches_plus_sem(self):
        v = guard.check("Allah est Unique. Coran 4:48 et Bukhari confirment.", "Tawhid")
        p_layers = [k for k in v.layers if k.startswith("P-")]
        assert len(p_layers) == 19
        assert "SEM" in v.layers
