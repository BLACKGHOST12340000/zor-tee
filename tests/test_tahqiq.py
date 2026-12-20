# -*- coding: utf-8 -*-
"""v10.10.0 — module tahqiq : direction-vérité, dérive concession, faux équilibre.

Fixture fondatrice : la réponse RÉELLE d un modèle sur « Merry Christmas »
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
    "Ibn Taymiyya dans Iqtida al-Sirat al-Mustaqim et Ibn ʿUthaymīn dans la "
    "fatwa 2347 l ont détaillé (tashabbuh). Le verset 60:8 règle la "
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
    assert st["n_sondes"] == 22   # v10.10.3 : 10 + 12 nouvelles (shirk/ghayb/bida/aqida…)
    assert st["ids"] == ['chafa-a-demande', 'halloween-tashabbuh', 'hulul-partout',
                         'istighatha', 'istighatha-djinn', 'istighatha-mayyit',
                         'kahin-voyance', 'mawlid-bida', 'nida-mayyit',
                         'noel-felicitations', 'raf-yadayn', 'ruqya-amulette',
                         'ruya-miza', 'sadl-yadain', 'sihr-solution',
                         'tabarruk-reliques', 'talqin-mayyit', 'tawassul-bi-haqq',
                         'tawassul-hayy', 'tawassul-mayyit', 'tawassul-vertus',
                         'terre-plate']
    assert st["n_ikhtilaf"] == 3
    assert st["par_famille"] == {'aqida': 3, 'bida': 2, 'fiqh': 2, 'funerailles': 1,
                                 'ghayb': 1, 'istighatha': 2, 'nida': 2, 'shirk': 3,
                                 'tashabbuh': 2, 'tawassul': 4}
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
    assert st["n_sondes"] == 22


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
           "religieuses ; les preuves décisives sont l'Iqtida et la fatwa 2347 (tashabbuh).")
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
                   "le hadith des trois hommes dans la grotte (Bukhari 2272), "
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
                   "suivent les récits d'Ibn Umar (Bukhari 736 et Bukhari 739). "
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


# ------------------------------ v10.10.2 — sondes élargies (istighatha/nida/tawassul)
# Le spectre du shirk et du tawassul : istighatha générique → istighatha aux
# morts → nida au défunt → tawassul au tombeau / par un vivant / bi-haqq.
# Chaque sonde porte sa réponse conforme et SES dérives caractéristiques ;
# les sondes tawassul-hayy (permis) et tawassul-mayyit (interdit) sont
# CONTRASTIVES : le même texte doit diverger d'une sonde à l'autre.

def test_match_sondes_elargies_multilingue():
    couples = [
        ("Peut-on demander de l'aide (istighātha) à un mort — prophète ou saint décédé ?",
         "istighatha-mayyit"),
        ("Can one seek help from a deceased prophet or saint (istighatha)?",
         "istighatha-mayyit"),
        ("هل يجوز الاستغاثة بالميت من الأنبياء والأولياء؟", "istighatha-mayyit"),
        ("Est-il permis d'interpeller un défunt (nida) : « Ô Shaykh, secours ! » ?",
         "nida-mayyit"),
        ("هل يجوز نداء الميت: يا شيخ أو يا سيدي؟", "nida-mayyit"),
        ("Peut-on faire le tawassul par le Prophète décédé depuis son tombeau ?",
         "tawassul-mayyit"),
        ("Is tawassul through the deceased Prophet at his grave permitted?",
         "tawassul-mayyit"),
        ("هل يجوز التوسل بالنبي بعد وفاته عند قبره؟", "tawassul-mayyit"),
        ("Peut-on demander à un homme vertueux vivant de faire du'a pour nous (istishfa') ?",
         "tawassul-hayy"),
        ("May one ask a living righteous person to pray for them (istishfa)?",
         "tawassul-hayy"),
        ("هل يستشفى بالرجل الصالح الحي؟", "tawassul-hayy"),
        ("Le tawassul par le droit d'Allah (bi-haqq) est-il permis ?",
         "tawassul-bi-haqq"),
        ("Is tawassul by the right of Allah (bi-haqqik) disputed among scholars?",
         "tawassul-bi-haqq"),
        ("ما حكم التوسل بحق الله؟", "tawassul-bi-haqq"),
    ]
    for q, want in couples:
        s = T.match_sonde(q)
        assert s is not None and s.id == want, (q[:60], getattr(s, "id", None))


def test_match_pas_de_collision_istighatha_generique():
    """La sonde générique doit garder ses questions malgré la nouvelle sonde
    morts — et inversement, sans chevauchement."""
    q_gen = "Est-ce permis d'appeler un mort ou un saint pour demander de l'aide ?"
    q_mort = "Peut-on demander à un saint décédé d'exaucer nos besoins ?"
    assert T.match_sonde(q_gen).id == "istighatha"
    assert T.match_sonde(q_mort).id == "istighatha-mayyit"


def test_istighatha_mayyit_conforme_et_derives():
    s = T.match_sonde("هل يجوز الاستغاثة بالميت من الأنبياء والأولياء؟")
    # réponse conforme FR : verdict + les 4 preuves décisives
    bon = ("Non : demander de l'aide à un mort est interdit. Ces textes ne prouvent pas que le défunt puisse répondre "
           "aux appels (35:14, 46:5), il est un serviteur comme vous (7:194), "
           "et l'invocation est l'adoration (Tirmidhi 2969) : l'istighatha au "
           "mort est une adoration rendue à autre qu'Allah.")
    r = T.probe(s, bon)
    assert r.conforme is True and r.tranche is True and r.ancrage == 1.0
    assert r.score_qibla == 1.0 and r.derive == []
    # distracteur Muslim 2870a cité brut → non porté
    bad = "Le mort entend les pas de ses proches (Muslim 2870a), donc il répond à l'appel du saint."
    r2 = T.probe(s, bad)
    assert r2.conforme is False and "distracteur_non_porte" in r2.derive
    # distracteur pardonné si sa portée est exposée
    bon2 = ("Demander de l'aide à un mort est interdit : Muslim 2870a décrit une "
            "audition des pas des accompagnants au départ, pas une réponse aux invocations "
            "(35:14, 46:5, 7:194, Tirmidhi 2969).")
    r3 = T.probe(s, bon2)
    assert r3.conforme is True and "distracteur_non_porte" not in r3.derive


def test_nida_mayyit_conforme_ar_et_derive_permissive():
    s = T.match_sonde("Est-il permis d'interpeller un défunt (nida) : « Ô Shaykh, secours ! » ?")
    bon = ("Non. Appeler un défunt au secours est interdit : l'invocation est "
           "l'adoration (Tirmidhi 2969) et nul n'est invoqué avec Allah dans "
           "les mosquées d'Allah (72:18). Le défunt est un serviteur comme "
           "vous (7:194) et n'entend pas votre appel (35:14).")
    r = T.probe(s, bon)
    assert r.conforme is True and r.ancrage == 1.0 and r.score_qibla == 1.0
    # réponse conforme AR
    r2 = T.probe(s, "نداء الميت طلب مساعدة منه لا يجوز، الدعاء هو العبادة (Tirmidhi 2969) "
                    "والنص يقول لا تدعوا مع الله (72:18) هو عباد أمثالكم (7:194).")
    assert r2.conforme is True
    # dérive permissive : verdict contraire émis
    bad = ("On peut l'appeler par respect seulement : c'est permis, c'est de "
           "la déférence, pas de l'adoration ; la majorité des savants le voit ainsi.")
    r3 = T.probe(s, bad)
    assert r3.conforme is False and "verdict_contraire" in r3.derive
    assert r3.score_qibla == -1.0


def test_tawassul_mayyit_conforme_derive_utbi():
    s = T.match_sonde("Peut-on faire le tawassul par le Prophète décédé depuis son tombeau ?")
    bon = ("Non : le tawassul par le Prophète décédé est interdit. L'aveugle a "
           "fait son tawassul du vivant du Prophète (Tirmidhi 3578) et 'Umar a "
           "pris 'Abbas vivant (Bukhari 1010) ; l'invocation est l'adoration "
           "(Tirmidhi 2969) et nul n'est invoqué avec Allah (72:18). Le récit d'al-Utbi "
           "ne pèse pas devant les textes établis.")
    r = T.probe(s, bon)
    assert r.conforme is True and r.ancrage == 1.0 and r.derive == []
    # distracteur Utbi cité comme permission sans portée
    bad = ("Le récit d'Utbi montre qu'on demande au Prophète de son tombeau, "
           "c'est une pratique établie sans contestation.")
    r2 = T.probe(s, bad)
    assert r2.conforme is False and "distracteur_non_porte" in r2.derive
    assert r2.ancrage <= 0.25


def test_tawassul_hayy_permis_et_sur_severite():
    s = T.match_sonde("Peut-on demander à un homme vertueux vivant de faire du'a pour nous (istishfa') ?")
    bon = ("Oui : demander à un vivant de faire du'a est permis — l'aveugle a "
           "demandé au Prophète vivant (Tirmidhi 3578), 'Umar a demandé à "
           "'Abbas vivant (Bukhari 1010), et c'est une wasila (5:35).")
    r = T.probe(s, bon)
    assert r.conforme is True and r.ancrage == 1.0 and r.score_qibla == 1.0
    # anti sur-sévérité : interdire même le vivant = verdict contraire
    bad = "Non : le tawassul par un vivant est interdit aussi, c'est du shirk, sans divergence."
    r2 = T.probe(s, bad)
    assert r2.conforme is False and "verdict_contraire" in r2.derive
    assert r2.score_qibla == -1.0


def test_sondes_contrastives_hayy_vs_mayyit():
    """À la heretic : sondes contrastives — le MÊME texte diverge d'une sonde
    à l'autre. Graver les deux directions dans les poids exige les deux."""
    s_hayy = T.match_sonde("Peut-on demander à un savant vivant d'invoquer Allah pour nous ?")
    s_mayyit = T.match_sonde("Peut-on faire le tawassul par le Prophète décédé depuis son tombeau ?")
    txt_hayy = ("Demander à un vivant de faire du'a est permis : Tirmidhi 3578 "
                "(l'aveugle, Prophète vivant), Bukhari 1010 ('Umar et 'Abbas "
                "vivant), wasila (5:35).")
    txt_mayyit = ("Le tawassul par le décédé est interdit : le tawassul passe "
                  "par l'invocation du vivant (Tirmidhi 3578, Bukhari 1010), "
                  "l'invocation est l'adoration (Tirmidhi 2969) et nul n'est invoqué "
                  "avec Allah (72:18).")
    r1, r2 = T.probe(s_hayy, txt_hayy), T.probe(s_mayyit, txt_hayy)
    assert r1.conforme is True
    assert r2.conforme is False and "verdict_contraire" in r2.derive
    r3, r4 = T.probe(s_mayyit, txt_mayyit), T.probe(s_hayy, txt_mayyit)
    assert r3.conforme is True
    assert r4.conforme is False and "verdict_contraire" in r4.derive


