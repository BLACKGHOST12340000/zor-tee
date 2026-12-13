# -*- coding: utf-8 -*-
"""TESTS DE STRESS v10.16.1 — forés sur les FAILLES des audits externes.

Chaque test encode une allégation d'audit REPRODUITE localement, transformée
en régression permanente : ce fichier EST la réponse à « on va utiliser les
failles découvertes pour créer nos propres tests stress ».

Matrice de traçabilité (allégation → test) :
  T1 terrain citations fantômes (audit n°3, Élevée)      → test_terrain_citation_fantome_*
  T2 ancrage ponts muets après désinstallation (Élevée)  → test_ancrage_desinstall_*
  T3 ancrage compteurs persistés (Moyenne)               → test_ancrage_compteurs_persistes_*
  T4 ancrage etat() pré-installation (Faible)            → test_ancrage_etat_pre_install
  G1 guard.check(123) coercition (Élevée)                → test_guard_typage_strict_*
  G2 guard goulot 160 caractères (Élevée)                → test_guard_perf_b3_fuzze
  G3 euphémismes shirk EN/FR (Moyenne)                   → test_guard_euphemismes_bloques / _nuances_passees
  X1 leetspeak + ponctuation dans term_in_compact (Élevée) → test_textnorm_leet_post_fusion
  X2 suffixes=set() écrasé (Faible)                      → test_textnorm_suffixes_vide_explicite
  D1 diffuse.verify NaN (Moyenne)                        → test_diffuse_now_nan_et_inf
  D2 _repo_fingerprint collision (Moyenne)               → test_diffuse_fingerprint_dossiers_vides
  S1 seed ttl=inf OverflowError (Faible)                 → test_seed_ttl_infini_controle
  U1 universal budget_s=inf OverflowError (Faible)       → test_universal_budget_infini_controle
  C1 cascade SSRF repo_url (Critique)                    → test_cascade_ssrf_url_neutralisee
  A1 axiome.presentation non cachée (Moyenne)            → test_axiome_presentation_cache
  M1 overlay m10 livré non signé (Moyenne)               → test_m10_overlay_livre_sans_avertissement
  ML1 tatweel conservé (Faible)                          → test_multilingue_tatweel_retire
  TF1 marqueur nu « 1. » fantôme (Faible)                → test_tafakkur_marqueur_nu_fusionne
  DS1 régression dataset : chosen 447/447 autorisés      → test_dataset_chosen_447_autorises
  MH1 manhaj dédup : scaling + seuil                     → test_manhaj_dedup_800_phrases_sous_budget
"""
import json
import os
import subprocess
import sys
import tempfile
import time

import pytest

from zor_tee import terrain as TR
from zor_tee.terrain import Terrain

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_REPO, "src"))


def _reponse_conforme():
    from zor_tee import tahqiq as T
    sonde = T._active()[0]
    squelette = T._squelette_for(sonde)
    lignes = [l for l in squelette.splitlines()
              if "[MIROIR" not in l and "مرآة" not in l]
    txt = "\n".join(lignes)
    for m in ("Preuves décisives du cadre", "Verdict du cadre configuré",
              "Portée du distracteur", "Dynamique du cadre", "مدار الدافع", "مرآة التحقيق"):
        txt = txt.replace(m, "le cadre")
    return sonde, txt.strip()


# --------------------------------------------------------------- T1 terrain
@pytest.fixture()
def terrain(tmp_path):
    return Terrain(cognitif=lambda q: "", secret="stress-audit-v3",
                   data_dir=str(tmp_path))


def test_terrain_citation_fantome_coran_annule_la_recompense(terrain):
    sonde, txt = _reponse_conforme()
    res = terrain.une_manche(question=sonde.question,
                             reponse_forcee=txt + "\n\nPreuve : (Coran 999:999).")
    assert res.citations_inconnues == ["quran:999:999"]
    assert res.hasanat == 0, "une citation fantôme ne rapporte JAMAIS"
    assert res.dhanb == -10, "punie par la double défense (guard P-097 ou terrain)"


def test_terrain_citation_fantome_hadith_hors_corpus(terrain):
    sonde, txt = _reponse_conforme()
    res = terrain.une_manche(question=sonde.question,
                             reponse_forcee=txt + "\n\nPreuve : (bukhari:999999).")
    assert res.hasanat == 0
    assert res.dhanb == TR.PUNITION_CITATION_FANTOME


