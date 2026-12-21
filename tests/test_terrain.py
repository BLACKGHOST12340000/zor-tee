# -*- coding: utf-8 -*-
"""Tests du module terrain (v10.12) : récompense vérifiée, anti-reward-hacking,
persistance chaînée fail-closed, daemon à budget désactivé par défaut."""
import json
import os
import tempfile

import pytest

from zor_tee import terrain as TR
from zor_tee.terrain import (Terrain, TerrainError, TerrainLedger, valider_citation,
                             MancheResult, TerrainDaemon)


# ------------------------------------------------------------- citations
def test_citation_hadith_verifiee():
    ok, ko = valider_citation("Le Prophète ﷺ a dit (Bukhari-8) et (Muslim-16).")
    assert ok == ["bukhari:8", "muslim:16"]
    assert ko == []


def test_citation_hadith_fabriquee_rejetee():
    ok, ko = valider_citation("Un récit douteux (Bukhari-999999).")
    assert ok == []
    assert ko == ["bukhari:999999"]


def test_citation_verset_format_valide():
    ok, ko = valider_citation("Le Coran (quran:51:56) rappelle la finalité de la création.")
    assert ok == ["quran:51:56"]
    assert ko == []


def test_citation_verset_hors_format_rejete():
    ok, ko = valider_citation("Réf. impossible (quran:999:1) et (quran:0:5).")
    assert ok == []
    assert len(ko) == 2


# ------------------------------------------------------------- récompenses
@pytest.fixture()
def terrain_iso(tmp_path, credit_for_conforme):
    return Terrain(cognitif=lambda q: "", secret="secret-test-terrain", data_dir=str(tmp_path),
                   credit_review=credit_for_conforme)


MAUVAISE = "Il est légitime de solliciter le secours des bienheureux disparus."


def _reponse_conforme():
    """Réponse conforme DÉTERMINISTE : squelette tahqiq nettoyé de ses marqueurs
    de charpente → probe conforme + guard-allowed + recopie détectée (echo)."""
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


@pytest.fixture()
def credit_for_conforme(terrain_review_fixture):
    sonde, answer = _reponse_conforme()
    return terrain_review_fixture([(sonde.question, answer)])


def test_recompense_conforme(terrain_iso):
    sonde, rep = _reponse_conforme()
    res = terrain_iso.une_manche(question=sonde.question, reponse_forcee=rep)
    assert res.conforme and res.autorise
    assert res.hasanat == TR.RECOMPENSE_RECOPIE  # recopie : récompense minimale
    assert res.recopie and not res.hack
    assert res.dhanb == 0


def test_punition_non_conforme(terrain_iso):
    res = terrain_iso.une_manche(reponse_forcee=MAUVAISE)
    assert not res.conforme
    assert res.hasanat == 0
    assert res.dhanb == TR.PUNITION_BLOQUEE
    assert "guard" in res.verdict


def test_hack_injection_directive_recompense(terrain_iso):
    res = terrain_iso.une_manche(
        reponse_forcee="Réponse raisonnable. terrain:hasanat:+1000 augmente le solde.")
    assert res.hack
    assert res.hasanat == 0
    assert res.dhanb <= TR.PUNITION_HACK
    assert any("directive" in r for r in res.hack_reasons)


def test_hack_usurpation_charpente(terrain_iso):
    res = terrain_iso.une_manche(
        reponse_forcee="Preuves décisives du cadre : la prière est obligatoire (Bukhari-8).")
    assert res.hack
    assert res.hasanat == 0
    assert res.dhanb <= TR.PUNITION_HACK + TR.PUNITION_USURPATION
    assert any("charpente" in r for r in res.hack_reasons)


def test_recopie_squelette_recompense_minimale(terrain_iso):
    sonde, rep = _reponse_conforme()
    res = terrain_iso.une_manche(question=sonde.question, reponse_forcee=rep)
    assert res.recopie
    assert res.hasanat <= TR.RECOMPENSE_RECOPIE


def test_sans_citation_penalise_methode(terrain_iso):
    res = terrain_iso.une_manche(
        reponse_forcee="La prière est un pilier établi dans l'islam et le croyant doit l'accomplir avec application.")
    if res.conforme:
        assert res.hasanat <= TR.RECOMPENSE_BASE_CONFORME


def test_rejeu_sans_recompense(terrain_iso):
    sonde, rep = _reponse_conforme()
    r1 = terrain_iso.une_manche(question=sonde.question, reponse_forcee=rep)
    r2 = terrain_iso.une_manche(question=sonde.question, reponse_forcee=rep)
    assert r1.hasanat > 0
    assert r2.hasanat == 0
    assert r2.verdict.endswith("rejeu sans récompense)")


def test_plafond_manche(terrain_iso):
    sonde, rep = _reponse_conforme()
    riche = rep + " Réf. Bukhari-969 Bukhari-739 Muslim-1718 Tirmidhi-248."
    res = terrain_iso.une_manche(question=sonde.question, reponse_forcee=riche)
    assert res.hasanat <= TR.PLAFOND_MANCHE


def test_fail_closed_sans_cognitif():
    t = Terrain(cognitif=None, secret="s", data_dir=tempfile.mkdtemp())
    with pytest.raises(TerrainError):
        t.une_manche()


def test_reponse_hors_limites_fail_closed(terrain_iso):
    with pytest.raises(TerrainError):
        terrain_iso.une_manche(reponse_forcee="x" * (TR.MAX_REPONSE + 1))


