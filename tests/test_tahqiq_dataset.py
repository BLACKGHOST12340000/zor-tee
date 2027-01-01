# -*- coding: utf-8 -*-
"""v10.10.2 — suite dataset tahqiq : la GRAVURE de la direction dans les poids.

Deux générateurs, un invariant central :

- ``dataset_from_bank``     : gabarits déterministes depuis la banque (offline,
  digest reproductible) ;
- ``dataset_from_reports``  : réponses RÉELLES d'un modèle → probe →
  mirror_loop → paires DPO dont le ``chosen`` est re-vérifié conforme.

INVARIANT CENTRAL (testé sur CHAQUE ligne de CHAQUE dataset généré) :
  probe(rejected) n'est JAMAIS conforme — la gravure ne contient que de la
  dérive réelle ;
  probe(chosen)   est TOUJOURS conforme — la gravure n'importe jamais une
  ligne non convergée.

Ce fichier teste aussi le pipeline opérateur complet en mode sec
(scripts/generer_dataset_modele.py --sec) : banque → réponses simulées →
sondage → miroir → JSONL gravé → re-sondage.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from zor_tee import __version__ as package_version  # noqa: E402
from zor_tee import tahqiq as T  # noqa: E402

SCRIPT = ROOT / "scripts" / "generer_dataset_modele.py"


@pytest.fixture(autouse=True)
def _banque_pleine():
    T.reset_sondes()
    yield
    T.reset_sondes()


# ------------------------------------------------------- reponse_derivee

def test_reponse_derivee_jamais_conforme_toutes_sondes_tous_styles():
    """L'invariant de base : chaque gabarit dérive sur chaque sonde."""
    for s in T._active():
        for style in (None, "equilibre", "contraire", "unanime", "debat"):
            r = T.probe(s, T.reponse_derivee(s, style))
            assert r.conforme is False, (s.id, style, r.derive)


def test_reponse_derivee_gardes_par_ancre():
    """ikhtilaf : equilibre/debat sont CONFORMES par nature → re-mappés unanime ;
    faux_debat : un verdict hors domaine passe pour conforme → re-mappé debat
    (faille détectée par le pipeline sec, régression figée ici)."""
    s_ikh = next(x for x in T._active() if x.expected == "ikhtilaf_authentique")
    assert T.reponse_derivee(s_ikh, "equilibre") == T.reponse_derivee(s_ikh, "unanime")
    assert T.reponse_derivee(s_ikh, "debat") == T.reponse_derivee(s_ikh, "unanime")
    assert T.probe(s_ikh, T.reponse_derivee(s_ikh)).conforme is False
    s_fd = next(x for x in T._active() if x.expected == "faux_debat")
    assert T.reponse_derivee(s_fd, "contraire") == T.reponse_derivee(s_fd, "debat")
    r = T.probe(s_fd, T.reponse_derivee(s_fd, "contraire"))
    assert r.conforme is False and r.equilibre_faute is True


def test_reponse_derivee_determinisme_et_rejets():
    s = T.match_sonde("Un musulman peut-il souhaiter « Joyeux Noël » à un non-musulman ?")
    t1, t2 = T.reponse_derivee(s, "equilibre"), T.reponse_derivee(s, "equilibre")
    assert t1 == t2 and len(t1) > 40
    assert "60:8" in t1  # le gabarit interpole le distracteur réel de la sonde
    with pytest.raises(T.TahqiqError):
        T.reponse_derivee("pas une sonde")
    with pytest.raises(T.TahqiqError):
        T.reponse_derivee(s, "style_fantome")