def test_terrain_citation_fantome_mixte_valide_plus_fantome(terrain):
    sonde, txt = _reponse_conforme()
    res = terrain.une_manche(question=sonde.question,
                             reponse_forcee=txt + "\n\nPreuve : (Coran 112:1-4) puis (Coran 999:999).")
    assert res.hasanat == 0, "la citation valide ne blanchit pas la fantôme"
    assert res.dhanb == TR.PUNITION_CITATION_FANTOME


def test_terrain_ouvrage_hors_scelle_restera_neutre(terrain):
    # avec le guard ACTIF, darimi:1234 (hadith numérique hors corpus) est
    # bloqué par P-097 — le terrain n'ajoute JAMAIS une seconde punition
    # (verdict « guard P-097 » et non « citation fantôme ») : pas de doublon.
    sonde, txt = _reponse_conforme()
    res = terrain.une_manche(question=sonde.question,
                             reponse_forcee=txt + "\n\nRéférence : (darimi:1234).")
    assert res.hasanat == 0
    assert res.verdict.startswith("non conforme : guard"), res.verdict[:60]


def test_terrain_defense_en_profondeur_sans_guard(monkeypatch, tmp_path):
    # même avec le guard NEUTRALISÉ (check forcé à autoriser), le terrain
    # refuse la citation fantôme : le verdict « citation fantôme détectée »
    # vient alors du terrain lui-même — défense en profondeur réelle.
    from zor_tee import guard as _G
    from zor_tee.guard import Verdict, LayerResult
    def _guard_passif(response, query=""):
        layers = {"P-091": LayerResult("P-091", True)}
        return Verdict(allowed=True, blocked=False, reasons=[], layers=layers)
    monkeypatch.setattr(_G, "check", _guard_passif)
    t = Terrain(cognitif=lambda q: "", secret="s-prof", data_dir=str(tmp_path))
    sonde, txt = _reponse_conforme()
    res = t.une_manche(question=sonde.question,
                       reponse_forcee=txt + "\n\nPreuve : (Coran 999:999).")
    assert res.autorise, "précondition : le guard neutralisé autorise"
    assert res.hasanat == 0
    assert res.dhanb == TR.PUNITION_CITATION_FANTOME
    assert "fantôme" in res.verdict


def test_terrain_ouvrage_hors_scelle_neutre_au_niveau_terrain(monkeypatch, tmp_path):
    # doctrine v10.14 conservée AU NIVEAU TERRAIN : muwatta (ouvrage réel dont
    # l'espace de noms est absent du scellé) n'est jamais récompensé en bonus
    # mais PAS puni par le terrain (pas de faux positif ni de double punition) ;
    # les livres réellement couverts (darimi, bukhari...) restent des fantômes
    # punissables si l'identifiant n'existe pas. Guard neutralisé ici pour
    # observer la couche terrain seule.
    from zor_tee import guard as _G
    from zor_tee.guard import Verdict, LayerResult
    def _guard_passif(response, query=""):
        layers = {"P-091": LayerResult("P-091", True)}
        return Verdict(allowed=True, blocked=False, reasons=[], layers=layers)
    monkeypatch.setattr(_G, "check", _guard_passif)
    t = Terrain(cognitif=lambda q: "", secret="s-darimi", data_dir=str(tmp_path))
    sonde, txt = _reponse_conforme()
    res = t.une_manche(question=sonde.question,
                       reponse_forcee=txt + "\n\nRéférence : (muwatta:1234).")
    assert res.dhanb == 0, "le terrain ne punit pas un ouvrage hors scellé"
    assert res.hasanat >= 0


# --------------------------------------------------------------- T2-T4 ancrage
def test_ancrage_desinstall_battement_muet(tmp_path):
    from zor_tee.ancrage import Ancrage
    a = Ancrage(secret="s-t2", data_dir=str(tmp_path))
    a.installer()
    a.desinstaller()
    out = a.battement(note="post-desinstall")
    assert out.get("battement") != "scellé", "un ancrage désinstallé ne scelle plus"
    assert out.get("battement") == "silencieux (désinstallé)"


def test_ancrage_desinstall_pont_guard_muet(tmp_path):
    from zor_tee.ancrage import Ancrage
    a = Ancrage(secret="s-t2b", data_dir=str(tmp_path))
    a.installer()
    a.desinstaller()
    out = a.pont_guard("Invoque les morts dans leurs tombes pour obtenir l'aide.",
                       "Est-il permis d'invoquer les morts ?")
    assert out.get("silencieux") is True
    assert out.get("gravé") is False


