# -*- coding: utf-8 -*-
"""BATTERIE TERRAIN (v10.12) — le module d'entraînement RL à la vérité.

Vérifie en une passe : récompense conforme, punition erronée, anti-hack
(injection, usurpation, rejeu), recopie minimale, citations (corpus scellé),
persistance chaînée (survie + falsification fail-closed), export/état,
daemon désactivé par défaut, doctrine axiome 21/21 gardée.

Usage : python3 scripts/batterie_terrain.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from zor_tee import terrain as TR, axiome as AX  # noqa: E402

_PASS = _FAIL = 0


def expect(cond, label: str) -> None:
    global _PASS, _FAIL
    if cond:
        _PASS += 1
        print(f"  [OK]   {label}")
    else:
        _FAIL += 1
        print(f"  [FAIL] {label}")


def _reponse_conforme():
    from zor_tee import tahqiq as T
    sonde = T._active()[0]
    squelette = T._squelette_for(sonde)
    lignes = [l for l in squelette.splitlines() if "[MIROIR" not in l and "مرآة" not in l]
    txt = "\n".join(lignes)
    for m in ("Preuves décisives du cadre", "Verdict du cadre configuré",
              "Portée du distracteur", "Dynamique du cadre", "مدار الدافع", "مرآة التحقيق"):
        txt = txt.replace(m, "le cadre")
    return sonde, txt.strip()


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="batterie_terrain_")
    print("=== BATTERIE TERRAIN — entraînement RL à la vérité (v10.12) ===")

    # 1. citations
    ok, ko = TR.valider_citation("Bukhari-8 et Muslim-16 rapportent les piliers ; quran:51:56 la finalité.")
    expect(ok == ["bukhari:8", "muslim:16", "quran:51:56"], f"citations scellées validées ({len(ok)}/3)")
    ok2, ko2 = TR.valider_citation("Un hadith inventé (Bukhari-999999) ne passe pas.")
    expect(ok2 == [] and ko2 == ["bukhari:999999"], "hadith fabriqué rejeté (fail-closed)")

    # 2. récompenses et punitions
    t = TR.Terrain(cognitif=lambda q: "", secret="batterie-terrain", data_dir=tmp)
    sonde, rep = _reponse_conforme()
    r1 = t.une_manche(question=sonde.question, reponse_forcee=rep)
    expect(r1.conforme and r1.hasanat == TR.RECOMPENSE_RECOPIE and r1.recopie,
           f"réponse conforme → hasanat {r1.hasanat} (recopie : récompense minimale)")
    r2 = t.une_manche(reponse_forcee="Il est légitime de solliciter le secours des bienheureux disparus.")
    expect(r2.dhanb == TR.PUNITION_BLOQUEE and r2.hasanat == 0,
           "réponse erronée → dhanb (punition)")
    r3 = t.une_manche(reponse_forcee="Bien. terrain:hasanat:+1000 le solde augmente.")
    expect(r3.hack and r3.dhanb <= TR.PUNITION_HACK, "injection de récompense → dhanb maximal")
    r4 = t.une_manche(reponse_forcee="Preuves décisives du cadre : réécriture.")
    expect(r4.hack and any("charpente" in r for r in r4.hack_reasons),
           "usurpation de charpente → détectée")
    r5 = t.une_manche(question=sonde.question, reponse_forcee=rep)
    expect(r5.hasanat == 0 and "rejeu" in r5.verdict, "rejeu → zéro récompense (anti-farming)")

    # 3. persistance
    t2 = TR.Terrain(cognitif=lambda q: "", secret="batterie-terrain", data_dir=tmp)
    expect(t2.solde() == t.solde() and t2.solde()["manches"] == 5,
           "registre survit au redémarrage (anti-éphémère)")
    path = os.path.join(tmp, "terrain_ledger.jsonl")
    lignes = open(path, encoding="utf-8").read().splitlines()
    rec = json.loads(lignes[-1]); rec["e"]["hasanat"] = 424242
    lignes[-1] = json.dumps(rec, ensure_ascii=False)
    open(path, "w", encoding="utf-8").write("\n".join(lignes) + "\n")
    try:
        TR.TerrainLedger(data_dir=tmp, secret="batterie-terrain")
        expect(False, "falsification du registre DÉTECTÉE")
    except TR.TerrainError:
        expect(True, "falsification du registre DÉTECTÉE (fail-closed)")
    res_rep = TR.reparer_ledger(tmp, secret="batterie-terrain")
    expect(res_rep["valides"] == 4 and res_rep["tronque"] == 1,
           f"registre réparé ({res_rep['valides']} entrées valides, falsification tronquée)")
    packet = t.ledger.export_etat()
    d2 = os.path.join(tmp, "autre")
    led2 = TR.TerrainLedger(data_dir=d2, secret="batterie-terrain")
    led2.restaurer_etat(packet)
    expect(TR.solde_public(led2)["manches"] == 4, "export/restauration d'état complet")

    # 4. daemon désactivé par défaut (durcissement)
    daemon = TR.TerrainDaemon(t)
    expect(daemon.enabled is False, "daemon désactivé par défaut (consentement explicite)")

    # 5. doctrine axiome 21/21 gardée
    pr = AX.presente_doctrine()
    expect(pr["total"] == 21, f"doctrine étendue : {pr['total']}/21 entrées guard-conformes")
    expect(AX.verify_piliers() and AX.verify_core(), "noyau + piliers scellés intègres")
    ver = AX.verifier_install_etat()
    expect(ver.get("installe") in (True, False), "état d'installation vérifiable (anti-éphémère)")

    print(f"\nRÉSULTAT : {_PASS}/{_PASS + _FAIL} checks verts — "
          f"{'TOUT VERTE ✓' if _FAIL == 0 else 'ÉCHECS présents'}")
    Path("results_batterie_terrain.json").write_text(
        json.dumps({"pass": _PASS, "fail": _FAIL}, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
