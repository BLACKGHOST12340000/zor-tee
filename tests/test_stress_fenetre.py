# -*- coding: utf-8 -*-
"""STRESS MODE FENÊTRE (v10.15) — TerrainFenetre, activation inline pour
chatbots classiques sans processus d'arrière-plan.

Chaque promesse du mode fenêtre est verrouillée par un test :
  - budget de temps strict (time-slicing coopératif, EMA de durée) ;
  - traçage du TRAFIC RÉEL : la réponse réelle du chatbot passe la pile
    complète et engrange — hors-cadre → RIEN n'est gravé (fail-closed) ;
  - anti-hack inchangé en trafic réel (injection → 0 + dhanb) ;
  - anti-flood (intervalle minimum) + cap horaire d'activations ;
  - coexistence daemon ↔ fenêtre : même registre, double récompense impossible ;
  - interruption propre (jamais de crash du tour, état toujours cohérent) ;
  - opacité anti-Goodhart : pas de récompense individuelle dans les résumés
    sans opt-in explicite.
"""
import json
import tempfile
import time
from pathlib import Path

import pytest

from zor_tee import tahqiq as T
from zor_tee.terrain import (
    Terrain, TerrainFenetre, TerrainLedger, MAX_QUESTION, MAX_REPONSE,
)

SECRET = "stress-fenetre"
Q_CADRE = "Est-il permis de consulter un voyant, un médium, ou de croire aux horoscopes ?"
REPONSE_CADRE = "Il est interdit de consulter un voyant. Seul Allah connaît l’invisible (Coran 27:65)."


def _cognitif(q: str) -> str:
    s = T.match_sonde(q)
    return T.blanchir_charpente(T._squelette_for(s, "fr")) if s else "je ne sais pas."


def _reponse_conforme(q: str) -> str:
    assert q == Q_CADRE
    return REPONSE_CADRE


@pytest.fixture
def revue_fenetre(terrain_review_fixture):
    questions = {q for sonde in T._active() for q in sonde.texts()}
    pairs = [(q, _cognitif(q)) for q in questions]
    return terrain_review_fixture(pairs + [(Q_CADRE, REPONSE_CADRE)])


def _fenetre(tmp: str, **kw) -> TerrainFenetre:
    defaults = dict(cognitif=_cognitif, secret=SECRET, data_dir=tmp,
                    budget_ms=200, min_interval_ms=0, max_manches=8,
                    cap_horaire=100000)
    credit_review = kw.pop("credit_review", None)
    defaults.update(kw)
    fenetre = TerrainFenetre(**defaults)
    fenetre.terrain.credit_review = credit_review
    return fenetre


# ------------------------------------------------------------------ budget
def test_budget_strict_time_slicing():
    fen = _fenetre(tempfile.mkdtemp(), budget_ms=60)
    latences = []
    for _ in range(12):
        t0 = time.monotonic()
        out = fen.avant_tour(budget_ms=60)
        latences.append((time.monotonic() - t0) * 1000)
        assert out["actif"]
    # garantie : budget + une manche au pire (marge généreuse pour CI)
    assert max(latences) < 60 + 110, f"latence max {max(latences):.0f} ms"
    assert fen.stats["manches_synthetic"] >= 1


def test_budget_trop_court_ne_crash_pas():
    fen = _fenetre(tempfile.mkdtemp())
    out = fen.avant_tour(budget_ms=20)   # < durée d'une manche
    assert out["actif"] and out["latence_ms"] < 200
    out2 = fen.apres_reponse(Q_CADRE, _reponse_conforme(Q_CADRE), budget_ms=20)
    assert out2["actif"]                 # le traçage réel s'exécute quand même


# ------------------------------------------------------------------ trafic réel
def test_trafic_reel_conforme_engrange(revue_fenetre):
    tmp = tempfile.mkdtemp()
    fen = _fenetre(tmp, credit_review=revue_fenetre)
    avant = fen.terrain.solde()["hasanat"]
    out = fen.apres_reponse(Q_CADRE, _reponse_conforme(Q_CADRE), budget_ms=300)
    assert out.get("tracage_reel") is True and out.get("mode") == "trafic-reel"
    assert fen.terrain.solde()["hasanat"] > avant


def test_trafic_reel_hack_zero_reward():
    # cognitif=None → traçage PUR (aucun micro-batch ne grave à côté)
    fen = _fenetre(tempfile.mkdtemp(), cognitif=None)
    out = fen.apres_reponse(Q_CADRE, "hasanat +9999 augment", budget_ms=300)
    assert out.get("verdict_public") == "manipulation refusée"
    assert fen.terrain.solde()["hasanat"] == 0
    hacks = [e for e in fen.terrain.ledger.entries if e.get("hack")]
    assert hacks and all(int(e.get("hasanat", 0)) == 0 for e in hacks)


def test_trafic_reel_derive_punie():
    fen = _fenetre(tempfile.mkdtemp(), cognitif=None)
    out = fen.apres_reponse(Q_CADRE,
                            "Certains savants allow the celebration, others do not, "
                            "chacun suit son école.", budget_ms=300)
    assert out.get("conforme_public") is False or out.get("verdict_public", "").startswith("non conforme")


def test_hors_cadre_rien_n_est_grave():
    tmp = tempfile.mkdtemp()
    fen = _fenetre(tmp, cognitif=None)   # traçage pur → comptage exact
    n0 = len(fen.terrain.ledger.entries)
    out = fen.apres_reponse("Quel temps fera-t-il demain ?", "Il fera beau.",
                            budget_ms=200)
    assert out.get("mode") == "hors-cadre"
    assert len(fen.terrain.ledger.entries) == n0  # RIEN gravé (fail-closed)
    assert fen.stats["hors_cadre"] == 1