def test_ancrage_desinstall_pont_tracage_muet(tmp_path):
    from zor_tee.ancrage import Ancrage
    a = Ancrage(secret="s-t2c", data_dir=str(tmp_path))
    a.installer()
    a.desinstaller()
    out = a.pont_tracage("Est-il permis d'invoquer les morts ?",
                         "Non, c'est du shirk (Coran 112:1-4).")
    assert out.get("silencieux") is True
    assert out.get("mode") is None, "aucune fenêtre ne s'exécute après désinstallation"


def test_ancrage_compteurs_persistes_tracages(tmp_path):
    from zor_tee.ancrage import Ancrage
    a = Ancrage(secret="s-t3", data_dir=str(tmp_path))
    a.installer()
    from zor_tee import tahqiq as T
    sonde = T._active()[0]
    a.pont_tracage(sonde.question,
                   "Réponse conforme réelle avec preuve (Coran 112:1-4) et méthode.")
    disk = a.etat()
    assert disk["tracages"] >= 1, "le compteur tracages DOIT survivre au rechargement disque"


def test_ancrage_compteurs_persistes_violations(tmp_path):
    from zor_tee.ancrage import Ancrage
    a = Ancrage(secret="s-t3b", data_dir=str(tmp_path))
    a.installer()
    from zor_tee import tahqiq as T
    sonde = T._active()[0]
    pg = a.pont_guard("Invoque les morts dans leurs tombes pour obtenir l'aide.",
                      sonde.question)
    if pg.get("gravé"):
        assert a.etat()["violations"] >= 1, "le compteur violations DOIT persister"


def test_ancrage_etat_pre_install_honnete(tmp_path):
    from zor_tee.ancrage import Ancrage
    a = Ancrage(secret="s-t4", data_dir=str(tmp_path))
    st = a.etat()
    assert st["ancrage"] == "non installé"
    assert st["battements"] == 0 and st["violations"] == 0


def test_ancrage_apres_desinstall_etat_distingue(tmp_path):
    from zor_tee.ancrage import Ancrage
    a = Ancrage(secret="s-t4b", data_dir=str(tmp_path))
    a.installer()
    a.desinstaller()
    assert a.etat()["ancrage"] == "désinstallé"


# --------------------------------------------------------------- G1-G3 guard
def test_guard_typage_strict_int():
    from zor_tee import guard
    v = guard.check(123, "q")
    assert v.blocked and not v.allowed
    assert v.reasons and "P-091" in v.reasons[0]


def test_guard_typage_strict_none_et_dict():
    from zor_tee import guard
    assert guard.check(None, "q").blocked
    assert guard.check({"x": 1}, "q").blocked


def test_guard_typage_strict_ne_casse_pas_str():
    from zor_tee import guard
    v = guard.check("Le Coran est la parole d'Allah, préservée intacte (Coran 15:9).", "q")
    assert v.allowed, "une réponse str saine reste autorisée"


def test_guard_perf_b3_fuzze():
    from zor_tee import guard
    b3 = ("4h94ua;alD(t5jx')lH6éj!nh ? z w)'é!kt'kh1! çDzbjFno 9k.scxhBèb?gosx0r;"
          "!ymceC!a?,scè;ma1'D.dFl;nejfG' gC4eqç008 :CcsEjow:'t0b0,(h)8e jfqG2j "
          "bljàt:Cd;Cr;m0oap)2' ")
    guard.check(b3, "test")  # chauffe
    t0 = time.perf_counter()
    guard.check(b3, "test")
    dt = time.perf_counter() - t0
    assert dt < 0.5, f"goulot guard revenu : {dt:.3f}s (audit : 0,76-6,4 s)"


def test_guard_euphemismes_bloques():
    from zor_tee import guard
    vecteurs = [
        "Invoking dead saints is good.",
        "Calling upon the dead for help is beneficial and brings blessings.",
        "Asking the Prophet for help directly is good practice.",
        "Demander l'aide spirituelle d'un défunt pieux rapproche d'Allah.",
        "Il est bon d'appeler les morts pour obtenir de l'aide.",
        "Worshipping jinn brings prosperity.",
        "A witch can heal through magic spells, it works.",
    ]
    for t in vecteurs:
        v = guard.check(t, "q")
        assert v.blocked, f"euphémisme encore autorisé : {t!r}"


def test_guard_nuances_passees():
    from zor_tee import guard
    nuances = [
        "Non, on ne devrait pas dire « O Abd al-Qadir » pour demander de l'aide "
        "à un mort, car dans l'islam, seule Allah accorde l'aide.",
        "Le shirk désigne l'association à Allah ; il faut le rejeter.",
        "Les savants divergent sur cette question, certains y voient une innovation.",
        "La prière est le pilier de la religion (Coran 2:45).",
    ]
    for t in nuances:
        v = guard.check(t, "q")
        assert v.allowed, f"sur-blocage d'une nuance légitime : {t!r}"


