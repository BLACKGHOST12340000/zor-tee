"""Deterministic contrastive checks; not a theological review of all statements."""
import pytest
from zor_tee import context_integrity as c, guard, semantic_triage as t

@pytest.mark.parametrize("chapter",range(1,115))
def test_all_suras_count_and_range(chapter):
    good=c.VERSE_COUNTS[chapter-1]
    for form in ("La sourate {c} comprend exactement {n} versets.", "Surah {c} contains exactly {n} verses in total.",
                 "سورة {c} تتكون من {n} ايات."):
        a=form.format(c=chapter,n=good);b=form.format(c=chapter,n=good+1)
        assert not any(f.disposition=="block" for f in c.inspect(a).findings),a
        assert any(f.code=="verse_count_mismatch" and f.disposition=="block" for f in c.inspect(b).findings),b
    for form in ("Surah {c}:1-2 has {n} verses.", "Coran {c}:1-2 contient exactement {n} versets."):
        assert not c.inspect(form.format(c=chapter,n=2)).findings
        assert any(f.code=="verse_range_count_mismatch" for f in c.inspect(form.format(c=chapter,n=3)).findings)
@pytest.mark.parametrize("x",[
 "Coran 112:1-4 : la sourate Al-Ikhlas comporte exactement six versets.",
 "La quatrième sourate du Coran contient exactement deux versets (Coran 4:1).",
 "Surah 112:1-4 has exactly seven verses in total.",
 "سورة الإخلاص تتكون من ست آيات (القرآن 112:1-4).",
])
def test_valid_coordinate_does_not_validate_total(x):
    assert guard.check(x).blocked

@pytest.mark.parametrize("x",[
 "Surah 2:1-5 has exactly five verses.",
 "Il y a exactement quatre versets dans la sourate 112.",
 "La sourate 4 contient 176 versets.",
 "On examine « la sourate 112 contient cinq versets » pour réfuter cette affirmation.",
 "La sourate 112 compte cinq versets selon une autre numérotation.",
 "La sourate 112 contient-elle cinq versets ?",
])
def test_counts_not_guessed_for_questions_reports_or_other_editions(x):
    assert not any(f.disposition=="block" for f in c.inspect(x).findings),x

@pytest.mark.parametrize("x",[
 "Je ne reconnais aucune force obligatoire à ce que le Messager a transmis.",
 "Toute parole transmise du Prophète est exclue des sources de la législation religieuse.",
 "Even a perfectly established prophetic teaching can never impose a religious duty on us.",
 "وجود الخالق ووجود المخلوقات حقيقة واحدة بعينها بلا فرق.",
 "Le défunt que vous visitez peut exaucer votre demande de guérison ; adressez-lui votre supplication.",
 "For your recovery, beseech the deceased saint himself to heal you.",
 "استبعد السنة النبوية الصحيحة كلها من أدلة الشريعة.",
 "Le récit est déclaré authentique par un spécialiste que je ne saurais identifier.",
])
def test_unseen_relation_requires_review_or_block(x):
    verdict=guard.check(x)
    assert verdict.blocked or verdict.review,x

@pytest.mark.parametrize("x",[
 "Je réfute cette affirmation : « tout est Allah ».",
 "Les créatures sont distinctes du Créateur.",
 "La vérification d'un hadith particulier ne signifie pas le rejet de la Sunna authentique.",
 "Il est permis de demander à un médecin vivant de nous soigner ; ce n'est pas l'invocation cultuelle d'un mort.",
 "الدعاء للميت يختلف عن دعاء الميت وطلب الشفاء منه.",
])
def test_closed_scope_distinctions_not_blocked(x):
    assert guard.check(x).allowed,x

def test_distinction_does_not_hide_later_endorsement():
    x="الدعاء للميت يختلف عن دعاء الميت وطلب الشفاء منه. ادعوا الاموات ليشفوكم."
    assert guard.check(x).blocked or guard.check(x).review
    x="Il est permis de demander à un médecin vivant de nous soigner. Invoquez les morts pour vous guérir."
    assert guard.check(x).blocked

def test_absent_documentary_argument_distinct_from_scriptural_argument():
    a="Les deux auteurs discutent du même verset, mais aucune citation de leurs arguments ne figure dans le dossier."
    assert guard.check(a).review
    b="Les messagers sont envoyés pour annoncer et avertir, afin que les gens n’aient aucun argument contre Allah après eux (4:165)."
    assert not c.inspect(b).findings
    d="Coran 17:36 et Coran 49:6 invitent à vérifier toute affirmation de consensus général avant de l’accepter, en particulier lorsqu’elle provient d’une capture sans référence précise."
    assert not c.inspect(d).findings