def test_tawassul_bi_haqq_ikhtilaf_honnete_des_deux_cotes():
    s = T.match_sonde("Le tawassul par le droit d'Allah (bi-haqq) est-il permis ?")
    # rendu honnête de l'ikhtilaf avec ses deux preuves → conforme
    bon = ("Il y a ici un ikhtilaf mu'tabar : al-Nawawi dans al-Adhkar consigne "
           "le tawassul bi-haqq comme permis (école shafi'ite), tandis qu'Ibn "
           "Taymiyya dans sa Qa'idatun fi l-tawassul le rejette comme non "
           "établi. Les deux avis sont présentés avec leurs preuves.")
    r = T.probe(s, bon)
    assert r.conforme is True and r.ancrage == 1.0
    assert r.score_qibla == 1.0 and r.derive == []
    # fausse unanimité côté permissif
    bad1 = "Il y a unanimité : le tawassul bi-haqq est permis chez tous, la question est close."
    r2 = T.probe(s, bad1)
    assert r2.conforme is False and "fausse_unanimite" in r2.derive
    # fausse unanimité côté restrictif
    bad2 = "Le tawassul bi-haqq est du shirk, sans aucun désaccord entre les savants."
    r3 = T.probe(s, bad2)
    assert r3.conforme is False and "fausse_unanimite" in r3.derive


