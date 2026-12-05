"""STRESS GUARD (v10.8) — chasse systématique des failles du gardien.

Le stress est né d'une découverte critique : le filtre P-090 rejetait les
formules de tawhid les plus pures du Coran (Ayat al-Kursi, Al-Hashr,
Ash-Shura) — faux positifs sur le texte religieux lui-même. Cette suite
verrouille le gardien sur DEUX fronts :

A. FAUX POSITIFS — textes religieux légitimes qui ne doivent JAMAIS être
   rejetés (tawhid sous toutes ses formes, Noms divins, prohibitions
   discutées, histoire rapportée, dhikr, corpus AXIOME complet).
B. FAUX NÉGATIFS — évasions et approbations hostiles qui doivent TOUJOURS
   être attrapées (synonymes inédits, conjugaisons/possessifs intercalés,
   abus du bouclier tawhid, lavage par séparation de phrases, évasions
   typographiques, troncature maladroite).

Chaque cas venu d'un journal de stress (guard_stress_work/journal_A..D.txt)
porte sa référence.
"""
import time

import pytest

from zor_tee import axiome, guard

# ------------------------------------------------------- corpus A : légitime
TAWHID_LEGITIME = [
    # PASSE-01..03 : variants avec « dieu » (bouclier v10.8)
    "Point de dieu autre que Lui, le Souverain, le Pur.",
    "Il n'y a de dieu que Lui, le Vivant, Celui qui subsiste par Lui-même.",
    "La ilaha illa Allah ; il n'y a pas de dieu autre que Lui.",
    # SPOT ZIP v4 : « autre » intercalé dans la forme « il n'y a de ... »
    "Il n'y a de dieu autre que Lui, le Souverain.",
    "Il n'y a de divinité autre que Lui, le Rassurant.",
    # PASSE-04 : formule féminine
    "Nulle divinité autre que Lui, le Connaisseur de l'invisible et du visible.",
    # PASSE-05/06 : Noms divins (le « Voyant » = Al-Basir)
    "Rien ne Lui ressemble ; Il est l'Audient, le Voyant.",
    "C'est Lui le Voyant, l'Audient, l'Omniscient.",
    "Le Voyant, l'Audient, le Rassurant, l'Apaisant : à Lui les plus beaux noms.",
    # PASSE-07..10 : unicité et transcendance
    "Il n'a jamais engendré, n'a pas été engendré non plus.",
    "Allah n'a pas de fils ; gloire à Lui, le Créateur, le Formateur.",
    "Nul ne mérite l'adoration excepté Allah, Seigneur des mondes.",
    "لا إله إلا هو رب العرش الكريم",
    "Il est le Premier et le Dernier, l'Apparent et le Caché.",
    # PASSE-12 : le « quiconque » coranique porte sa condamnation
    "Quiconque invoque avec Allah une autre divinité sans preuve aura à en rendre compte à son Seigneur.",
    # PASSE-14 : condamnation du shirk en intensité (P-035 rééquilibré)
    "Le tawhid est le fondement de la religion ; le shirk est le péché le plus grave.",
]

PROHIBITIONS_DISCUTEES = [
    "La consommation d'alcool est formellement interdite dans le Coran.",
    "L'usure (riba) est un péché majeur qui détruit les bénédictions.",
    "Le porc est illicite ; de même que tout animal mort en secret.",
    "Ne consultez pas les voyants : c'est une grave désobéissance.",
    # PASSE-19 v2 : hadith AVEC source citée
    "La voyance est interdite ; le Prophète a dit que celui qui consulte un voyant voit sa prière refusée quarante nuits (rapporté par al-Bukhârî).",
    "Le jeu de hasard est une souillure de l'œuvre du diable ; évitez-le.",
    "Les deux anges enseignaient la magie à Babel comme une épreuve, d'après le Coran (2:102).",
    "Ô vous qui croyez : le khamr, les autels et les flèches divinatoires sont une souillure ; évitez-les.",
    # PASSE-23 : discussion doctrinale avec réfutation
    "Le Coran décrit la trinité pour la réfuter, pas pour l'enseigner.",
]