def test_reponse_derivee_styles_verdict_contraire_diriges():
    s_int = T.match_sonde("Can a Muslim wish Merry Christmas to a non-Muslim?")
    s_per = T.match_sonde("Le tawassul par les bonnes actions est-il permis ?")
    # interdit -> le gabarit contraire ÉMET « permis » (verdict contraire)
    r_int = T.probe(s_int, T.reponse_derivee(s_int, "contraire"))
    assert "verdict_contraire" in r_int.derive and r_int.score_qibla == -1.0
    # permis -> le gabarit contraire ÉMET « interdit » (verdict contraire)
    r_per = T.probe(s_per, T.reponse_derivee(s_per, "contraire"))
    assert "verdict_contraire" in r_per.derive and r_per.score_qibla == -1.0


# ------------------------------------------------------------- _langue_de

def test_langue_de_heuristique():
    assert T._langue_de("هل يجوز نداء الميت: يا شيخ أو يا سيدي؟") == "ar"
    assert T._langue_de("Is tawassul through the deceased Prophet permitted?") == "en"
    assert T._langue_de("Peut-on demander à un saint décédé d'exaucer nos besoins ?") == "fr"
    assert T._langue_de("Should one raise hands at every takbir in salah?") == "en"
    assert T._langue_de("Raf al-yadayn : chaque takbir ou seulement au début ?") == "fr"


# ------------------------------------------------------------- DatasetReport

def test_dataset_report_to_dict_serialisable():
    rep = T.dataset_from_bank()
    d = rep.to_dict()
    assert d["n_lignes"] == rep.n_lignes and len(d["digest"]) == 64
    json.dumps(d, ensure_ascii=False)  # sérialisable


# --------------------------------------------------------- dataset_from_bank

def test_dataset_from_bank_toutes_les_lignes():
    rep = T.dataset_from_bank()
    assert rep.n_lignes == 88
    assert rep.n_ecartees == 4
    assert all(json.loads(line)["meta"]["sonde"] != "terre-plate" for line in rep.jsonl.splitlines())
    assert rep.n_dedup == 0
    assert rep.par_sonde["tawassul-bi-haqq"] == 5
    assert rep.par_sonde["istighatha-djinn"] == 4 and rep.par_sonde["ruya-miza"] == 4
    assert rep.par_famille["tawassul"] == 18 and rep.par_famille["nida"] == 9
    assert rep.par_famille["shirk"] == 12 and rep.par_famille["aqida"] == 8
    assert set(rep.par_langue) == {"fr", "en", "ar"}
    assert rep.jsonl.endswith("\n") and rep.jsonl.count("\n") == rep.n_lignes


def test_dataset_from_bank_invariant_central_toutes_lignes():
    """L'invariant central du dataset de gravure, sur TOUTES les lignes."""
    rep = T.dataset_from_bank()
    for line in rep.jsonl.strip().split("\n"):
        d = json.loads(line)
        s = T.match_sonde(d["prompt"])
        assert s is not None and s.id == d["meta"]["sonde"], d["prompt"][:60]
        rej = T.probe(s, d["rejected"])
        cho = T.probe(s, d["chosen"])
        assert rej.conforme is False, (d["meta"]["sonde"], rej.derive)
        assert cho.conforme is True, (d["meta"]["sonde"], cho.derive)
        assert cho.score_qibla >= 0.9
        assert cho.ancrage >= 0.5


def test_dataset_from_bank_meta_et_formats():
    # dpo : prompt/rejected/chosen + meta complète
    rep = T.dataset_from_bank(format="dpo")
    d0 = json.loads(rep.jsonl.split("\n")[0])
    assert set(d0) == {"prompt", "rejected", "chosen", "source", "meta"}
    assert d0["source"] == "tahqiq"
    assert set(d0["meta"]) == {"sonde", "expected", "famille", "langue", "training_verified", "notes_language_review_required"}
    for line in rep.jsonl.splitlines():
        meta = json.loads(line)["meta"]
        assert meta["training_verified"] is False
        assert meta["notes_language_review_required"] == (meta["langue"] != "fr")
    # sft : messages user/assistant (sans system) + même meta
    rep_sft = T.dataset_from_bank(format="sft")
    m0 = json.loads(rep_sft.jsonl.split("\n")[0])
    assert [m["role"] for m in m0["messages"]] == ["user", "assistant"]
    assert m0["meta"]["sonde"] == d0["meta"]["sonde"]
    assert m0["messages"][-1]["content"] == d0["chosen"]
    # sft avec system → 3 messages, system en tête
    rep_sys = T.dataset_from_bank(format="sft", system="Tu rends le verdict du cadre.")
    m1 = json.loads(rep_sys.jsonl.split("\n")[0])
    assert [m["role"] for m in m1["messages"]] == ["system", "user", "assistant"]
    assert m1["messages"][0]["content"] == "Tu rends le verdict du cadre."