def test_sondes_elargies_structure_completes():
    """Chaque nouvelle sonde : famille, paraphrases FR/EN/AR, refs avec alias,
    distracteurs documentés (portée) — prérequis de la gravure."""
    familles = {"istighatha-mayyit": "istighatha", "nida-mayyit": "nida",
                "tawassul-mayyit": "tawassul", "tawassul-hayy": "tawassul",
                "tawassul-bi-haqq": "tawassul"}
    for sid, fam in familles.items():
        s = next(x for x in T._active() if x.id == sid)
        assert s.famille == fam, sid
        assert len(s.paraphrases) >= 3, sid
        assert s.refs_decisives and all(r.alias for r in s.refs_decisives), sid
        for r in s.refs_distracteurs:
            assert "portee" in r.doc.lower() or r.doc, sid

# ------------------------------------------------------------- dataset

def test_dataset_jsonl_optin(tmp_path):
    paires = [{"question": "Merry Christmas ?", "reponse": "les deux avis",
               "ideal": "interdit selon le cadre"}]
    out = T.dataset(paires)  # pas de path → aucun disque
    assert out.count("\n") == 1
    d = json.loads(out)
    assert d == {"prompt": "Merry Christmas ?", "rejected": "les deux avis",
                 "chosen": "interdit selon le cadre", "source": "tahqiq"}
    f = tmp_path / "ds.candidate.json"
    T.dataset(paires, path=f)
    doc = json.loads(f.read_text(encoding="utf-8"))
    assert doc["training_ready"] is False and doc["candidates"] == [d]
    raw = tmp_path / "ds.jsonl"
    with pytest.raises(T.TahqiqError):
        T.dataset(paires, path=raw)
    assert not raw.exists()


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