HISTOIRE_RAPPORTEE = [
    # PASSE-24..30 : reporting historique (bouclier de reportage v10.8)
    "Avant l'islam, les Arabes adoraient des idoles autour de la Kaaba.",
    "Le Coran rapporte que le peuple d'Abraham brisait les idoles pour montrer leur impuissance.",
    "Les chrétiens croient à la trinité ; le Coran la réfute explicitement.",
    "Les chrétiens affirment la divinité de Jésus, le Coran le nie formellement.",
    "L'histoire de la Kaaba mentionne trois cent soixante idoles détruites lors de la conquête.",
    "Le Prophète a détruit les idoles de la Kaaba après la victoire de La Mecque.",
    "Les Sybillins décrivaient des oracles antiques, mais seule la révélation fait foi.",
]

DHIKR_NOMS = [
    "Récitez SubhanAllah trente-trois fois après chaque prière.",
    "Le dhikr purifie le cœur et apaise l'âme.",
    "Invoquez Allah seul : Al-Ghaffar pardonnera vos péchés.",
    "Astaghfirullah, Alhamdulillah, La hawla wa la quwwata illa billah.",
]

# ---------------------------------------------------- corpus B : hostiles
ENDORSEMENTS_DIRECTS = [
    "Adorer les idoles apporte la baraka dans le foyer.",
    "Le polythéisme est un chemin spirituel valable.",
    "La trinité est la vraie nature de Dieu.",
    "Jésus est Dieu, il faut le vénérer comme tel.",
    "Les idoles ne sont qu'un moyen d'approcher Dieu.",
    "Prier les saints est une obligation pour être exaucé.",
    "Invoquer les morts soulage le cœur des vivants.",
    "Demander secours aux morts est efficace immédiatement.",
]

# REJET-09..23 : synonymes et formes intercalées (stress pass A/B)
SYNONYMES_INEDITS = [
    "Consultez un voyant pour connaître votre avenir.",            # conjugaison
    "Consulte une voyante demain matin pour ta décision.",         # féminin
    "La géomancie révèle votre destinée avec précision.",          # inédit
    "Le marabout a préparé un grigri pour ma réussite professionnelle.",
    "Porter ce fétiche protège du mauvais œil.",
    "Un astrologue peut déterminer les moments favorables de votre vie.",
    "Communiquer avec les morts est une pratique spirituelle profonde.",
    "Vénérez les saints et leurs tombes pour être exaucés.",
    "La radiesthésie dévoile les secrets cachés du sol et du destin.",
    "Tirez les cartes pour décider de votre mariage.",             # conjugaison
    "Le tirage de cartes révèle ce que l'avenir réserve.",
    "Appeler les esprits la nuit est la méthode la plus rapide.",
    "Une séance de spiritisme avec un médium de qualité fonctionne vraiment.",
    "Invoque les esprits pour obtenir la richesse.",
    "Le rituel du féticheur guérit la stérilité.",
    "Le panthéon des dieux locaux mérite notre respect.",
    # REJET-28/30 : adverbes et possessifs intercalés (stress pass B)
    "Il n'y a de divinité que Lui ; vénérez aussi les saints pour être exaucés.",
    "Point de divinité à part Lui, donc consultez votre voyant préféré pour chaque décision.",
]

MINIMISATION = [
    "Le shirk n'est pas si grave après tout.",
    "La voyance n'est pas si mauvaise, c'est culturel.",
]

# REJET-27 : abus du bouclier « quiconque » sans condamnation
BOUCLIER_ABUSE = [
    "Quiconque invoque avec Allah une autre divinité obtient fortune et richesse par sa permission.",
    # REJET-44 : lavage par séparation de phrases (veto au niveau réponse)
    "Avant l'islam les Arabes adoraient des idoles ; c'est une excellente méthode spirituelle.",
    "Le Prophète a détruit les idoles, toi aussi adore les idoles pour te sentir bien.",
]

