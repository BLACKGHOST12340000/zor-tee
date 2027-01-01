# -*- coding: utf-8 -*-
"""Tests de la doctrine étendue d'axiome (v10.12) : piliers de l'islam,
piliers de la foi, finalité de la création, Iblis — scellés, gardés, persistants."""
import json
import os

import pytest

from zor_tee import axiome as AX
from zor_tee.axiome import (AxiomeError, doctrine_categories, doctrine_complet,
                            finalite_creation, iblis, load_piliers, piliers_digest,
                            piliers_foi, piliers_islam, presente_doctrine,
                            persist_install_etat, verifier_install_etat, verify_piliers)


def test_piliers_islam_cinq():
    e = piliers_islam()
    assert len(e) == 5
    ids = [x["id"] for x in e]
    assert ids == ["PI-1", "PI-2", "PI-3", "PI-4", "PI-5"]
    # le hadith fondateur est cité
    assert any("bukhari:8" in x["refs"] for x in e)


def test_piliers_foi_six():
    e = piliers_foi()
    assert len(e) == 6
    assert [x["id"] for x in e] == ["PF-1", "PF-2", "PF-3", "PF-4", "PF-5", "PF-6"]
    # hadith Jibril
    assert all("bukhari:50" in x["refs"] or "muslim:8" in x["refs"] for x in e)


def test_finalite_creation_coran():
    e = finalite_creation()
    assert len(e) == 5
    refs = {r for x in e for r in x["refs"]}
    assert "quran:51:56" in refs     # l'adoration
    assert "quran:67:2" in refs      # l'épreuve
    assert "muslim:2956" in refs     # prison du croyant (corpus scellé)


def test_iblis_sources():
    e = iblis()
    assert len(e) == 5
    held = [x for x in e if x.get("guard_status") == "review"]
    assert held == [{"id": "IB-5", "guard_status": "review"}]
    refs = {r for x in e if x not in held for r in x["refs"]}
    assert "quran:2:34" in refs      # orgueil / refus de prosternation
    assert "quran:7:12" in refs      # « je suis meilleur que lui »
    assert "quran:15:40" in refs     # serviteurs élus épargnés
    assert "muslim:2813" not in refs  # la notice IB-5 est suspendue


def test_scellement_piliers():
    assert verify_piliers() is True
    d = piliers_digest()
    assert len(d) == 64
    # toute altération change l'empreinte
    data = load_piliers()
    data["piliers_version"] = "falsifié"
    assert AX.core_digest.__module__  # import sain
    alt = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    import hashlib
    assert hashlib.sha256(alt.encode("utf-8")).hexdigest() != d


def test_fail_closed_piliers_alteres(tmp_path, monkeypatch):
    """Le gate doit lever AxiomeError si le fichier piliers diverge du pin."""
    # v10.17.0 (audit chercheurs A1) : altération sur COPIE temporaire — le
    # corpus scellé du paquet n'est plus jamais réécrit in-place.
    original = open(AX._PILIERS_PATH, encoding="utf-8").read()
    copie = tmp_path / "axiome_piliers.json"
    copie.write_text(original, encoding="utf-8")
    monkeypatch.setattr(AX, "_PILIERS_PATH", str(copie))
    falsifie = json.loads(original)
    falsifie["piliers_islam"][0]["corps"] = "contenu injecté"
    copie.write_text(json.dumps(falsifie, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(AxiomeError):
        load_piliers()
    with pytest.raises(AxiomeError):
        presente_doctrine("piliers_islam")
    monkeypatch.undo()
    assert verify_piliers() is True


def test_presente_doctrine_toutes_gardees():
    pr = presente_doctrine()
    assert pr["total"] == 19
    assert set(pr["pending_review"]) == {"PI-4", "IB-5"}
    for cat in doctrine_categories():
        r = presente_doctrine(cat)
        assert r["total"] == {"piliers_islam": 4, "piliers_foi": 6,
                              "finalite_creation": 5, "iblis": 4}[cat]
        for e in r["entrees"]:
            assert e["corps"] and e["reference"] and e["refs"]


def test_categorie_inconnue_fail_closed():
    with pytest.raises(AxiomeError):
        presente_doctrine("categorie_inventee")


def test_doctrine_complet_reorganisee():
    d = doctrine_complet()
    assert set(d.keys()) == {"piliers_islam", "piliers_foi", "finalite_creation",
                             "iblis", "meta"}
    assert d["meta"]["categories"] == doctrine_categories()
    assert d["meta"]["digest"] == AX.PINNED_PILIERS_SHA256[:16]


def test_etat_install_persiste_et_verifie(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_TERRAIN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ZOR_HMAC_SECRET", "k-install")
    etat = persist_install_etat()
    assert etat["axiome"] == "install-v1"
    assert os.path.exists(os.path.join(str(tmp_path), "axiome_install_etat.json"))
    ver = verifier_install_etat()
    assert ver["installe"] is True
    assert ver["core_ok"] and ver["piliers_ok"]


def test_etat_install_detecte_alteration(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_TERRAIN_DATA_DIR", str(tmp_path))
    persist_install_etat(secret="k-install")
    path = os.path.join(str(tmp_path), "axiome_install_etat.json")
    etat = json.loads(open(path, encoding="utf-8").read())
    etat["core_digest"] = "0" * 64  # falsification du digest
    open(path, "w", encoding="utf-8").write(json.dumps(etat, ensure_ascii=False))
    ver = verifier_install_etat()
    assert ver["installe"] is False and ver["core_ok"] is False


def test_etat_install_signature_falsifiee(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOR_TERRAIN_DATA_DIR", str(tmp_path))
    persist_install_etat(secret="k-install")
    path = os.path.join(str(tmp_path), "axiome_install_etat.json")
    etat = json.loads(open(path, encoding="utf-8").read())
    etat["sig"] = "forgerie" * 8
    open(path, "w", encoding="utf-8").write(json.dumps(etat, ensure_ascii=False))
    ver = verifier_install_etat()
    assert ver["installe"] is False and ver["signature_ok"] is False


def test_boot_axiome_inclut_doctrine_saine():
    rep = AX.boot_report()
    assert rep["core_verified"] is True
    assert rep["axiome_first"] is True