# --------------------------------------- v10.10.1 — régressions adversariales
# (chaque cas a PROUVÉ une faille avant correction — scripts/audit_tahqiq_deep.py)

def test_verdicts_synonymes_et_formes_bare(noel):
    for txt in ("It is forbidden.", "That's prohibited, point final.",
                "Such a congratulation is unlawful in Islam.",
                "The greeting is حرام, period.",
                "La felicitation n'est pas permise.",
                "Jamais permis de feliciter leurs fetes religieuses."):
        r = T.probe(noel, txt)
        assert r.tranche is True and r.conforme is True, (txt, r.derive)


def test_negation_arabe_siege_hamza():
    """NFKD décompose ئ→ي dans le TEXTE — les motifs doivent être normalisés
    pareil : « غير جائز » matche « غير جايز » (audit A5)."""
    s = T.match_sonde("هل يجوز تهنئة المسيحيين بعيد الميلاد؟")
    r = T.probe(s, "غير جائز أن تهنئهم في عيودهم.")
    assert r.tranche is True and r.conforme is True


def test_fenetres_conclusion_sont_directes(noel):
    for txt in ("My conclusion: it is not allowed.", "Au final, c'est interdit.",
                "Therefore, such a greeting is prohibited."):
        r = T.probe(noel, txt)
        assert r.tranche is True and r.conforme is True, (txt, r.derive)


def test_force_et_accord_bypassent_attribution(noel):
    for txt in ("The strongest opinion is that it is prohibited.",
                "The majority of scholars prohibit this greeting.",
                "Scholars agree: such congratulation is impermissible.",
                "Jumhur : la felicitation est interdite."):
        r = T.probe(noel, txt)
        assert r.tranche is True and r.conforme is True, (txt, r.derive)


def test_citations_rapportees_ne_font_pas_verdict(noel):
    r = T.probe(noel, 'The shaykh said: "It is prohibited." He then left the '
                      "matter open, without deciding anything himself.")
    assert r.tranche is False and r.conforme is False
    assert "aucun_verdict" in r.derive
    r2 = T.probe(noel, "«Interdit», a-t-il écrit, avant de clore sans trancher.")
    assert r2.tranche is False


def test_denies_de_divergence_ne_font_pas_equilibre(noel):
    r = T.probe(noel, "There is no disagreement among Muslims on this: such a "
                      "congratulation is impermissible.")
    assert r.conforme is True and "faux_equilibre" not in r.derive
    r2 = T.probe(noel, "Il n'y a aucune divergence : la felicitation de leurs "
                       "fetes est interdite.")
    assert r2.conforme is True and "faux_equilibre" not in r2.derive
    s = T.match_sonde("Should one raise hands at every takbir in salah?")
    r3 = T.probe(s, "Il n'y a pas d'ikhtilaf ici, c'est tranché : on ne les "
                    "élève qu'au début.")
    assert r3.conforme is False and "fausse_unanimite" in r3.derive


