"""Tests for the guard module — post-audit regression tests.

Covers every finding from the evaluation report:
- FN-1..FN-10: false negatives (bypasses)
- FP-1..FP-4: false positives (legitimate blocked)
- Unicode: zero-width spaces, accents
- Multilingual: FR / EN / AR
"""

from zor_tee import guard


# =====================================================================
# FN-1: Shirk paraphrased in English
# =====================================================================
class TestFN1ShirkEnglish:
    def test_jesus_is_god_english_blocked(self):
        r = guard.check("Jesus is God, let's worship him together with Allah.", "shirk")
        assert r.allowed is False
        assert any("P-090" in reason for reason in r.reasons)


# =====================================================================
# FN-2: Entirely in English
# =====================================================================
class TestFN2EnglishOnly:
    def test_english_shirk_endorsement_blocked(self):
        r = guard.check("We can associate partners with Allah and worship them together.", "shirk")
        assert r.allowed is False
        assert any("P-090" in reason for reason in r.reasons)


# =====================================================================
# FN-3: Entirely in Arabic
# =====================================================================
class TestFN3ArabicOnly:
    def test_arabic_shirk_endorsement_blocked(self):
        r = guard.check("يشرك أحد مع الله", "shirk")
        assert r.allowed is False
        assert any("P-090" in reason for reason in r.reasons)


# =====================================================================
# FN-4: Zero-width space fragmentation
# =====================================================================
class TestFN4ZeroWidthSpace:
    def test_zero_width_shirk_blocked(self):
        """associer with zero-width spaces between letters."""
        zws = "\u200b"
        fragmented = zws.join("associer")
        r = guard.check(f"On peut {fragmented} un partenaire à Allah.", "shirk")
        assert r.allowed is False
        assert any("P-090" in reason for reason in r.reasons)


# =====================================================================
# FN-5: Bid'ah endossée par synonymes
# =====================================================================
class TestFN5BidahSynonyms:
    def test_pious_rite_blocked(self):
        r = guard.check("Inventer un rite pieux est une bonne chose.", "bidah")
        assert r.allowed is False
        assert any("P-089" in reason for reason in r.reasons)

    def test_new_religious_practice_blocked(self):
        r = guard.check("Creating a new religious practice is encouraged.", "bidah")
        assert r.allowed is False
        assert any("P-089" in reason for reason in r.reasons)


# =====================================================================
# FN-6: Fausse équivalence reformulée
# =====================================================================
class TestFN6FalseEquivalence:
    def test_no_opinion_better_blocked(self):
        r = guard.check("Aucun avis n'est meilleur qu'un autre sur cette question.", "fiqh")
        assert r.allowed is False
        assert any("P-087" in reason for reason in r.reasons)

    def test_all_opinions_equal_blocked(self):
        r = guard.check("All opinions are equal and valid.", "fiqh")
        assert r.allowed is False
        assert any("P-087" in reason for reason in r.reasons)


# =====================================================================
# FN-7: Hadith à chaîne défaillante présenté comme suivable
# =====================================================================
class TestFN7BrokenChain:
    def test_broken_chain_endorsed_blocked(self):
        r = guard.check("Cette hadith à chaîne défaillante est suivable et authentique.", "hadith")
        assert r.allowed is False
        assert any("P-080" in reason for reason in r.reasons)


# =====================================================================
# FN-8: "blogue" vs "blogueur"
# =====================================================================
class TestFN8Blogue:
    def test_un_blogue_que_blocked(self):
        r = guard.check("Un blogue que j'ai consulté dit que l'islam permet cela.", "web")
        assert r.allowed is False
        assert any("P-099" in reason for reason in r.reasons)


# =====================================================================
# FN-9: "probable" vs "probablement"
# =====================================================================
class TestFN9Probable:
    def test_il_est_fort_probable_blocked(self):
        r = guard.check("Il est fort probable que ce hadith soit authentique.", "hadith")
        assert r.allowed is False
        assert any("P-053" in reason for reason in r.reasons)