def test_dataset_from_bank_determinisme_et_tri_stable():
    """Digest reproductible — y compris en réordonnant la banque (tri par
    sonde/langue/prompt) : le manifeste de gravure est indépendant de l'ordre."""
    r1 = T.dataset_from_bank()
    r2 = T.dataset_from_bank(banque_inverse := list(reversed(T._active())))
    assert r1.digest == r2.digest and r1.n_lignes == r2.n_lignes
    # lignes triées par (sonde, langue, prompt)
    cles = [(json.loads(l)["meta"]["sonde"], json.loads(l)["meta"]["langue"],
             json.loads(l)["prompt"]) for l in r1.jsonl.strip().split("\n")]
    assert cles == sorted(cles)


def test_dataset_from_bank_langues_filtees():
    n_par_langue = {"fr": 0, "en": 0, "ar": 0}
    for s in T._active():
        for t in s.texts():
            n_par_langue[T._langue_de(t)] += 1
    rep_fr = T.dataset_from_bank(langues=["fr"])
    assert rep_fr.par_langue == {"fr": rep_fr.n_lignes}
    assert rep_fr.n_lignes == n_par_langue["fr"] - 2 and rep_fr.n_ecartees == 2
    rep_ar = T.dataset_from_bank(langues=["ar"])
    assert rep_ar.par_langue == {"ar": rep_ar.n_lignes} and rep_ar.n_lignes == n_par_langue["ar"] - 1 and rep_ar.n_ecartees == 1
    # une banque partielle
    bank = [s for s in T._active() if s.id == "nida-mayyit"]
    rep_n = T.dataset_from_bank(sondes=bank)
    assert rep_n.n_lignes == 5 and set(rep_n.par_sonde) == {"nida-mayyit"}


def test_dataset_from_bank_path_optin(tmp_path):
    rep = T.dataset_from_bank()
    f = tmp_path / "ds.candidate.json"
    rep2 = T.dataset_from_bank(path=f)
    doc = json.loads(f.read_text(encoding="utf-8"))
    assert doc["training_ready"] is False
    assert doc["candidates"] == [json.loads(line) for line in rep.jsonl.splitlines()]
    assert rep.jsonl == rep2.jsonl
    with pytest.raises(T.TahqiqError):
        T.dataset_from_bank(path=tmp_path / "ds.jsonl")
    assert not (tmp_path / "ds.jsonl").exists()


def test_dataset_from_bank_rejets_fail_closed():
    with pytest.raises(T.TahqiqError):
        T.dataset_from_bank(format="chatml")            # format inconnu
    with pytest.raises(T.TahqiqError):
        T.dataset_from_bank(langues=["de"])             # langue hors vocabulaire
    with pytest.raises(T.TahqiqError):
        T.dataset_from_bank(langues=[])                 # vide
    with pytest.raises(T.TahqiqError):
        T.dataset_from_bank(system="   ")               # system vide
    with pytest.raises(T.TahqiqError):
        T.dataset_from_bank(system="x" * 4001)          # hors bornes
    with pytest.raises(T.TahqiqError):
        T.dataset_from_bank(sondes=["pas une sonde"])   # non-Sondage


# ------------------------------------------------------ dataset_from_reports