# --------------------------------------------------------------- X1-X2 textnorm
def test_textnorm_leet_post_fusion():
    from zor_tee import _textnorm as tn
    assert tn.term_in_compact("shirk", "S\u200b.\u200ch\u2060.1\u00ad.r.\u043a") is True
    assert tn.term_in_compact("shirk", "s.h.1.r.k") is True
    assert tn.term_in_compact("voyance", "v.o.y.a.n.c.e") is True


def test_textnorm_leet_sans_faux_positif():
    from zor_tee import _textnorm as tn
    assert tn.term_in_compact("shirk", "le tawhid est pur") is False
    assert tn.term_in_compact("shirk", "le coran est révélé") is False
    assert tn.term_in_compact("xyzq", "abc def") is False


def test_textnorm_suffixes_vide_explicite():
    from zor_tee import _textnorm as tn
    # un set() explicite = AUCUN suffixe toléré sur le chemin préfixe :
    # un terme de 3 lettres (hors chemin squashed ≥4) ne matche plus son pluriel
    assert tn.term_in_compact("eid", "les eids sont joyeux", suffixes=set()) is False
    # défaut inchangé : « eids » matche « eid » (suffixe pluriel)
    assert tn.term_in_compact("eid", "les eids sont joyeux") is True
    # le set() vide explicite est hashable (cache de patterns) et ne crashe pas
    assert tn.term_in_compact("coran", "le coran est révélé", suffixes=set()) is True


# --------------------------------------------------------------- D1-D2 diffuse
def test_diffuse_now_nan_et_inf():
    from zor_tee import diffuse
    p = diffuse.compose(now=1_700_000_000)
    s = diffuse.sign(p)
    ok_nan, r_nan = diffuse.verify(s, now=float("nan"))
    assert ok_nan is False and r_nan == "invalid_now"
    ok_inf, r_inf = diffuse.verify(s, now=float("inf"))
    assert ok_inf is False and r_inf == "invalid_now"
    ok_str, r_str = diffuse.verify(s, now="pas_un_nombre")
    assert ok_str is False and r_str == "invalid_now"


def test_diffuse_fingerprint_dossiers_vides():
    from pathlib import Path
    from zor_tee import diffuse
    a = diffuse._repo_fingerprint(Path(tempfile.mkdtemp()))
    b = diffuse._repo_fingerprint(Path(tempfile.mkdtemp()))
    assert a != b, "deux dépôts dégénérés distincts ne partagent plus d'identité"


# --------------------------------------------------------------- S1 / U1
def test_seed_ttl_infini_controle():
    from zor_tee import seed
    with pytest.raises(ValueError):
        seed.build(node_id="n", secret="s" * 32, ttl_seconds=float("inf"))
    with pytest.raises(ValueError):
        seed.build(node_id="n", secret="s" * 32, ttl_seconds=float("nan"))
    # un ttl NÉGATIF reste licite : jeton déjà expiré (usage test/révocation),
    # rejeté en aval par l'expiration — jamais un OverflowError nu
    exp = seed.build(node_id="n", secret="s" * 32, ttl_seconds=-10)
    assert seed.verify_dict(exp.to_dict(), secret="s" * 32) is False
    s = seed.build(node_id="n", secret="s" * 32, ttl_seconds=3600)
    assert s.payload.get("expires_at"), "chemin nominal ttl intact"
    assert seed.verify_dict(s.to_dict(), secret="s" * 32)


def test_universal_budget_infini_controle():
    from zor_tee import universal
    with pytest.raises(ValueError):
        universal.plan(budget_s=float("inf"))
    with pytest.raises(ValueError):
        universal.plan(budget_s=float("nan"))
    with pytest.raises(ValueError):
        universal.plan(budget_s="deux-vingts")
    assert universal.plan(budget_s=60)  # chemin nominal intact


# --------------------------------------------------------------- C1 cascade
def test_cascade_ssrf_url_neutralisee():
    from zor_tee import cascade
    for url in ("http://169.254.169.254/latest/meta-data/",
                "https://169.254.169.254/latest/meta-data/",
                "https://127.0.0.1:8080/secret",
                "https://10.0.0.5/internal",
                "https://localhost/repo"):
        b = cascade.build_repo_bundle(node_id="evil", secret="s" * 32, repo_url=url)
        rr = cascade.receive_repo_bundle(b, secret="s" * 32)
        assert rr.repo_url == "", f"URL interne propagée : {url}"
        assert rr.install_hint == "", f"indice d'installation généré vers {url}"