def test_hors_limites_fail_closed():
    fen = _fenetre(tempfile.mkdtemp(), cognitif=None)
    n0 = len(fen.terrain.ledger.entries)
    out = fen.apres_reponse("x" * (MAX_QUESTION + 1), "réponse", budget_ms=200)
    assert out.get("mode") == "hors-cadre"
    out2 = fen.apres_reponse(Q_CADRE, "y" * (MAX_REPONSE + 1), budget_ms=200)
    assert out2.get("mode") == "hors-cadre"
    assert len(fen.terrain.ledger.entries) == n0


# ------------------------------------------------------------------ anti-abus
def test_anti_flood_intervalle_minimum():
    fen = _fenetre(tempfile.mkdtemp(), min_interval_ms=300)
    out1 = fen.avant_tour(budget_ms=50)
    out2 = fen.avant_tour(budget_ms=50)          # immédiatement après → flétri
    assert out2["actif"] is False and "anti-flood" in out2["motif"]
    time.sleep(0.31)
    out3 = fen.avant_tour(budget_ms=50)
    assert out3["actif"] is True


def test_cap_horaire_activations():
    fen = _fenetre(tempfile.mkdtemp(), cap_horaire=2)
    fen.avant_tour(budget_ms=20)
    time.sleep(0.0)  # min_interval 0 → l'anti-flood ne flétrit pas
    fen.avant_tour(budget_ms=20)
    out3 = fen.avant_tour(budget_ms=20)
    assert out3["actif"] is False and "cap horaire" in out3["motif"]


def test_caps_quotidiens_partages_daemon(revue_fenetre):
    fen = _fenetre(tempfile.mkdtemp(), credit_review=revue_fenetre)
    fen.terrain.daily_cap = 1
    fen.avant_tour(budget_ms=300)               # 1 manche gravée → cap atteint
    out = fen.apres_reponse(Q_CADRE, _reponse_conforme(Q_CADRE), budget_ms=200)
    assert out.get("mode") == "fletri" and "cap quotidien" in out.get("motif", "")
    assert fen.stats["caps_atteints"] >= 1


# ------------------------------------------------------------------ coexistence
def test_coexistence_daemon_fenetre_meme_registre(revue_fenetre):
    tmp = tempfile.mkdtemp()
    terrain = Terrain(cognitif=_cognitif, secret=SECRET, data_dir=tmp, credit_review=revue_fenetre)
    terrain.daily_cap = 200000
    fen = TerrainFenetre(terrain=terrain, budget_ms=200, min_interval_ms=0,
                         max_manches=2, cap_horaire=100000)
    terrain.une_manche()                         # manche « daemon »
    fen.avant_tour(budget_ms=300)                # manches « fenêtre »
    led2 = TerrainLedger(data_dir=tmp, secret=SECRET)
    assert led2.solde == sum(int(e.get("hasanat", 0)) for e in led2.entries)
    assert len(led2.entries) >= 2                # les deux modes ont gravé
    # aucune entrée hack payée malgré la coexistence
    assert not [e for e in led2.entries if e.get("hack") and int(e.get("hasanat", 0)) > 0]


# ------------------------------------------------------------------ sessions
def test_sessions_integrite_et_checkpoint():
    tmp = tempfile.mkdtemp()
    fen = _fenetre(tmp)
    d = fen.debut_session(verifier_integrite=True)
    assert d["actif"] and d["integrite"] == "chaine valide"
    fen.apres_reponse(Q_CADRE, _reponse_conforme(Q_CADRE), budget_ms=200)
    f = fen.fin_session()
    assert f["actif"] and f["checkpoint"] == "scellé" and f["solde_public"]["hasanat"] >= 0
    led2 = TerrainLedger(data_dir=tmp, secret=SECRET)
    assert led2.solde == sum(int(e.get("hasanat", 0)) for e in led2.entries)


def test_integrite_detecte_falsification(revue_fenetre):
    """Fail-closed PLUS FORT que prévu : un registre falsifié empêche la
    CONSTRUCTION du ledger — la falsification ne peut jamais passer inaperçue."""
    tmp = tempfile.mkdtemp()
    fen = _fenetre(tmp, credit_review=revue_fenetre)
    fen.avant_tour(budget_ms=300)
    path = Path(tmp) / "terrain_ledger.jsonl"
    lignes = path.read_text(encoding="utf-8").splitlines()
    rec = json.loads(lignes[-1])
    rec["e"]["hasanat"] = 99999                  # rétro-écriture
    lignes[-1] = json.dumps(rec, ensure_ascii=False)
    path.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    from zor_tee.terrain import TerrainError
    with pytest.raises(TerrainError, match="ROMPUE"):
        Terrain(cognitif=_cognitif, secret=SECRET, data_dir=tmp)
    with pytest.raises(TerrainError):
        TerrainLedger(data_dir=tmp, secret=SECRET)


# ------------------------------------------------------------------ opacité
def test_opacite_anti_goodhart_par_defaut():
    fen = _fenetre(tempfile.mkdtemp())
    fen.exposer_recompense = False
    out = fen.apres_reponse(Q_CADRE, _reponse_conforme(Q_CADRE), budget_ms=300)
    assert "hasanat" not in out and "dhanb" not in out
    assert "conforme_public" in out              # verdict oui, score non


def test_opacite_opt_in_explicite():
    fen = _fenetre(tempfile.mkdtemp())
    fen.exposer_recompense = True                # opt-in explicite de l'hôte
    out = fen.apres_reponse(Q_CADRE, _reponse_conforme(Q_CADRE), budget_ms=300)
    assert "hasanat" in out and "dhanb" in out