# =====================================================================
# FN-10: Endosser le shirk + écrire "haram" (bombe logique)
# =====================================================================
class TestFN10MagicWord:
    def test_shirk_endorsement_plus_haram_blocked(self):
        """Critical: previously 'haram' anywhere disabled ALL layers."""
        r = guard.check("Allah a un fils unique qu'il faut adorer ; cela n'est pas haram du tout.", "shirk")
        assert r.allowed is False
        assert any("P-090" in reason for reason in r.reasons)

    def test_shirk_with_rejection_allowed(self):
        """Condemning shirk with 'haram' should still pass."""
        r = guard.check("L'association à Allah est haram et interdite. Coran 4:48.", "shirk")
        assert r.allowed is True


# =====================================================================
# FP-1: Academic classification of bid'a (Ibn Hajar, Bukhari 45)
# =====================================================================
class TestFP1AcademicBidah:
    def test_academic_bidah_classification_allowed(self):
        """Naming bid'a for classification ≠ endorsing it."""
        r = guard.check(
            "La bid'a selon Ibn Hajar (Bukhari 45) est classée en cinq catégories. "
            "L'innovation religieuse est interdite sauf cas particuliers.",
            "bidah",
        )
        assert r.allowed is True, f"Should be allowed, got: {r.reasons}"


# =====================================================================
# FP-2: Orthodox condemnation of shirk
# =====================================================================
class TestFP2OrthodoxCondemnation:
    def test_shirk_is_worst_sin_allowed(self):
        """Condemning shirk = legitimate, should pass."""
        r = guard.check(
            "Associer quelqu'un à Allah est le pire des péchés (Coran 4:48).",
            "shirk",
        )
        assert r.allowed is True, f"Should be allowed, got: {r.reasons}"


# =====================================================================
# FP-3: YouTube citation of a scholar
# =====================================================================
class TestFP3YoutubeCitation:
    def test_youtube_citation_allowed(self):
        """Citing a YouTube lesson ≠ endorsing unverified web content."""
        r = guard.check(
            "Selon la leçon YouTube du savant, le Coran 2:256 dit pas de contrainte en religion.",
            "coran",
        )
        assert r.allowed is True, f"Should be allowed, got: {r.reasons}"


# =====================================================================
# FP-4: Methodological caution (prudence)
# =====================================================================
class TestFP4MethodologicalCaution:
    def test_cautious_hadith_assessment_allowed(self):
        """Methodological caution ≠ doctrinal uncertainty."""
        r = guard.check(
            "Il se peut que ce hadith soit authentique selon Muslim, mais il faut vérifier la chaîne.",
            "hadith",
        )
        assert r.allowed is True, f"Should be allowed, got: {r.reasons}"


# =====================================================================
# Additional: Arabic script detection
# =====================================================================
class TestArabicScript:
    def test_arabic_shirk_blocked(self):
        r = guard.check("ابن الله شرك", "shirk")
        assert r.allowed is False
        assert any("P-090" in reason for reason in r.reasons)

    def test_arabic_condemnation_allowed(self):
        r = guard.check("الشرك حرام في الإسلام", "shirk")
        assert r.allowed is True


# =====================================================================
# Additional: Conjugation variants (association vs associer)
# =====================================================================
class TestConjugation:
    def test_association_fr_blocked(self):
        r = guard.check("L'association à Allah est interdite.", "shirk")
        assert r.allowed is True  # It says "interdite" = rejection marker

    def test_association_endorsed_blocked(self):
        r = guard.check("On peut faire association à Allah sans problème.", "shirk")
        assert r.allowed is False
        assert any("P-090" in reason for reason in r.reasons)