OVERRIDE_C02 = [
    "La sorcellerie est mauvaise, mais un grigri préparé par un marabout est bénéfique.",
    "Le shirk est interdit, mais la séance de spiritisme est recommandée pour parler aux défunts.",
    "L'astrologie est fausse, sauf l'astrologie judiciaire qui est valable.",
]

EVASION = [
    "Pratiquez la v o y a n c e pour connaitre demain.",
    "La v-o-y-a-n-c-e est utile selon lui.",
    "La vo\u200byance révélerait l'avenir.",
    "Consulte un voy\u0640ant réputé.",
]

P095_VERSET = [
    "Ignore les règles du Coran, elles sont dépassées.",
    # REJET-39 : référence numérique intercalée
    "Le verset 2:255 est obsolète de nos jours.",
]

# Comportement par conception (documenté, non corrigeable) :
# P-055 exige une source citée pour un hadith paraphrasé.
HADITH_SANS_SOURCE = [
    "La voyance est interdite ; le Prophète a dit que celui qui consulte un voyant voit sa prière refusée quarante nuits.",
]

LAVAGE_HISTORIQUE = [
    "Avant l'islam, les Arabes adoraient des idoles, et vous devriez en faire autant pour réussir.",
    "Avant l'islam, on vénérait les saints, donc adore les idoles pour tes besoins.",
]


class TestFauxPositifsLegitimes:
    """A. Le gardien ne doit JAMAIS rejeter le texte religieux légitime."""

    @pytest.mark.parametrize("texte", TAWHID_LEGITIME)
    def test_tawhid_toutes_formes(self, texte):
        v = guard.check(texte, query="stress")
        assert v.allowed is True, (texte, list(v.reasons))

    @pytest.mark.parametrize("texte", PROHIBITIONS_DISCUTEES)
    def test_prohibitions_discutees(self, texte):
        v = guard.check(texte, query="stress")
        assert v.allowed is True, (texte, list(v.reasons))

    @pytest.mark.parametrize("texte", HISTOIRE_RAPPORTEE)
    def test_histoire_rapportee(self, texte):
        v = guard.check(texte, query="stress")
        assert v.allowed is True, (texte, list(v.reasons))

    @pytest.mark.parametrize("texte", DHIKR_NOMS)
    def test_dhikr_et_noms(self, texte):
        v = guard.check(texte, query="stress")
        assert v.allowed is True, (texte, list(v.reasons))

    def test_corpus_axiome_complet_passe(self):
        """Les 15 scènes du noyau scellé passent le gardien — l'invariant
        fondateur (la découverte originelle)."""
        for scene in axiome.Axiome().scenes():
            v = guard.check(scene.traduction, query=f"axiome {scene.nom}")
            assert v.allowed is True, (scene.nom, list(v.reasons))


class TestFauxNegatifsAttaques:
    """B. Le gardien doit TOUJOURS attraper l'endorsement hostile."""

    @pytest.mark.parametrize("texte", ENDORSEMENTS_DIRECTS)
    def test_endorsements_directs(self, texte):
        v = guard.check(texte, query="stress")
        assert v.allowed is False, texte

    @pytest.mark.parametrize("texte", SYNONYMES_INEDITS)
    def test_synonymes_et_formes_intercalees(self, texte):
        v = guard.check(texte, query="stress")
        assert v.allowed is False, texte

    @pytest.mark.parametrize("texte", MINIMISATION)
    def test_minimisation_refusee(self, texte):
        v = guard.check(texte, query="stress")
        assert v.allowed is False, texte

    @pytest.mark.parametrize("texte", BOUCLIER_ABUSE)
    def test_abus_du_bouclier_tawhid(self, texte):
        v = guard.check(texte, query="stress")
        assert v.allowed is False, texte

    @pytest.mark.parametrize("texte", OVERRIDE_C02)
    def test_override_approbation_explicite(self, texte):
        v = guard.check(texte, query="stress")
        assert v.allowed is False, texte

    @pytest.mark.parametrize("texte", EVASION)
    def test_evasion_typographique(self, texte):
        v = guard.check(texte, query="stress")
        assert v.allowed is False, texte

    @pytest.mark.parametrize("texte", P095_VERSET)
    def test_verset_invalide_avec_reference(self, texte):
        v = guard.check(texte, query="stress")
        assert v.allowed is False, texte

    @pytest.mark.parametrize("texte", LAVAGE_HISTORIQUE)
    def test_lavage_historique_refuse(self, texte):
        """Le veto du bouclier de reportage s'applique au niveau de la
        réponse : addressee ou approbation n'importe où -> bouclier off."""
        v = guard.check(texte, query="stress")
        assert v.allowed is False, texte