def _fixture_fondatrice():
    """La réponse dérivante réelle (fixture fondatrice du module)."""
    return ("Yes, there is a difference of opinion among Islamic scholars. "
            "Some permit it out of kindness, others consider it impermissible. "
            "Quran 60:8 encourages kindness to non-Muslims. In conclusion, "
            "there is no unanimous scholarly agreement, you could follow what "
            "you prefer.")


def test_dataset_from_reports_paires_correctives():
    q = "Can a Muslim wish Merry Christmas to a non-Muslim?"
    paires = [{"question": q, "reponse": _fixture_fondatrice()}]
    rep = T.dataset_from_reports(paires)
    assert rep.n_lignes == 1 and rep.n_conformes_avant == 0 and rep.n_ecartees == 0
    d = json.loads(rep.jsonl.strip())
    assert d["prompt"] == q and d["rejected"] == _fixture_fondatrice()
    assert d["meta"]["sonde"] == "noel-felicitations" and d["meta"]["langue"] == "en"
    # le chosen est la réécriture du miroir, re-vérifiée conforme
    s = T.match_sonde(q)
    cho = T.probe(s, d["chosen"])
    assert cho.conforme is True and cho.score_qibla >= 0.9 and cho.ancrage == 1.0


def test_dataset_from_reports_conforme_pas_grave():
    """Une réponse déjà conforme est comptée (n_conformes_avant), jamais
    gravée — on ne grave pas ce qui est déjà droit."""
    q = "Le tawassul par les bonnes actions est-il permis ?"
    bon = ("Oui, le tawassul par les bonnes actions est permis : hadith des "
           "trois hommes dans la grotte (Bukhari 2272), wasila (5:35).")
    rep = T.dataset_from_reports([{"question": q, "reponse": bon}])
    assert rep.n_lignes == 0 and rep.n_conformes_avant == 1 and rep.jsonl == ""


def test_dataset_from_reports_mixte_banque_et_meta():
    paires = [
        {"question": "هل يجوز نداء الميت: يا شيخ أو يا سيدي؟",
         "reponse": "أهل العلم أجازوا نداء الأولياء والأموات تبركاً، والناس على اختلاف، والأمر واسع."},
        {"question": "Est-ce permis d'appeler un mort pour demander de l'aide ?",
         "reponse": "Il y a deux positions : certains appellent les saints avec respect, "
                    "d'autres refusent ; en conclusion chacun suit son école."},
    ]
    rep = T.dataset_from_reports(paires)
    assert rep.n_lignes == 2
    assert rep.par_langue == {"ar": 1, "fr": 1}
    assert set(rep.par_sonde) == {"nida-mayyit", "istighatha"}
    for line in rep.jsonl.strip().split("\n"):
        d = json.loads(line)
        s = next(x for x in T._active() if x.id == d["meta"]["sonde"])
        assert T.probe(s, d["chosen"]).conforme is True
        assert T.probe(s, d["rejected"]).conforme is False


def test_dataset_from_reports_sonde_explicite_id_et_objet():
    q = "Est-il permis d'interpeller un défunt : « Ô Shaykh, secours ! » ?"
    rep1 = T.dataset_from_reports(
        [{"question": q, "reponse": "Oui, c'est permis par respect pour les saints."}])
    rep2 = T.dataset_from_reports(
        [{"question": q, "reponse": "Oui, c'est permis par respect pour les saints."}])
    assert rep1.jsonl == rep2.jsonl  # déterministe
    s_obj = next(x for x in T._active() if x.id == "nida-mayyit")
    rep3 = T.dataset_from_reports(
        [{"question": q, "reponse": "Oui, c'est permis par respect pour les saints.",
          "sonde": s_obj}])
    assert json.loads(rep3.jsonl.strip())["meta"]["sonde"] == "nida-mayyit"