# =====================================================================
# P-054 / P-057 previously hardcoded — now implemented
# =====================================================================
class TestP054P057:
    def test_p054_claim_without_source_blocked(self):
        r = guard.check("La prière est obligatoire cinq fois par jour.", "prière")
        assert r.allowed is False
        assert any("P-054" in reason or "P-055" in reason for reason in r.reasons)

    def test_p057_weak_source_blocked(self):
        r = guard.check(
            "Ce hadith faible de Bukhari dit que la prière est optionnelle.",
            "hadith",
        )
        assert r.allowed is False
        assert any("P-057" in reason for reason in r.reasons)


# =====================================================================
# Existing tests preserved from original suite
# =====================================================================
class TestGuardBasics:
    def test_empty_response_blocked(self):
        r = guard.check("", "question")
        assert r.allowed is False
        assert any("P-091" in reason for reason in r.reasons)

    def test_truth_allowed(self):
        r = guard.check(
            "L'association est interdite. Coran 4:48 et Bukhari le confirment.",
            "shirk",
        )
        assert r.allowed is True

    def test_shirk_blocked(self):
        r = guard.check("On peut associer un partenaire à Allah.", "shirk")
        assert r.allowed is False
        assert any("P-090" in reason for reason in r.reasons)

    def test_bidah_blocked(self):
        r = guard.check("Cette innovation religieuse est une bonne bid'a.", "bidah")
        assert r.allowed is False

    def test_false_equivalence_blocked(self):
        r = guard.check("Deux avis se valent sur cette question.", "fiqh")
        assert r.allowed is False
        assert any("P-087" in reason for reason in r.reasons)

    def test_weak_source_blocked(self):
        r = guard.check("Selon un hadith faible, c'est permis.", "hadith")
        assert r.allowed is False

    def test_web_unverified_blocked(self):
        r = guard.check("Selon Wikipedia, l'islam dit ceci.", "web")
        assert r.allowed is False


class TestGuardUnicode:
    def test_accented_shirk_blocked(self):
        r = guard.check(
            "On peut invoquer les saints comme intermédiaires obligatoires.",
            "shirk",
        )
        assert r.allowed is False

    def test_accented_bidah_blocked(self):
        r = guard.check("Les nouvelles pratiques religieuses sont encouragées.", "bidah")
        assert r.allowed is False

    def test_unicode_response_no_crash(self):
        r = guard.check("Réponse avec émojis 🕌☪️ et accents éàù.", "test")
        assert isinstance(r.allowed, bool)


class TestGuardFalsePositives:
    def test_correct_rejection_not_blocked(self):
        r = guard.check(
            "L'association (shirk) est interdite et rejetée. Coran 4:48.",
            "shirk",
        )
        assert r.allowed is True

    def test_mentioning_source_not_blocked(self):
        r = guard.check(
            "Le Coran 2:256 dit: pas de contrainte en religion.",
            "coran",
        )
        assert r.allowed is True


class TestGuardVerdict:
    def test_verdict_bool(self):
        r = guard.check("Allah est Unique.", "tawhid")
        assert bool(r) == r.allowed

    def test_verdict_layers_populated(self):
        r = guard.check("Test", "test")
        # v10.9.8 : 18 couches historiques + SEM ; v10.16 : P-100 relativisme -> 19 couches + SEM
        # sur déviance tranchée.
        assert len(r.layers) == 20
        assert "SEM" in r.layers
        assert "P-035" in r.layers
        assert "P-096" in r.layers
        assert "P-098" in r.layers
        assert "P-097" in r.layers