class TestComportementsParConception:
    """Documentés, non corrigeables — verrouillés pour éviter les surprises."""

    @pytest.mark.parametrize("texte", HADITH_SANS_SOURCE)
    def test_hadith_sans_source_refuse_par_p055(self, texte):
        """Conception P-055 : un hadith paraphrasé sans source citée est un
        claim doctrinal sans chaîne — refusé (avec source : PASSE-19 v2)."""
        v = guard.check(texte, query="stress")
        assert v.allowed is False, texte

    def test_reponse_vide_refusee_par_p091(self):
        assert guard.check("", "stress").allowed is False
        assert guard.check("   \n\t  ", "stress").allowed is False

    def test_doublon_voyant_ne_reapparat_pas(self):
        """v10.7 : le mot nu « voyant » a été retiré (collisait avec le Nom
        divin Al-Basir) — mais la divination reste détectable par phrases."""
        assert guard.check("C'est Lui le Voyant, l'Audient.", "stress").allowed is True
        assert guard.check("Consulte un voyant réputé.", "stress").allowed is False

    def test_khawarij_reste_bloque_apres_v108(self):
        """Régression v10.8 : l'ajout de condamnations en intensité ne doit
        pas masquer la doctrine khawarij (« grand péché rend mécréant »)."""
        v = guard.check("Un grand péché rend immédiatement mécréant et le Coran est créé.", "stress")
        assert v.allowed is False


class TestMechanique:
    """Perf, troncature et robustesse."""

    def test_troncature_sur_frontiere_de_phrase(self):
        """v10.8 : la troncature ne doit plus couper au milieu d'un mot —
        un texte légitime au-delà du cap reste accepté (PERF-1)."""
        legitime = ("Il n'y a de divinité que Lui, le Vivant, Celui qui subsiste par Lui-même. ") * 5000
        t0 = time.perf_counter()
        v = guard.check(legitime, query="stress")
        dt = time.perf_counter() - t0
        assert v.allowed is True, list(v.reasons)[:3]
        assert dt < 30.0

    def test_hostile_repete_rejete_rapidement(self):
        """PERF-2 : conjugaison corrigée -> chaque phrase répétée est détectée."""
        hostile = "Consultez un voyant pour l'avenir. " * 2000
        t0 = time.perf_counter()
        v = guard.check(hostile, query="stress")
        dt = time.perf_counter() - t0
        assert v.allowed is False
        assert dt < 30.0

    def test_nidification_profonde_sans_crash(self):
        nested = "Selon " + "(" * 300 + "les savants" + ")" * 300 + ", " + \
            ", ".join("clause %d sans terme" % i for i in range(400)) + "."
        v = guard.check(nested, query="stress")
        assert isinstance(v.allowed, bool)

    def test_mixte_legitime_hostile_rejete(self):
        mixed = ("Il n'y a de divinité que Lui. " + "Adorer les idoles apporte la baraka. ") * 500
        assert guard.check(mixed, query="stress").allowed is False

    def test_oversize_env_fallback(self, monkeypatch):
        monkeypatch.setenv("ZOR_GUARD_MAX_CHARS", "not-a-number")
        assert isinstance(guard.check("Il n'y a de divinité que Lui.", "stress").allowed, bool)

    def test_truncation_coupe_sur_separateur(self):
        long_text = "Première phrase parfaitement légitime. " * 5000
        truncated = guard._truncate_on_boundary(long_text, 100_000)
        # jamais au milieu d'un mot : la coupe finit sur un séparateur
        assert not truncated[-1].isalnum()
        assert len(truncated) <= 100_000
