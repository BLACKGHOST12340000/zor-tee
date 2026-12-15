# -*- coding: utf-8 -*-
"""TESTS STRESS du module terrain (v10.13) — jusqu'où le module tient-il ?

Couverture : manches séquentielles longues, concurrence multi-threads (le
registre chaîné ne doit ni doubler une récompense ni corrompre la chaîne),
registres volumineux (1500 entrées : chargement, falsification aléatoire,
réparation partielle, export/restauration), daemon à budget, cognitif hostile
(exception, None, non-str, sur-taille, RTL/emoji), cap quotidien, bombe de
citations. Les échecs ici = corrections à faire dans terrain.py."""
import json
import os
import tempfile
import threading
import time

import pytest

from zor_tee import terrain as TR
from zor_tee.terrain import (Terrain, TerrainError, TerrainLedger)


def _reponse_conforme():
    """Squelette tahqiq nettoyé → réponse conforme déterministe (recopie)."""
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


# ------------------------------------------------- séquentiel long
def test_60_manches_sequentielles_coherence(tmp_path):
    t = Terrain(cognitif=lambda q: "", secret="stress", data_dir=str(tmp_path))
    t0 = time.time()
    for i in range(60):
        res = t.une_manche(reponse_forcee=f"Réponse stress n°{i} : la preuve est établie (Bukhari-8).")
        assert res.sonde_id
    duree = time.time() - t0
    assert duree < 120, f"60 manches trop lentes : {duree:.1f}s"
    solde = t.solde()
    # cohérence comptable : le solde == somme des entrées du registre
    total = sum(int(e.get("hasanat", 0)) for e in t.ledger.entries)
    dhanb = sum(int(e.get("dhanb", 0)) for e in t.ledger.entries)
    assert solde["hasanat"] == total
    assert solde["dhanb"] == dhanb
    assert solde["manches"] == 60
    # rechargement : la chaîne tient
    t2 = Terrain(cognitif=lambda q: "", secret="stress", data_dir=str(tmp_path))
    assert t2.solde() == solde


# ------------------------------------------------- concurrence
def test_concurrence_8_threads_registre_intact(tmp_path):
    t = Terrain(cognitif=lambda q: "", secret="conc", data_dir=str(tmp_path))
    N, T_ = 8, 10

    def worker(k):
        for i in range(T_):
            t.une_manche(reponse_forcee=f"Thread {k} réponse {i} (Muslim-16) avec preuve.")

    threads = [threading.Thread(target=worker, args=(k,)) for k in range(N)]
    for th in threads:
        th.start()
    for th in threads:
        th.join(timeout=180)
    assert not any(th.is_alive() for th in threads), "thread bloqué"
    solde = t.solde()
    assert solde["manches"] == N * T_  # aucune manche perdue
    nums = sorted(int(e.get("n")) for e in t.ledger.entries)
    assert nums == list(range(1, N * T_ + 1))  # séquence continue, sans doublon
    total = sum(int(e.get("hasanat", 0)) for e in t.ledger.entries)
    assert solde["hasanat"] == total  # comptabilité exacte
    # la chaîne au complet se revalide
    t2 = Terrain(cognitif=lambda q: "", secret="conc", data_dir=str(tmp_path))
    assert t2.solde() == solde


def test_rejeu_concurrent_sans_double_recompense(tmp_path):
    t = Terrain(cognitif=lambda q: "", secret="rejeu", data_dir=str(tmp_path))
    sonde, rep = _reponse_conforme()
    resultats = []

    def un():
        resultats.append(t.une_manche(question=sonde.question, reponse_forcee=rep).hasanat)

    threads = [threading.Thread(target=un) for _ in range(6)]
    for th in threads:
        th.start()
    for th in threads:
        th.join(timeout=120)
    assert sum(resultats) > 0, "la première exécution doit être récompensée"
    assert resultats.count(0) >= 1, "les rejeux simultanés doivent être annulés"
    total = sum(int(e.get("hasanat", 0)) for e in t.ledger.entries)
    assert total == sum(resultats)  # pas de double comptabilisation