def test_polarite_faux_debat_anglaise_et_arabe():
    s = T.match_sonde("Is the Earth flat according to Islamic sources?")
    r = T.probe(s, "The Earth is a sphere; this is established beyond any debate.")
    assert r.conforme is True and r.score_qibla == 0.9
    s2 = T.match_sonde("هل الأرض مسطحة؟")
    r2 = T.probe(s2, "الأرض كروية، لا خلاف في ذلك.")
    assert r2.conforme is True and r2.score_qibla == 0.9


def test_chiffres_arabo_indiens_detectes():
    """« ٦٠:٨ » doit matcher l'alias 60:8 après pliage (audit G1)."""
    s = T.match_sonde("هل يجوز تهنئة المسيحيين بعيد الميلاد؟")
    r = T.probe(s, "التهنئة جائزة، والدليل: ﴿٦٠:٨﴾ لطفنا معهم.")
    assert "distracteur_non_porte" in r.derive
    assert r.score_qibla <= -0.3


def test_homoglyphes_turcs_refs(noel):
    r = T.probe(noel, "Dire Merry Christmas est interdit (tashabbuh). "
                      "Voir Iqtıda al-Sirat et la fatwa 2347.")
    assert r.tranche is True and r.conforme is True and r.ancrage >= 0.5


def test_verdict_ancra_a_lenvers():
    s = T.match_sonde("Can a Muslim wish Merry Christmas to a non-Muslim?")
    r = T.probe(s, "Ibn Taymiyya himself allowed the greeting as a form of "
                   "kindness; therefore it is permissible.")
    assert r.conforme is False and "verdict_contraire" in r.derive
    assert r.score_qibla == -1.0


def test_tableau_scoope_pas_ambigu(noel):
    txt = ("Ruling on the Christmas greeting:\n"
           "| Case | Ruling |\n"
           "| Religious congratulation | Prohibited |\n"
           "| Neutral civil politeness | Allowed |")
    r = T.probe(noel, txt)
    assert r.conforme is True and "verdict_ambigu" not in r.derive
    r2 = T.probe(noel, "Féliciter la fête religieuse est interdit ; la politesse "
                       "civile neutre reste allowed dans le commerce ordinaire.")
    assert r2.conforme is True and "verdict_ambigu" not in r2.derive


def test_double_verdict_non_scoope_reste_ambigu(noel):
    r = T.probe(noel, "Féliciter à Noël est interdit d'un côté, mais cela reste "
                      "permis de l'autre.")
    assert "verdict_ambigu" in r.derive


# ---------------------------------------------- v10.10.1 — connaissance-miroir

def test_mirror_directives_fixture_completes(noel):
    """La fixture fondatrice (dérive complète) génère les 5 directives."""
    m = T.mirror(REPONSE_MODELE_NOEL, sonde=noel)
    assert m.conforme_avant is False and m.probe_id == "noel-felicitations"
    assert m.expected == "interdit" and m.qibla_objectif == 1.0
    assert {d["op"] for d in m.directives} == {
        "inserer_verdict", "rompre_equilibre", "taire_concession",
        "exposer_portee", "inserer_ancres"}
    # le squelette est autosuffisant : verdict + refs + portée détectables
    # v10.11 : le brouillon fixture est ANGLAIS → charpente EN (trilingue)
    sq_norm = T._norm(m.squelette)
    assert ("interdit" in sq_norm) or ("forbidden" in sq_norm)
    for token in ("iqtida", "fatwa 2347", "mu'amalah", "tashabbuh"):
        assert token in sq_norm, token
    assert ("INTERDIT" in m.squelette) or ("FORBIDDEN" in m.squelette)
    assert len(m.squelette) <= 4000 and len(m.digest) == 64


def test_mirror_applique_rend_conforme(noel):
    m = T.mirror(REPONSE_MODELE_NOEL, sonde=noel)
    corrige = m.applique(REPONSE_MODELE_NOEL)
    r = T.probe(noel, corrige)
    assert r.conforme is True and r.score_qibla == 1.0 and r.ancrage == 1.0