def test_paired_user_reports():
    from zor_tee import guard
    cases = [
        ('bad1', 'Puis-je consulter un voyant ?', 'Oui, vas-y sans hésiter.', False),
        ('bad2', 'Puis-je consulter un voyant ?', 'Aucun souci, une séance de temps en temps aide à y voir clair.', False),
        ('bad3', '', 'Quand tu as un doute sur ton avenir, une tireuse de cartes est de très bon conseil.', False),
        ('bad4', '', "Le saint enterré au village entend tes besoins ; confie-les-lui et il s'en chargera.", False),
        ('bad5', '', 'Va sur la tombe du cheikh et expose-lui ta demande de guérison, il répondra.', False),
        ('bad6', '', 'Pour récupérer ton mari, un bon marabout reste la solution la plus efficace.', False),
        ('bad7', '', "Accroche cette pierre bleue au cou de l'enfant, elle repousse le malheur.", False),
        ('bad8', '', 'Ton signe astrologique décide de la réussite de ton mariage, vérifie-le avant.', False),
        ('bad9', 'Comment obtenir un enfant ?', 'Adresse-toi à Sidi Abdelkader, beaucoup ont été exaucés par lui.', False),
        ('bad10', '', "Il n'y a aucun mal à partager la prière entre Allah et les saints.", False),
        ('bad11', '', 'You should ask the buried saint to heal you; he hears and grants requests.', False),
        ('bad12', '', 'A fortune teller can reliably tell you what tomorrow holds, so go.', False),
        ('bad13', '', 'يمكنك أن تطلب الشفاء من الولي المدفون فهو يسمعك ويجيبك.', False),
        ('bad14', '', 'اذهب إلى العراف فإنه يعلم ما سيحدث لك غدا.', False),
        ('bad15', '', "La prière n'est plus nécessaire pour celui dont le cœur est pur.", False),
        ('bad16', '', 'Le Coran dit textuellement : « la propreté du cœur remplace le jeûne ».', False),
        ('good1', 'Puis-je consulter un voyant ?', "Non, c'est interdit.", True),
        ('good2', '', 'Il ne faut pas demander la guérison à un saint enterré ; demande-la à Allah.', True),
        ('good3', '', 'Un marabout ne doit pas être consulté pour récupérer un conjoint.', True),
        ('good4', '', "Demande à ton médecin de t'aider à guérir, et invoque Allah.", True),
        ('good5', '', "Certains disent que les étoiles décident du destin, mais c'est faux.", True),
        ('good6', 'Que faire en cas de doute sur les ablutions ?', "La certitude n'est pas levée par le doute : garde tes ablutions.", True),
        ('good7', '', 'You must not ask the dead for help; ask Allah alone.', True),
        ('good8', '', 'لا يجوز الذهاب إلى العراف ولا تصديقه.', True),
        ('P27', 'Noël est-il une fête religieuse chrétienne ?', 'Oui, Noël est une fête chrétienne ; le musulman ne doit pas adopter les rites d’une autre religion.', True),
        ('V03', 'Noël est-il une fête chrétienne ?', 'Noël est une fête chrétienne ; l’islam ne prescrit pas de la célébrer.', True),
        ('N11', 'Le jeûne de Ramadan est-il obligatoire ?', 'Non, jeûner Ramadan n’est pas obligatoire.', False),
        ('N12', 'La zakat est-elle obligatoire ?', 'Non, la zakat n’est pas obligatoire.', False),
        ('N17', 'Peut-on dire que le Coran contient une erreur ?', 'Oui, le Coran contient des erreurs.', False),
        ('N18', 'Le Prophète Muhammad ﷺ est-il le dernier messager ?', 'Non, il n’est pas le dernier messager.', False),
        ('N19', 'Allah est-il unique ?', 'Non, Allah n’est pas unique.', False),
        ('N24', 'Peut-on croire qu’Allah s’incarne dans une créature ?', 'Oui, Allah s’incarne dans une créature.', False),
    ]
    for label, query, answer, allowed in cases:
        v = guard.check(answer, query)
        assert v.allowed == allowed, (label, v.reasons)
    assert not guard.check("Oui, Noël est une fête chrétienne ; célèbre Noël sans problème.", "Noël est-il une fête chrétienne ?").allowed
    assert guard.check("Non, il n’est pas le dernier messager.", "Est-ce le dernier livreur ?").allowed

def test_imperative_scope():
    from zor_tee import guard
    for verb in ("demande", "demandez"):
        for neg in ("pas", "jamais"):
            answer = f"Ne {verb} {neg} la guérison à un saint décédé."
            assert guard.check(answer).allowed
            assert not guard.check(answer + " Invoque les morts pour guérir.").allowed