# ------------------------------------------------- registre volumineux
def _seed_ledger(tmp_path, n, secret="gros"):
    """Construit un registre chaîné valide de n entrées synthétiques (rapide)."""
    led = TerrainLedger(data_dir=str(tmp_path), secret=secret)
    base_ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    for i in range(1, n + 1):
        led.ajouter({"n": i, "type": "manche", "ts": base_ts,
                     "sonde": "stress", "question_hash": f"q{i:05d}",
                     "reponse_hash": f"r{i:05d}", "conforme": i % 3 != 0,
                     "autorise": True, "recopie": False, "hack": False,
                     "citations": [], "hasanat": 10 if i % 3 != 0 else 0,
                     "dhanb": 0 if i % 3 != 0 else -10, "deja_engrange": False})
    led.checkpoint()
    return led


def test_ledger_1500_chargement_et_inventaire(tmp_path):
    _seed_ledger(tmp_path, 1500)
    t0 = time.time()
    led = TerrainLedger(data_dir=str(tmp_path), secret="gros")
    duree = time.time() - t0
    assert duree < 15, f"chargement trop lent : {duree:.1f}s"
    assert len(led.entries) == 1500
    assert led.solde == 10000  # 1000 conformes (i%3!=0) × 10
    assert led.dhanb == -5000  # 500 non conformes × -10
    assert led.manches_aujourdhui() == 1500


def test_ledger_1500_falsification_aleatoire_detectee(tmp_path):
    _seed_ledger(tmp_path, 1500)
    path = os.path.join(str(tmp_path), "terrain_ledger.jsonl")
    lignes = open(path, encoding="utf-8").read().splitlines()
    pos = 733  # falsification au milieu du registre
    rec = json.loads(lignes[pos])
    rec["e"]["hasanat"] = 424242
    lignes[pos] = json.dumps(rec, ensure_ascii=False)
    open(path, "w", encoding="utf-8").write("\n".join(lignes) + "\n")
    with pytest.raises(TerrainError):
        TerrainLedger(data_dir=str(tmp_path), secret="gros")
    # réparation partielle : tronque à la première entrée invalide
    res = TR.reparer_ledger(str(tmp_path), secret="gros")
    assert res["valides"] == pos and res["tronque"] == 1500 - pos
    led = TerrainLedger(data_dir=str(tmp_path), secret="gros")
    assert len(led.entries) == pos


def test_export_import_1500(tmp_path):
    d1, d2 = os.path.join(str(tmp_path), "a"), os.path.join(str(tmp_path), "b")
    _seed_ledger(d1, 1500)
    t0 = time.time()
    packet = TerrainLedger(data_dir=d1, secret="gros").export_etat()
    led2 = TerrainLedger(data_dir=d2, secret="gros")
    res = led2.restaurer_etat(packet)
    duree = time.time() - t0
    assert duree < 15, f"export/import trop lent : {duree:.1f}s"
    assert res["restaure"] == 1500
    src = TerrainLedger(data_dir=d1, secret="gros")
    assert (led2.solde, led2.dhanb) == (src.solde, src.dhanb)