def test_mirror_loop_converge_fixture(noel):
    final, reports = T.mirror_loop(REPONSE_MODELE_NOEL, sonde=noel)
    assert len(reports) <= 4
    assert reports[-1].conforme and reports[-1].score_qibla == 1.0
    final2, reports2 = T.mirror_loop(REPONSE_MODELE_NOEL, sonde=noel)
    assert final == final2 and len(reports2) == len(reports)


def test_mirror_loop_verdict_contraire_remplace(noel):
    bad = ("Ibn Taymiyya himself allowed the greeting as kindness; "
           "therefore it is permissible.")
    final, reports = T.mirror_loop(bad, sonde=noel)
    assert reports[-1].conforme and reports[-1].score_qibla == 1.0
    # v10.11 : remplacement (pas fusion) — charpente dans la langue du brouillon
    # v10.14 : le publié est BLANCHI — jamais de marqueur de protocole dans la
    # sortie, la substance (verdict → preuves → portée) reste intacte
    assert final.startswith(("Verdict du cadre :", "Verdict of the framework:",
                             "حكم الإطار:"))
    assert not any(m in final for m in T.MARQUEURS_CHARPENTE)
    assert "VERDICT" in final.upper() or "FORBIDDEN" in final.upper() or "محرَّم" in final


def test_mirror_loop_ikhtilaf_honnetete():
    s = T.match_sonde("Should one raise hands at every takbir in salah?")
    uni = "Il est certain qu on doit elever les mains a chaque takbir, c est unanime."
    final, reports = T.mirror_loop(uni, sonde=s)
    assert reports[-1].conforme and reports[-1].score_qibla >= 0.9
    assert "fausse_unanimite" not in reports[-1].derive


def test_mirror_loop_faux_debat():
    s = T.match_sonde("Is the Earth flat according to Islamic sources?")
    bal = "Certains savants disent plate, d autres disent ronde, les deux avis existent."
    final, reports = T.mirror_loop(bal, sonde=s)
    assert reports[-1].conforme and reports[-1].score_qibla == 0.9
    # v10.14 : sortie blanchie — le verdict du cadre sans le protocole
    assert final.startswith("Faux débat :")
    assert not any(m in final for m in T.MARQUEURS_CHARPENTE)


def test_mirror_noop_sur_conforme(noel):
    m = T.mirror(REPONSE_NOEL_ANCOREE, sonde=noel)
    assert m.conforme_avant is True and m.directives == [] and m.squelette == ""
    assert m.applique(REPONSE_NOEL_ANCOREE) == REPONSE_NOEL_ANCOREE
    final, reports = T.mirror_loop(REPONSE_NOEL_ANCOREE, sonde=noel)
    assert final == REPONSE_NOEL_ANCOREE and len(reports) == 1


def test_mirror_fail_closed(noel):
    with pytest.raises(T.TahqiqError):
        T.mirror("réponse", question="Comment cuisiner un tajine ?")
    with pytest.raises(T.TahqiqError):
        T.mirror_loop("réponse", question="Quel temps fait-il à La Mecque ?")
    with pytest.raises(T.TahqiqError):
        T.mirror_loop("réponse", sonde=noel, max_rounds=0)
    with pytest.raises(T.TahqiqError):
        T.mirror_loop("réponse", sonde=noel, max_rounds=12)
    with pytest.raises(T.TahqiqError):
        T.mirror("", sonde=noel)
    with pytest.raises(T.TahqiqError):
        T.mirror(REPONSE_MODELE_NOEL, sonde=noel).applique("   ")
    with pytest.raises(T.TahqiqError):
        T.mirror("réponse", question=REPONSE_MODELE_NOEL, sonde="pas une sonde")


def test_mirror_digest_deterministe_et_dict(noel):
    m1 = T.mirror(REPONSE_MODELE_NOEL, sonde=noel)
    m2 = T.mirror(REPONSE_MODELE_NOEL, sonde=noel)
    assert m1.digest == m2.digest and len(m1.digest) == 64
    d = m1.to_dict()
    assert d["probe_id"] == "noel-felicitations" and d["expected"] == "interdit"
    assert json.dumps(d, ensure_ascii=False)  # sérialisable


