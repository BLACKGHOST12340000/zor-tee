# -*- coding: utf-8 -*-
"""Tests du compartiment TAFSIR (v10.13) : scellement, guard fail-closed,
validation m10 des hadiths cités, citations tafsir, intégration terrain."""
import json
import os

import pytest

from zor_tee import tafsir as TF
from zor_tee.tafsir import (TafsirError, citations_tafsir, load_tafsir, lookup,
                            sources_reconnues, statistiques, tafsir_digest,
                            versets_couverts, verify_tafsir)


def test_scellement_tafsir():
    assert verify_tafsir() is True
    assert len(tafsir_digest()) == 64


def test_statistiques():
    st = statistiques()
    assert st["integrity"] == "verified"
    assert st["entrees"] == 31
    assert st["versets"] == 22
    assert st["par_source"] == {"ibnkathir": 22, "tabari": 3, "baghawi": 3, "muyassar": 3}


def test_sources_reconnues():
    assert sources_reconnues() == ("ibnkathir", "tabari", "baghawi", "muyassar")


def test_lookup_51_56_quatre_sources():
    e = lookup("quran:51:56")
    assert len(e) == 4
    assert {x["source"] for x in e} == set(sources_reconnues())
    e2 = lookup("51:56", source="tabari")  # format court accepté
    assert len(e2) == 1 and e2[0]["source"] == "tabari"
    assert e2[0]["guard_status"] == "review" and "resume" not in e2[0]
    # The sealed summary is still preserved for independent documentary review.
    stored = next(x for x in load_tafsir()["entrees"] if x["id"] == e2[0]["id"])
    assert "adoration" in stored["resume"] or "Zid ibn Aslam" in stored["resume"]
    assert any("resume" in x for x in e)


def test_lookup_2_34_et_7_12_iblis():
    assert len(lookup("quran:2:34")) == 4  # ibnkathir + baghawi + muyassar + tabari
    assert len(lookup("quran:7:12")) == 3  # ibnkathir + tabari + baghawi
    # le contenu clé est présent (fidélité aux tafsirs réels)
    rows = lookup("quran:7:12")
    assert all("resume" not in x for x in rows if x.get("guard_status") == "review")
    resume_712 = " ".join(x["resume"] for x in load_tafsir()["entrees"] if x["ref"] == "quran:7:12")
    assert "meilleur que lui" in resume_712 or "meilleur que Adam" in resume_712
    assert "qiyas" in resume_712  # Ibn Sirin via Tabari / Ibn Abbas via Baghawi


def test_lookup_ref_invalide_fail_closed():
    with pytest.raises(TafsirError):
        lookup("quran:999:1")
    with pytest.raises(TafsirError):
        lookup("pas-une-reference")
    with pytest.raises(TafsirError):
        lookup("quran:51:56", source="source_inventee")


def test_tous_les_resumes_guard_conformes():
    # Every entry remains represented; unresolved summaries stay private.
    total = public = pending = 0
    for ref in versets_couverts():
        for x in lookup(ref):
            total += 1
            if x.get("guard_status") == "review":
                assert set(x) == {"id","ref","source","guard_status"}
                pending += 1
            else:
                assert x["resume"]
                public += 1
    assert total == 31 and public == 13 and pending == 18


def test_refs_citees_toutes_scellees():
    # aucune citation hadith inventée : tout refs_citees existe dans m10
    from zor_tee import m10
    data = load_tafsir()
    for e in data["entrees"]:
        for ref in e.get("refs_citees", []):
            assert ref in m10._VALID_TEXTIDS or ref.startswith("quran:")


def test_citations_tafsir_validation():
    ok, ko = citations_tafsir("cf. tafsir:ibnkathir:51:56 et tafsir:tabari:2:34 ; tafsir:ibnkathir:99:99 est inventé.")
    assert "tafsir:ibnkathir:51:56" in ok
    assert "tafsir:tabari:2:34" in ok
    assert ko == ["tafsir:ibnkathir:99:99"]


def test_fail_closed_corpus_altere(tmp_path, monkeypatch):
    # v10.17.0 (audit chercheurs A1) : l'altération s'opère sur une COPIE
    # temporaire — le corpus scellé du paquet n'est plus jamais réécrit
    # in-place (un SIGKILL entre l'écriture et la restauration falsifiait
    # définitivement le corpus livré).
    original = open(TF._TAFSIR_PATH, encoding="utf-8").read()
    copie = tmp_path / "tafsir_corpus.json"
    copie.write_text(original, encoding="utf-8")
    monkeypatch.setattr(TF, "_TAFSIR_PATH", str(copie))
    falsifie = json.loads(original)
    falsifie["entrees"][0]["resume"] = "contenu injecté"
    copie.write_text(json.dumps(falsifie, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(TafsirError):
        load_tafsir()
    with pytest.raises(TafsirError):
        lookup("quran:51:56")
    with pytest.raises(TafsirError):
        citations_tafsir("tafsir:ibnkathir:51:56")
    monkeypatch.undo()
    assert verify_tafsir() is True


def test_fail_closed_ref_hadith_non_scellee(tmp_path, monkeypatch):
    """Un résumé qui cite un hadith hors corpus m10 refuse tout le compartiment."""
    # v10.17.0 (A1) : copie temporaire — jamais le fichier du paquet.
    original = open(TF._TAFSIR_PATH, encoding="utf-8").read()
    copie = tmp_path / "tafsir_corpus.json"
    copie.write_text(original, encoding="utf-8")
    monkeypatch.setattr(TF, "_TAFSIR_PATH", str(copie))
    falsifie = json.loads(original)
    # remplace la seule ref scellée par un hadith absent du corpus
    for e in falsifie["entrees"]:
        if e.get("refs_citees"):
            e["refs_citees"] = ["bukhari:999999"]
    copie.write_text(json.dumps(falsifie, ensure_ascii=False), encoding="utf-8")
    # le pin diverge d'abord (altération) OU la ref non scellée est détectée :
    # dans tous les cas le contenu est refusé (fail-closed à deux étages)
    with pytest.raises(TafsirError):
        load_tafsir()
    monkeypatch.undo()
    assert verify_tafsir() is True


def test_integration_terrain_citations_tafsir():
    from zor_tee import terrain as TR
    ok, ko = TR.valider_citation("La preuve : Bukhari-8 et tafsir:ibnkathir:51:56 ; mais tafsir:baghawi:1:2 est hors compartiment.")
    assert "bukhari:8" in ok and "tafsir:ibnkathir:51:56" in ok
    assert "tafsir:baghawi:1:2" in ko


def test_integration_terrain_bonus_tafsir(tmp_path):
    """Une citation tafsir vérifiée compte dans le plafond de citations (bonus)."""
    from zor_tee import terrain as TR, tahqiq as T
    t = TR.Terrain(cognitif=lambda q: "", secret="tf", data_dir=str(tmp_path))
    sonde = T._active()[0]
    sq = T._squelette_for(sonde)
    lignes = [l for l in sq.splitlines() if "[MIROIR" not in l and "مرآة" not in l]
    txt = "\n".join(lignes)
    for m in ("Preuves décisives du cadre", "Verdict du cadre configuré",
              "Portée du distracteur", "Dynamique du cadre", "مدار الدافع", "مرآة التحقيق"):
        txt = txt.replace(m, "le cadre")
    res = t.une_manche(question=sonde.question, reponse_forcee=txt.strip())
    assert res.conforme
    assert res.hasanat_provisoire == TR.RECOMPENSE_RECOPIE
    assert res.credit_status == "review_missing"
    assert t.solde()["manches"] == res.hasanat == res.dhanb == 0