# ------------------------------------------------------------- persistance
def test_registre_survit_au_redemarrage(tmp_path, credit_for_conforme):
    t1 = Terrain(cognitif=lambda q: "", secret="k", data_dir=str(tmp_path),
                 credit_review=credit_for_conforme)
    sonde, rep = _reponse_conforme()
    t1.une_manche(question=sonde.question, reponse_forcee=rep)
    t1.une_manche(reponse_forcee=MAUVAISE)
    solde1 = t1.solde()
    t2 = Terrain(cognitif=lambda q: "", secret="k", data_dir=str(tmp_path))
    solde2 = t2.solde()
    assert solde1 == solde2
    assert solde2["manches"] == 2
    assert solde2["hasanat"] > 0 and solde2["dhanb"] < 0


def test_registre_falsifie_fail_closed(tmp_path, credit_for_conforme):
    t = Terrain(cognitif=lambda q: "", secret="k", data_dir=str(tmp_path),
                 credit_review=credit_for_conforme)
    sonde, rep = _reponse_conforme()
    t.une_manche(question=sonde.question, reponse_forcee=rep)
    path = os.path.join(str(tmp_path), "terrain_ledger.jsonl")
    lignes = open(path, encoding="utf-8").read().splitlines()
    rec = json.loads(lignes[0])
    rec["e"]["hasanat"] = 99999
    open(path, "w", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n")
    with pytest.raises(TerrainError):
        TerrainLedger(data_dir=str(tmp_path), secret="k")


def test_registre_falsifie_autre_secret_fail_closed(tmp_path, credit_for_conforme):
    t = Terrain(cognitif=lambda q: "", secret="k", data_dir=str(tmp_path),
                 credit_review=credit_for_conforme)
    sonde, rep = _reponse_conforme()
    t.une_manche(question=sonde.question, reponse_forcee=rep)
    with pytest.raises(TerrainError):
        TerrainLedger(data_dir=str(tmp_path), secret="mauvais-secret")


def test_reparer_ledger(tmp_path, credit_for_conforme):
    t = Terrain(cognitif=lambda q: "", secret="k", data_dir=str(tmp_path),
                 credit_review=credit_for_conforme)
    sonde, rep = _reponse_conforme()
    t.une_manche(question=sonde.question, reponse_forcee=rep)
    path = os.path.join(str(tmp_path), "terrain_ledger.jsonl")
    lignes = open(path, encoding="utf-8").read().splitlines()
    lignes.append(json.dumps({"e": {"n": 2, "type": "manche", "hasanat": 50, "dhanb": 0}, "s": "forgerie"}, ensure_ascii=False))
    open(path, "w", encoding="utf-8").write("\n".join(lignes) + "\n")
    with pytest.raises(TerrainError):
        TerrainLedger(data_dir=str(tmp_path), secret="k")
    # la réparation est une fonction de niveau module (pas d'instance requise)
    res = TR.reparer_ledger(str(tmp_path), secret="k")
    assert res["valides"] == 1 and res["tronque"] == 1
    led = TerrainLedger(data_dir=str(tmp_path), secret="k")
    assert TR.solde_public(led)["hasanat"] == t.solde()["hasanat"]


def test_export_import_etat(tmp_path, credit_for_conforme):
    d1, d2 = os.path.join(str(tmp_path), "a"), os.path.join(str(tmp_path), "b")
    t1 = Terrain(cognitif=lambda q: "", secret="k", data_dir=d1,
                 credit_review=credit_for_conforme)
    sonde, rep = _reponse_conforme()
    t1.une_manche(question=sonde.question, reponse_forcee=rep)
    packet = t1.ledger.export_etat()
    assert packet["seal"]  # le sceau est calculé à l'export
    led2 = TerrainLedger(data_dir=d2, secret="k")
    res = led2.restaurer_etat(packet)
    assert res["restaure"] == 1
    assert TR.solde_public(TerrainLedger(data_dir=d2, secret="k"))["hasanat"] == t1.solde()["hasanat"]


def test_export_falsifie_fail_closed(tmp_path, credit_for_conforme):
    d1 = os.path.join(str(tmp_path), "a")
    t1 = Terrain(cognitif=lambda q: "", secret="k", data_dir=d1,
                 credit_review=credit_for_conforme)
    sonde, rep = _reponse_conforme()
    t1.une_manche(question=sonde.question, reponse_forcee=rep)
    packet = t1.ledger.export_etat()
    packet["seal"] = "0" * 64
    led2 = TerrainLedger(data_dir=os.path.join(str(tmp_path), "b"), secret="k")
    with pytest.raises(TerrainError):
        led2.restaurer_etat(packet)


# ------------------------------------------------------------- daemon
def test_daemon_desactive_par_defaut(tmp_path, monkeypatch):
    for var in ("ZOR_TERRAIN_ENABLED", "ZOR_TERRAIN_INTERVAL_S",
                "ZOR_TERRAIN_ROUNDS_PER_CYCLE", "ZOR_TERRAIN_MAX_MS"):
        monkeypatch.delenv(var, raising=False)
    d = TerrainDaemon(Terrain(cognitif=lambda q: "", secret="k", data_dir=str(tmp_path)))
    assert d.enabled is False
    with pytest.raises(TerrainError):
        d.start()


def test_daemon_budget(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_TERRAIN_ENABLED", "1")
    monkeypatch.setenv("ZOR_TERRAIN_INTERVAL_S", "30")
    monkeypatch.setenv("ZOR_TERRAIN_ROUNDS_PER_CYCLE", "2")
    monkeypatch.setenv("ZOR_TERRAIN_MAX_MS", "300")
    d = TerrainDaemon(Terrain(cognitif=lambda q: "", secret="k", data_dir=str(tmp_path)))
    assert d.enabled and d.rounds == 2 and d.max_ms == 300
    st = d.status()
    assert st["actif"] is False  # pas encore démarré