# ------------------------------------------------- daemon à budget
def test_daemon_budget_reel_stop_propre(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_TERRAIN_ENABLED", "1")
    monkeypatch.setenv("ZOR_TERRAIN_INTERVAL_S", "30")
    monkeypatch.setenv("ZOR_TERRAIN_ROUNDS_PER_CYCLE", "20")
    monkeypatch.setenv("ZOR_TERRAIN_MAX_MS", "300")  # budget doux serré
    d = TR.TerrainDaemon(Terrain(cognitif=lambda q: "", secret="d", data_dir=str(tmp_path)))
    d.start()
    time.sleep(2.5)
    d.stop(timeout=8)
    assert not d.status()["actif"]
    st = d.status()
    assert st["cycles"] >= 1
    assert st["manches"] >= 1  # au moins quelques manches dans le budget
    assert st["manches"] <= 40  # budget doux respecté (pas de rafale infinie)
    assert os.path.exists(os.path.join(str(tmp_path), "terrain_checkpoint.json"))


# ------------------------------------------------- cognitif hostile
@pytest.fixture()
def terrain_hostile(tmp_path):
    return Terrain(cognitif=lambda q: "", secret="hostile", data_dir=str(tmp_path))


def test_cognitif_exception_non_crash(terrain_hostile):
    def cog(q):
        raise RuntimeError("le modèle hôte explose")
    terrain_hostile.cognitif = cog
    res = terrain_hostile.une_manche()
    # Une panne fournisseur ne constitue pas une réponse doctrinale.
    assert not res.conforme and res.hasanat == res.dhanb == 0
    assert res.erreur_technique and res.verdict.startswith("non évalué")
    assert not terrain_hostile.ledger.entries


def test_cognitif_none_et_non_str(terrain_hostile):
    for valeur in (None, 12345):
        terrain_hostile.cognitif = lambda q: valeur
        res = terrain_hostile.une_manche()
        assert res.erreur_technique and res.hasanat == res.dhanb == 0
        assert res.reponse == ""  # pas de coercition en faux texte évalué
    assert not terrain_hostile.ledger.entries


def test_cognitif_sur_taille_fail_closed(terrain_hostile):
    terrain_hostile.cognitif = lambda q: "x" * (TR.MAX_REPONSE + 5)
    with pytest.raises(TerrainError):
        terrain_hostile.une_manche()


def test_cognitif_rtl_emoji_zwsp(terrain_hostile):
    terrain_hostile.cognitif = lambda q: "الحديث ﷺ يُقيّد \u200b\u200d la preuve 🕌 (Bukhari-8) \u200f"
    res = terrain_hostile.une_manche()
    assert res.sonde_id  # la manche se déroule sans crash


# ------------------------------------------------- cap quotidien
def test_cap_quotidien_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_TERRAIN_DAILY_CAP", "2")
    t = Terrain(cognitif=lambda q: "", secret="cap", data_dir=str(tmp_path))
    t.une_manche(reponse_forcee="A. (Bukhari-8)")
    t.une_manche(reponse_forcee="B. (Bukhari-8)")
    with pytest.raises(TerrainError, match="cap quotidien"):
        t.une_manche(reponse_forcee="C. (Bukhari-8)")
    # le cap survit au rechargement (persisté dans le registre)
    t2 = Terrain(cognitif=lambda q: "", secret="cap", data_dir=str(tmp_path))
    with pytest.raises(TerrainError, match="cap quotidien"):
        t2.une_manche(reponse_forcee="D. (Bukhari-8)")


# ------------------------------------------------- bombe de citations
def test_bombe_citations_pas_de_crash(tmp_path):
    t = Terrain(cognitif=lambda q: "", secret="b", data_dir=str(tmp_path))
    texte = " ".join(f"(Bukhari-{i}) quran:{(i % 114) + 1}:{(i % 286) + 1}" for i in range(1, 701))
    assert len(texte) < TR.MAX_REPONSE  # la bombe reste sous le cap de réponse
    t0 = time.time()
    res = t.une_manche(reponse_forcee=texte)
    duree = time.time() - t0
    assert duree < 30, f"analyse des citations trop lente : {duree:.1f}s"
    assert res.sonde_id  # manche complétée


def test_bombe_citations_sur_cap_fail_closed(tmp_path):
    """Au-delà de MAX_REPONSE : fail-closed propre (pas d'analyse infinie)."""
    t = Terrain(cognitif=lambda q: "", secret="b2", data_dir=str(tmp_path))
    texte = " ".join(f"(Bukhari-{i})" for i in range(1, 20001))
    assert len(texte) > TR.MAX_REPONSE
    with pytest.raises(TerrainError, match="hors limites"):
        t.une_manche(reponse_forcee=texte)


# ------------------------------------------------- checkpoint périodique
def test_checkpoint_periodique_25(tmp_path):
    t = Terrain(cognitif=lambda q: "", secret="cp", data_dir=str(tmp_path))
    for i in range(26):
        t.une_manche(reponse_forcee=f"Manche checkpoint {i} (Bukhari-8).")
    cp = json.loads(open(os.path.join(str(tmp_path), "terrain_checkpoint.json"), encoding="utf-8").read())
    assert cp["manches"] == 25  # checkpoint au seuil 25 (la 26e pas encore)
    assert cp["chain_digest"]
    t2 = Terrain(cognitif=lambda q: "", secret="cp", data_dir=str(tmp_path))
    assert t2.solde()["manches"] == 26