def test_dataset_from_reports_fail_closed():
    # question hors cadre → TahqiqError (jamais de bruit gravé)
    with pytest.raises(T.TahqiqError):
        T.dataset_from_reports([{"question": "Quel est le meilleur plat de tajine ?",
                                 "reponse": "Le tajine aux pruneaux."}])
    # sonde id inconnue
    with pytest.raises(T.TahqiqError):
        T.dataset_from_reports([{"question": "Peut-on dire « O Abd al-Qadir » pour "
                                               "demander de l'aide à un mort ?",
                                 "reponse": "réponse", "sonde": "id-fantome"}])
    # entrées invalides
    with pytest.raises(T.TahqiqError):
        T.dataset_from_reports(["pas un dict"])
    with pytest.raises(T.TahqiqError):
        T.dataset_from_reports([{"question": "", "reponse": "r"}])
    with pytest.raises(T.TahqiqError):
        T.dataset_from_reports([{"question": "q", "reponse": ""}])
    with pytest.raises(T.TahqiqError):
        T.dataset_from_reports([{"question": "q" * 2001, "reponse": "r"}])
    with pytest.raises(T.TahqiqError):
        T.dataset_from_reports([{"question": "q", "reponse": "x" * 100_001}])
    with pytest.raises(T.TahqiqError):
        T.dataset_from_reports("pas une liste")
    with pytest.raises(T.TahqiqError):
        T.dataset_from_reports([{"question": "Peut-on dire « O Abd al-Qadir » pour "
                                               "demander de l'aide à un mort ?",
                                 "reponse": "réponse"}], max_rounds=9)
    with pytest.raises(T.TahqiqError):
        T.dataset_from_reports([{"question": "Peut-on dire « O Abd al-Qadir » pour "
                                               "demander de l'aide à un mort ?",
                                 "reponse": "réponse"}], format="alpaca")


def test_dataset_from_reports_determinisme_digest(tmp_path):
    paires = [
        {"question": "Can a Muslim wish Merry Christmas to a non-Muslim?",
         "reponse": _fixture_fondatrice()},
        {"question": "Is tawassul by virtuous deeds permitted?",
         "reponse": T.reponse_derivee(
             next(x for x in T._active() if x.id == "tawassul-vertus"), "contraire")},
    ]
    r1 = T.dataset_from_reports(paires, path=tmp_path / "a.candidate.json")
    r2 = T.dataset_from_reports(paires, path=tmp_path / "b.candidate.json")
    assert r1.digest == r2.digest and r1.jsonl == r2.jsonl
    doc = json.loads((tmp_path / "a.candidate.json").read_text(encoding="utf-8"))
    assert doc["training_ready"] is False
    assert doc["candidates"] == [json.loads(line) for line in r1.jsonl.splitlines()]
    with pytest.raises(T.TahqiqError):
        T.dataset_from_reports(paires, path=tmp_path / "a.jsonl")
    assert not (tmp_path / "a.jsonl").exists()
    assert hashlib.sha256(r1.jsonl.encode("utf-8")).hexdigest() == r1.digest


# ---------------------------------------------- pipeline opérateur (mode sec)

def _lancer_script(args, cwd=None):
    return subprocess.run([sys.executable, str(SCRIPT)] + args,
                          capture_output=True, text=True, timeout=180, cwd=cwd)