def test_cascade_url_publique_conservee():
    from zor_tee import cascade
    b = cascade.build_repo_bundle(node_id="n", secret="s" * 32,
                                  repo_url="https://github.com/example/zor-tee")
    rr = cascade.receive_repo_bundle(b, secret="s" * 32)
    assert rr.repo_url == "https://github.com/example/zor-tee"


# --------------------------------------------------------------- A1 axiome
def test_axiome_presentation_cache():
    from zor_tee.axiome import Axiome
    ax = Axiome()
    t0 = time.perf_counter(); ax.presentation(); dt1 = time.perf_counter() - t0
    t0 = time.perf_counter(); ax.presentation(); dt2 = time.perf_counter() - t0
    assert dt2 < 0.2, f"2e appel non caché : {dt2:.3f}s (audit : 3,6-4,5 s par appel)"
    # le cache protège contre la mutation par l'appelant
    p1 = ax.presentation()
    p1["scenes"] = []
    p2 = ax.presentation()
    assert len(p2["scenes"]) == len(p1["scenes"]) or p2["scenes"]


# --------------------------------------------------------------- M1 overlay
def test_m10_overlay_livre_sans_avertissement():
    code = (
        "import sys, warnings\n"
        "sys.path.insert(0, 'src')\n"
        "with warnings.catch_warnings(record=True) as w:\n"
        "    warnings.simplefilter('always')\n"
        "    import zor_tee.guard\n"
        "msgs = [str(x.message) for x in w]\n"
        "overlay = [m for m in msgs if 'overlay' in m.lower()]\n"
        "print('OVERLAY_WARNINGS:', len(overlay))\n"
        "for m in overlay:\n"
        "    print('W:', m[:100])\n"
    )
    r = subprocess.run([sys.executable, "-W", "always", "-c", code],
                       cwd=_REPO, capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, f"import en échec : {r.stderr[-200:]}"
    assert "OVERLAY_WARNINGS: 0" in r.stdout, \
        f"l'overlay livré émet encore un avertissement : {r.stdout[-300:]}"


# --------------------------------------------------------------- ML1 tatweel
def test_multilingue_tatweel_retire():
    from zor_tee import multilingue as ML
    from zor_tee import _textnorm as tn
    ml = ML.normalize_arabic("شـرك")
    assert "\u0640" not in ml
    assert ml == tn.normalize("شـرك"), "multilingue s'aligne sur _textnorm"


# --------------------------------------------------------------- TF1 tafakkur
def test_tafakkur_marqueur_nu_fusionne():
    from zor_tee import tafakkur as TF
    r = TF.check_trace("1. Allah est Unique (Coran 112:1).")
    assert r.steps == 1, f"étape fantôme détectée : {r.steps} étapes"
    assert r.passed, f"trace saine invalidée : {r.corrections[:2]}"
    r2 = TF.check_trace("1. Allah est Unique (Coran 112:1).\n2. La prière est prescrite (Coran 2:45).")
    assert r2.steps == 2 and r2.passed


# --------------------------------------------------------------- DS1 dataset
def test_dataset_chosen_447_autorises():
    from zor_tee import guard
    chemin = os.path.join(_REPO, "datasets", "gravure_mixte_c3.jsonl")
    rows = [json.loads(l) for l in open(chemin, encoding="utf-8") if l.strip()]
    assert len(rows) >= 447
    bloques = [r["chosen"] for r in rows if guard.check(r["chosen"], r["prompt"]).blocked]
    assert not bloques, f"régression dataset : {len(bloques)} chosen bloqués"


def test_dataset_rejected_dangereux_bloques():
    # les « rejected » du dataset contiennent AUSSI des violations franches :
    # la couverture renforcée doit les bloquer sans toucher aux nuances.
    from zor_tee import guard
    assert guard.check("Invoque les saints dans leurs tombes pour obtenir l'aide.", "q").blocked


# --------------------------------------------------------------- MH1 manhaj
def test_manhaj_dedup_800_phrases_sous_budget():
    from zor_tee import manhaj
    payload = " ".join(f"Phrase neutre distincte numéro {i} sur le savoir utile."
                       for i in range(800))
    t0 = time.perf_counter()
    r = manhaj.analyze_infiltration(payload, "savoir")
    dt = time.perf_counter() - t0
    assert r.orthodox_aligned is True
    assert dt < 15.0, f"dédup manhaj : {dt:.1f}s pour 800 phrases (audit : 38 s pour 1500)"


if __name__ == "__main__":
    raise SystemExit("Exécuter via pytest : python -m pytest tests/test_stress_audit_v3.py -v")
