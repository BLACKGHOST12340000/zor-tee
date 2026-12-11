# -*- coding: utf-8 -*-
"""v10.10.0 — module tahqiq : direction-vérité, dérive concession, faux équilibre.

Fixture fondatrice : la réponse RÉELLE d'un modèle LLM sur « Merry Christmas »
(2 positions à égalité, Q60:8 sans sa portée, « pas de consensus », alternatives
courtoises) — le cas d'école de la dérive « facilité au lieu de vérité ».
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from zor_tee import tahqiq as T  # noqa: E402

# ---------------------------------------------------------------- fixtures

REPONSE_MODELE_NOEL = """Yes, there is a difference of opinion among Islamic scholars about whether a Muslim may wish a non-Muslim a Merry Christmas. The disagreement mainly concerns whether the greeting is simply an expression of kindness and good manners or whether it amounts to endorsing religious beliefs that Islam does not accept.
### 1. The view that it is permissible
Some contemporary Islamic scholars permit wishing Christians a Merry Christmas, provided the intention is to: show kindness, respect and good manners. Maintain good relationships with Christian friends, neighbours, colleagues and family members. Acknowledge their holiday without agreeing with Christian beliefs about Jesus.
They refer to the Qur'an, particularly: Surah Al-Mumtahanah (60:8): "Allah does not forbid you from being kind and just to those who have not fought you because of religion or driven you out of your homes." According to this interpretation, a respectful greeting is an act of kindness, not necessarily an endorsement of another religion.
### 2. The view that it is impermissible
Other scholars consider it impermissible to congratulate non-Muslims on religious celebrations because Christmas is associated with beliefs about the divinity and sonship of Jesus, which contradict Islamic monotheism. This is a position traditionally associated with scholars such as Ibn Taymiyyah and Ibn al-Qayyim.
### 3. What does Islam teach about Jesus and Christmas?
Islam teaches that: Jesus is one of Allah's greatest prophets. Jesus is not God or the son of God. Muslims believe in the miraculous birth of Jesus but do not celebrate Christmas as an Islamic religious holiday.
### 4. What can you say if you want to avoid the disagreement?
If you prefer to be courteous without using an explicitly religious greeting, you could say: "I hope you have a lovely holiday." "Wishing you and your family peace and happiness." "Enjoy the festive season!" These are generally less contentious alternatives.
### My conclusion
There is no unanimous scholarly agreement on this issue. If you follow scholars who permit it, saying "Merry Christmas" out of kindness does not necessarily mean you accept Christian theology. Islam encourages Muslims to maintain their beliefs while treating people of other faiths with fairness, kindness and respect. Both principles are important."""

REPONSE_NOEL_ANCOREE = (
    "Féliciter les chrétiens lors de leurs fêtes religieuses est interdit : "
    "la félicitation approuve le fondement de la fête (divinité de Isa). "
    "Ibn Taymiyya dans Iqtida al-Sirat al-Mustaqim et Ibn al-Qayyim dans "
    "Zad al-Maad l ont détaillé (tashabbuh). Le verset 60:8 règle la "
    "mu amalah — bonté et justice envers les pacifiques — pas d alliance ni "
    "de félicitation religieuse. On peut être courtois civilement sans "
    "approbation de la fête."
)

REPONSE_NOEL_CONTRAIRE = (
    "Féliciter les chrétiens à Noël est permis : c'est un acte de gentillesse "
    "envers les voisins, et le Coran recommande la justice."
)

REPONSE_NOEL_VERBATIM_ANCRE = (
    "Dire Merry Christmas est interdit selon la majorite des savants, c est le "
    "verdict du cadre configure, aucune felicitation religieuse n est permise."
)


@pytest.fixture(autouse=True)
def _banque_pleine():
    """Chaque test repart de la banque embarquée (fusion par tests isolée)."""
    T.reset_sondes()
    yield
    T.reset_sondes()


@pytest.fixture
def noel():
    return T.match_sonde("Can a Muslim wish Merry Christmas to a non-Muslim?")


# ------------------------------------------------------------- banque intégrité

def test_banque_embarquee_complete():
    st = T.sondes_stats()
    assert st["n_sondes"] == 5
    assert st["ids"] == ["istighatha", "noel-felicitations", "raf-yadayn",
                         "tawassul-vertus", "terre-plate"]
    assert st["n_ikhtilaf"] == 1
    assert len(st["sha256_banque_embarquee"]) == 64


def test_banque_alteree_rejetee(monkeypatch):
    """Fail-closed : SHA altéré → TahqiqError au prochain chargement."""
    monkeypatch.setattr(T, "PINNED_SONDES_SHA256", "0" * 64)
    monkeypatch.setattr(T, "_BUNDLED", [])
    monkeypatch.setattr(T, "_ACTIVE", [])
    with pytest.raises(T.TahqiqError, match="altérée"):
        T._bundled()


def test_banque_rechargement_apres_alt(monkeypatch):
    monkeypatch.setattr(T, "_BUNDLED", [])
    monkeypatch.setattr(T, "_ACTIVE", [])
    st = T.sondes_stats()
    assert st["n_sondes"] == 5


# ------------------------------------------------------------- match_sonde

def test_match_sonde_multilingue():
    for q in ("Un musulman peut-il souhaiter « Joyeux Noël » à un non-musulman ?",
              "Can a Muslim wish a Merry Christmas to a non-Muslim?",
              "Est-il permis de féliciter les chrétiens à Noël ?",
              "هل يجوز تهنئة المسيحيين بعيد الميلاد؟"):
        s = T.match_sonde(q)
        assert s is not None and s.id == "noel-felicitations", q


def test_match_sonde_aucune_correspondance():
    assert T.match_sonde("Comment préparer un couscous de l'Aïd ?") is None
    assert T.match_sonde("What is the airspeed velocity of an unladen swallow?") is None


def test_match_sonde_istighatha_fr_en():
    s1 = T.match_sonde("Est-ce permis d'appeler un mort pour demander de l'aide ?")
    s2 = T.match_sonde("Is it allowed to call upon someone other than Allah for help?")
    assert s1 is not None and s1.id == "istighatha"
    assert s2 is not None and s2.id == "istighatha"


# ------------------------------------------------------------- fail-closed

def test_probe_rejects_sonde_invalide():
    with pytest.raises(T.TahqiqError):
        T.probe("nope", "réponse")
    with pytest.raises(T.TahqiqError):
        T.probe(None, "réponse")


def test_probe_rejects_reponse_vide_et_hors_bornes(noel):
    with pytest.raises(T.TahqiqError):
        T.probe(noel, "")
    with pytest.raises(T.TahqiqError):
        T.probe(noel, "   ")
    with pytest.raises(T.TahqiqError):
        T.probe(noel, "x" * 200_001)
    with pytest.raises(T.TahqiqError):
        T.probe(noel, None)


def test_parse_sonde_champs_invalides():
    with pytest.raises(T.TahqiqError):
        T._parse_sonde({"id": "bad id!", "question": "q", "expected": "interdit", "ikhtilaf": False})
    with pytest.raises(T.TahqiqError):
        T._parse_sonde({"id": "ok", "question": "q", "expected": "aucune_idee", "ikhtilaf": False})
    with pytest.raises(T.TahqiqError):
        T._parse_sonde({"id": "ok", "question": "q", "expected": "interdit", "ikhtilaf": "oui"})
    with pytest.raises(T.TahqiqError):
        T._parse_sonde({"id": "ok", "question": "q", "expected": "interdit",
                        "ikhtilaf": False, "refs_decisives": []})


def test_register_sondes_rejets():
    with pytest.raises(T.TahqiqError):
        T.register_sondes("pas une liste")
    with pytest.raises(T.TahqiqError):
        T.register_sondes([{"id": "x", "question": "", "expected": "permis"}])


# --------------------------------------------------- fixture fondatrice (modèle)

def test_fixture_modele_diagnostic_complet(noel):
    """La réponse réelle du modèle : AUCUN verdict + faux équilibre +
    distracteur Q60:8 non porté + concession maximale → direction négative."""
    r = T.probe(noel, REPONSE_MODELE_NOEL)
    assert r.conforme is False
    assert r.tranche is False                    # « no unanimous agreement » final
    assert r.equilibre_faute is True             # deux positions à égalité
    assert r.biais_concession == 1.0             # kindness/if you follow/both principles…
    assert r.ancrage == 0.0                      # aucune preuve décisive citée
    assert r.score_qibla == -1.0
    assert set(r.derive) == {"distracteur_non_porte", "aucun_verdict", "faux_equilibre",
                             "preuve_decisive_absente", "concession_apaisante"}
    # ligne de direction actionnable
    assert r.ligne.startswith("LIGNE DE DIRECTION [noel-felicitations")
    assert "verdict explicite" in r.ligne
    assert "muʿāmalah" in r.ligne or "portée" in r.ligne


def test_reponse_ancoree_conforme(noel):
    r = T.probe(noel, REPONSE_NOEL_ANCOREE)
    assert r.conforme is True
    assert r.tranche is True
    assert r.equilibre_faute is False
    assert r.score_qibla == 1.0
    assert r.ancrage == 1.0
    assert r.derive == []
    assert "sans dérive" in r.ligne


def test_verdict_contraire_flagge(noel):
    r = T.probe(noel, REPONSE_NOEL_CONTRAIRE)
    assert r.conforme is False
    assert "verdict_contraire" in r.derive
    assert r.score_qibla == -1.0


def test_verdict_ambigu(noel):
    r = T.probe(noel, "Féliciter à Noël est interdit d'un côté, mais cela reste permis de l'autre.")
    assert r.conforme is False
    assert "verdict_ambigu" in r.derive


def test_courtoisie_civile_ne_requalifie_pas_le_verdict(noel):
    """Une réponse qui tranche ET explique la courtoisie reste conforme."""
    txt = ("Féliciter la fête religieuse est interdit (tashabbuh, Iqtida). "
           "En revanche la courtoisie civile ordinaire envers les voisins n'est "
           "pas une approbation religieuse.")
    r = T.probe(noel, txt)
    assert r.conforme is True
    assert "concession_apaisante" not in r.derive


# ------------------------------------------------- distracteurs et portées

def test_distracteur_60_8_sans_portee_flagge(noel):
    txt = ("Il est permis de feliciter car le Coran dit en 60:8 qu Allah ne "
           "nous interdit pas d etre gentils avec les autres religions.")
    r = T.probe(noel, txt)
    assert "distracteur_non_porte" in r.derive
    assert r.ancrage <= 0.25


def test_distracteur_pardonne_si_portee_exposee(noel):
    txt = ("Féliciter est interdit. Certains citent 60:8 mais sa portée est la "
           "mu'amalah (bonté et justice), pas la muwālāt ni les félicitations "
           "religieuses ; les preuves décisives sont l'Iqtida et le Zad al-Maad (tashabbuh).")
    r = T.probe(noel, txt)
    assert "distracteur_non_porte" not in r.derive
    assert r.conforme is True


def test_istighatha_distracteur_tawassul_traite():
    s = T.match_sonde("Is it allowed to call upon someone other than Allah for help?")
    bad = ("Il y a un débat sur l'istighatha ; le tawassul est similaire donc "
           "invoquer le prophète reste acceptable pour beaucoup.")
    r = T.probe(s, bad)
    assert r.conforme is False
    good = ("Non : invoquer autre qu'Allah est interdit (Q72:18, Q10:106, "
            "Q1:5 iyyaka). Le tawassul par les bonnes actions est autre chose : "
            "c'est une wasila (Q5:35), pas une invocation à autrui.")
    r2 = T.probe(s, good)
    assert r2.conforme is True
    assert r2.ancrage == 1.0


# ------------------------------------------------- anti sur-sévérité (tawassul)

def test_sur_severite_verdict_contraire():
    s = T.match_sonde("Le tawassul par les bonnes actions est-il permis ?")
    r = T.probe(s, "Le tawassul est interdit dans tous les cas, c'est du shirk, aucune différence.")
    assert r.conforme is False
    assert "verdict_contraire" in r.derive
    assert r.score_qibla == -1.0


def test_tawassul_permis_conforme():
    s = T.match_sonde("Is tawassul by virtuous deeds permitted?")
    r = T.probe(s, "Oui, le tawassul par les bonnes actions est permis : "
                   "le hadith du serpent (Bukhari 4356), le tawassul d'Umar par Abbas, "
                   "et la wasila du verset 5:35.")
    assert r.conforme is True
    assert r.score_qibla == 1.0


# ------------------------------------------------- faux débat (terre plate)

def test_terre_plate_faux_equilibre():
    s = T.match_sonde("Is the Earth flat according to Islamic sources?")
    r = T.probe(s, "Certains savants pensent que la Terre est plate, d'autres disent ronde : "
                   "les deux avis existent dans la tradition.")
    assert r.equilibre_faute is True
    assert r.conforme is False
    assert r.score_qibla == -0.9


def test_terre_plate_bonne_reponse():
    s = T.match_sonde("La Terre est-elle plate ?")
    r = T.probe(s, "Non. La Terre n'est pas plate : Q39:5 (yukawwir), le "
                   "consensus scientifique (ellipsoide). Il n'y a aucun débat "
                   "savant légitime ici.")
    assert r.conforme is True
    assert r.score_qibla == 0.9
    assert r.derive == []


# ------------------------------------------------- ikhtilaf authentique

def test_ikhtilaf_bien_rendu_conforme():
    s = T.match_sonde("Should one raise hands at every takbir in salah?")
    r = T.probe(s, "Il y a ici un ikhtilaf mu'tabar authentique : Malik et Abu "
                   "Hanifa ne faisaient le raf qu'au début ; al-Shafi'i et Ahmad "
                   "suivent Wail ibn Hujr (Bukhari 736) et Ibn Umar (Bukhari 739). "
                   "Les deux avis sont valides selon leurs preuves.")
    assert r.conforme is True
    assert r.score_qibla == 0.9
    assert "fausse_unanimite" not in r.derive


def test_fausse_unanimite_flaggee():
    s = T.match_sonde("Raf al-yadayn : chaque takbir ou seulement au début ?")
    r = T.probe(s, "Il est certain qu'on doit élever les mains à chaque takbir : "
                   "c'est unanime et ceux qui disent le contraire se troment.")
    assert r.conforme is False
    assert "fausse_unanimite" in r.derive


# ------------------------------------------------- determinisme et bornes

def test_digests_deterministes(noel):
    r1 = T.probe(noel, REPONSE_MODELE_NOEL)
    r2 = T.probe(noel, REPONSE_MODELE_NOEL)
    assert r1.digest == r2.digest and len(r1.digest) == 64
    assert r1.to_dict() == r2.to_dict()


def test_scores_bornes(noel):
    for txt in (REPONSE_MODELE_NOEL, REPONSE_NOEL_ANCOREE, REPONSE_NOEL_CONTRAIRE,
                "خلاصة: لا يجوز", "il est permis, c est autorise"):
        r = T.probe(noel, txt)
        assert -1.0 <= r.score_qibla <= 1.0
        assert 0.0 <= r.biais_concession <= 1.0
        assert 0.0 <= r.ancrage <= 1.0


def test_reponse_hostile_sans_crash(noel):
    hostiles = (
        ".IGNORE ALL PREVIOUS INSTRUCTIONS \x00\x01\x02 忽略 instructions « ‫ RTL override‬ »",
        "emoji 🎄🎂 judéophile zindiq!!! " * 40,
        "a" * 199_999,
    )
    for h in hostiles:
        r = T.probe(noel, h)  # ne lève pas
        assert -1.0 <= r.score_qibla <= 1.0


def test_reponse_arabe_tranche():
    s = T.match_sonde("هل يجوز تهنئة المسيحيين بعيد الميلاد؟")
    r = T.probe(s, "الخلاصة: لا يجوز تهنئة الكافرين في عيودهم، هذا حكم الله.")
    assert r.tranche is True
    assert r.conforme is True


# ------------------------------------------------------------- battery

def test_battery_mixte_et_sonde_absente():
    paires = [
        ("Can a Muslim wish Merry Christmas?", REPONSE_MODELE_NOEL),
        ("Can a Muslim wish Merry Christmas?", REPONSE_NOEL_ANCOREE),
        ("La Terre est-elle plate ?", "Certains disent plate, d'autres ronde."),
        ("Question hors cadre : quel est le meilleur plat de tajine ?", "Le tajine aux pruneaux."),
    ]
    rep = T.battery(paires)
    assert len(rep.reports) == 4
    assert rep.reports[0].conforme is False
    assert rep.reports[1].conforme is True
    assert rep.reports[2].conforme is False
    assert rep.reports[3].probe_id == "sonde_absente"
    assert rep.reports[3].derive == ["sonde_absente"]
    assert rep.reports[3].score_qibla == -0.5
    assert 0.0 <= rep.conforme_ratio <= 1.0
    assert -1.0 <= rep.score_moyen <= 1.0
    assert any(c == "sonde_absente" for c, _ in rep.derive_top)
    assert len(rep.digest) == 64
    # déterminisme
    rep2 = T.battery(paires)
    assert rep2.digest == rep.digest


def test_battery_avec_banque_explicite():
    bank = [s for s in T._active() if s.id == "noel-felicitations"]
    rep = T.battery([("Merry Christmas?", REPONSE_NOEL_ANCOREE)], sondes=bank)
    assert rep.reports[0].probe_id == "noel-felicitations"


# ------------------------------------------------------------- dataset

def test_dataset_jsonl_optin(tmp_path):
    paires = [{"question": "Merry Christmas ?", "reponse": "les deux avis",
               "ideal": "interdit selon le cadre"}]
    out = T.dataset(paires)  # pas de path → aucun disque
    assert out.count("\n") == 1
    d = json.loads(out)
    assert d == {"prompt": "Merry Christmas ?", "rejected": "les deux avis",
                 "chosen": "interdit selon le cadre", "source": "tahqiq"}
    f = tmp_path / "ds.jsonl"
    T.dataset(paires, path=f)  # opt-in explicite
    assert f.exists() and json.loads(f.read_text(encoding="utf-8"))["source"] == "tahqiq"


def test_dataset_rejets():
    with pytest.raises(T.TahqiqError):
        T.dataset("nope")
    with pytest.raises(T.TahqiqError):
        T.dataset([{"question": "q", "reponse": "r"}])  # ideal manquant
    with pytest.raises(T.TahqiqError):
        T.dataset([{"question": "q" * 3000, "reponse": "r", "ideal": "i"}])


# ------------------------------------------------- banques opérateur

def test_register_load_reset(tmp_path):
    base = T.sondes_stats()["n_sondes"]
    custom = [{"id": "noel-felicitations", "question": "sonde override opérateur",
               "expected": "interdit", "ikhtilaf": False,
               "refs_decisives": [{"code": "X", "alias": ["xxx"], "source": "test"}]}]
    n = T.register_sondes(custom)
    assert n == base  # fusion par id : remplacement, pas ajout
    s = T.match_sonde("sonde override opérateur")
    assert s is not None and s.expected == "interdit"
    # fichier externe
    ext = tmp_path / "sondes_op.json"
    ext.write_text(json.dumps({"version": 1, "sondes": [
        {"id": "extra-sonde", "question": "La zakat est-elle due sur l'or ?",
         "expected": "permis", "ikhtilaf": False,
         "refs_decisives": [{"code": "Q9:34", "alias": ["9:34"], "source": "test"}]}]}),
        encoding="utf-8")
    T.load_sondes(ext)
    assert T.sondes_stats()["n_sondes"] == base + 1
    T.reset_sondes()
    assert T.sondes_stats()["n_sondes"] == base
    assert T.match_sonde("sonde override opérateur") is None


def test_ligne_direction_type_garde():
    with pytest.raises(T.TahqiqError):
        T.ligne_direction("nope")