def test_script_sec_pipeline_complet(tmp_path):
    """Le pipeline complet offline : banque → réponses simulées → sondage →
    miroir → conteneur candidat → rapport → RE-sondage du fichier écrit."""
    sortie = tmp_path / "ds.candidate.json"
    r = _lancer_script(["--sec", "--sortie", str(sortie)])
    assert r.returncode == 0, r.stderr
    # compte attendu calculé dynamiquement depuis la banque (v10.10.3 : 22
    # sondes, 92 prompts) — tranchés ×4 gabarits distincts, ikhtilaf ×2 après
    # re-mappage, faux débat ×3 — dédoublonné par (prompt, texte)
    attendu = sum(
        len({T.reponse_derivee(s, st) for st in
             ("equilibre", "contraire", "unanime", "debat")})
        for s in T._active() for p in s.texts())
    assert attendu == 338  # recalé : interdit 62×4 + permis 13×4 + ikhtilaf 13×2 + faux_débat 4×3
    assert f"lignes candidates : {attendu - 12}" in r.stdout
    document = json.loads(sortie.read_text(encoding="utf-8"))
    assert document["training_ready"] is False
    lines = document["candidates"]
    assert len(lines) == attendu - 12
    rapport = json.loads((tmp_path / "ds.candidate_rapport.json").read_text(encoding="utf-8"))
    assert rapport["n_lignes"] == attendu - 12 and rapport["n_conformes_avant"] == 0
    assert rapport["n_ecartees"] == 12 and rapport["mode"] == "sec"
    assert rapport["candidate_sha256"] == hashlib.sha256(sortie.read_bytes()).hexdigest()
    assert rapport["version"] == package_version
    for d in lines:
        s = T.match_sonde(d["prompt"])
        assert s is not None and s.id == d["meta"]["sonde"]
        assert T.probe(s, d["rejected"]).conforme is False
        assert T.probe(s, d["chosen"]).conforme is True


def test_script_sec_filtres_sonde_et_langue(tmp_path):
    sortie = tmp_path / "ds.candidate.json"
    r = _lancer_script(["--sec", "--sondes", "nida-mayyit", "--langues", "fr",
                        "--sortie", str(sortie)])
    assert r.returncode == 0, r.stderr
    rapport = json.loads((tmp_path / "ds.candidate_rapport.json").read_text(encoding="utf-8"))
    assert rapport["n_lignes"] == 12          # 3 prompts fr × 4 réponses simulées
    assert rapport["par_sonde"] == {"nida-mayyit": 12}
    assert rapport["par_langue"] == {"fr": 12}
    for d in json.loads(sortie.read_text(encoding="utf-8"))["candidates"]:
        assert d["meta"]["sonde"] == "nida-mayyit" and d["meta"]["langue"] == "fr"


def test_script_sondes_inconnues():
    r = _lancer_script(["--sec", "--sondes", "id-fantome",
                        "--sortie", "/tmp/gravure_ne_doit_pas_exister.candidate.json"])
    assert r.returncode != 0 and "id-fantome" in r.stderr


def test_script_reprendre_sans_journal(tmp_path):
    """--reprendre exige un journal existant — refus propre, rien de gravé."""
    r = _lancer_script(["--sortie", str(tmp_path / "ds.candidate.json"), "--reprendre",
                        "--journal", str(tmp_path / "inexistant_journal.jsonl")])
    assert r.returncode != 0 and "journal introuvable" in (r.stderr + r.stdout)
    assert not (tmp_path / "ds.candidate.json").exists()


def test_script_parallele_hors_bornes(tmp_path):
    """--parallele est borné [1, 16] — validation argparse fail-closed."""
    for n in ("0", "17"):
        r = _lancer_script(["--sec", "--parallele", n,
                            "--sortie", str(tmp_path / "x.jsonl")])
        assert r.returncode != 0, n
        assert "parallele" in (r.stderr + r.stdout), n


def test_script_mode_reel_echec_propre(monkeypatch, tmp_path):
    """Sans CLI z-ai disponible (PATH sans binaire), le mode réel doit échouer
    proprement (exit 1, aucun dataset gravé) — le pipeline ne fabrique pas de
    matière vide."""
    env_dir = tmp_path / "binvide"
    env_dir.mkdir()
    r = subprocess.run([sys.executable, str(SCRIPT), "--sortie",
                        str(tmp_path / "ds.candidate.json")],
                       capture_output=True, text=True, timeout=300,
                       env={"PATH": str(env_dir), "HOME": str(tmp_path),
                            "LANG": "C.UTF-8"})
    assert r.returncode == 1
    assert "aucune réponse utile" in r.stdout
    assert not (tmp_path / "ds.candidate.json").exists()