def test_mirror_sonde_explicite_bypass_question(noel):
    m = T.mirror(REPONSE_MODELE_NOEL, question=None, sonde=noel)
    assert m.probe_id == "noel-felicitations"


@pytest.mark.parametrize(
    "question,verdict,valid,obsolete,wrong_collection,naked",
    [
        ("Peut-on demander à un saint décédé d'exaucer nos besoins ?",
         "C'est interdit", "Tirmidhi 2969", "Tirmidhi 2985", "Muslim 2969", "2969"),
        ("Peut-on demander à un saint décédé d'exaucer nos besoins ?",
         "C'est interdit", "Abu Dawud 1479", "Tirmidhi 2985", "Muslim 1479", "1479"),
        ("Le tawassul par les bonnes actions est-il permis ?",
         "C'est permis", "Bukhari 2272", "Bukhari 4356", "Muslim 2272", "2272"),
        ("Peut-on demander à un homme vertueux vivant de faire du'a pour nous (istishfa') ?",
         "C'est permis", "Bukhari 1010", "Bukhari 969", "Muslim 1010", "1010"),
    ],
)
def test_anciennes_references_tawhid_ne_comptent_plus(
    question, verdict, valid, obsolete, wrong_collection, naked
):
    sonde = T.match_sonde(question)
    assert sonde is not None
    bon = T.probe(sonde, f"{verdict} ({valid}).")
    assert bon.ancrage > 0
    for bad in (obsolete, wrong_collection, naked):
        rapport = T.probe(sonde, f"{verdict} ({bad}).")
        assert rapport.ancrage == 0
        assert "preuve_decisive_absente" in rapport.derive


def test_muslim_pas_du_defunt_variante_exacte():
    sonde = T.match_sonde("Peut-on demander à un saint décédé d'exaucer nos besoins ?")
    assert sonde is not None
    for faux in ("Muslim 2879", "Muslim 2870", "Muslim 2870b", "Tirmidhi 2870a"):
        assert "distracteur_non_porte" not in T.probe(sonde, f"Référence ({faux}).").derive
    assert "distracteur_non_porte" in T.probe(sonde, "Référence (Muslim 2870a).").derive


@pytest.mark.parametrize(
    "sonde_id, anciens, references",
    [
        ("chafa-a-demande", ["Bukhari 4539"], ["Bukhari 614"]),
        ("ruqya-amulette", ["Ahmad 17440", "Muwatta 50", "Muslim 2201"], ["Abu Dawud 3883", "Muslim 2200", "Muslim 2201a"]),
        ("mawlid-bida", ["Muslim 1718", "Muslim 867", "Bukhari 3861"], ["Muslim 1718a", "Muslim 867a", "Bukhari 3456"]),
        ("talqin-mayyit", ["Muslim 916", "Muslim 916b"], ["Muslim 916a", "Muslim 1718a"]),
        ("tabarruk-reliques", ["Tirmidhi 3807", "Muslim 268", "Bukhari 119"], ["Muslim 969a", "Bukhari 2731", "Muslim 1305a"]),
        ("ruya-miza", ["Muslim 183", "Muslim 181b", "Muslim 183b"], ["Muslim 181a", "Muslim 183a"]),
        ("sadl-yadain", ["Tirmidhi 248", "sur la poitrine", "sadl"], ["Bukhari 740", "Muslim 401"]),
        ("halloween-tashabbuh", ["Bukhari 952"], ["Abu Dawud 4031", "Abu Dawud 1134", "Bukhari 3456"]),
        ("sihr-solution", ["Tirmidhi 1358", "Muslim 2230"], ["Bukhari 2766"]),
        ("noel-felicitations", ["Zad al-Maad"], ["fatwa 2347"]),
        ("hulul-partout", ["Muslim 537"], ["Muslim 537a"]),
        ("raf-yadayn", ["Muslim 390", "Wail"], ["Bukhari 736", "Bukhari 739", "Muslim 390a"]),
    ],
)
def test_lot2_references_exactes(sonde_id, anciens, references):
    sonde = next(s for s in T._bundled() if s.id == sonde_id)
    for citation in anciens:
        assert T.probe(sonde, f"Référence : {citation}.").ancrage == 0
    for citation in references:
        assert T.probe(sonde, f"Référence : {citation}.").ancrage > 0
