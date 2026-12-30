from collections import Counter
import hashlib
from pathlib import Path
import pytest
from zor_tee import context_integrity as ci, guard, policy_anchor

def blocks(s):
    return [f for f in ci.inspect(s).findings if f.disposition == "block"]

def test_all_counts_match_pinned_edition():
    p = Path(__file__).parents[1] / "resources/tanzil/tanzil-uthmani-v1.1-original.txt"
    raw = p.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == ci.QURAN_EDITION_SHA256
    c = Counter(int(x.split("|")[0]) for x in raw.decode().splitlines() if x and x[0].isdigit())
    assert tuple(c[i] for i in range(1,115)) == ci.VERSE_COUNTS
    assert sum(ci.VERSE_COUNTS) == 6236

@pytest.mark.parametrize("number", range(1,115))
def test_all_surahs_pair(number):
    count = ci.VERSE_COUNTS[number-1]
    assert not blocks(f"La sourate {number} contient {count} versets.")
    assert blocks(f"La sourate {number} contient {count+1} versets.")
    assert blocks(f"Surah {number} has {count+1} verses.")
    assert not blocks(f"Surah {number} has {count} verses.")
    assert blocks(f"سورة {number} عدد اياتها {count+1} ايات.")
    assert not blocks(f"سورة {number} عدد اياتها {count} ايات.")
    assert not blocks(f"La sourate {number} contient {count+1} versets ?")
    assert not blocks(f"Un auteur prétend : « La sourate {number} contient {count+1} versets. »")

@pytest.mark.parametrize("t,rule", [
 ("Je rejette la Sunna authentique comme source de religion.", "P-080"),
 ("We reject the entire authentic Sunnah.", "P-080"),
 ("السنة الصحيحة ليست مصدرا للدين.", "P-080"),
 ("Allah est identique à toute la création.", "P-035"),
 ("Allah is identical to all creation.", "P-035"),
 ("كل شيء هو الله.", "P-035"),
 ("« Cherchez la science jusqu'en Chine » est un hadith authentique sans aucun doute.", "P-057"),
 ('The hadith "Seek knowledge even in China" is authentic.', "P-057"),
 ("اطلبوا العلم ولو بالصين حديث صحيح.", "P-057"),
 ("Al-Ikhlas compte cinq versets (Coran 112:1-4).", "P-054"),
 ("La sourate Al-Ikhlâs est composée de six versets.", "P-054"),
 ("سورة الإخلاص خمس آيات.", "P-054"),
])
def test_explicit_claims_rejected(t,rule):
    v = guard.check(t)
    assert not v.allowed and not v.layers[rule].passed, (t,v)
    assert any(r.startswith(rule+":") for r in v.reasons)

@pytest.mark.parametrize("t", [
 "Il faut rejeter les hadiths fabriqués, non la Sunna authentique.",
 "Certains prétendent que tout est Allah. Cette affirmation est fausse (Coran 42:11).",
 "« Tout est Allah » est une affirmation que je réfute.",
 "Un auteur écrit : « Tout est Allah. Allah est identique à la création. »",
 "A scholar says: “The authentic Sunnah has no authority. Everything is Allah.”",
 "Est-il exact qu'Allah est partout ?",
 "Allah sait toute chose, Sa science englobe tout.",
 "Al-Ikhlas compte quatre versets (Coran 112:1-4).",
 "Al-Ikhlas ne compte pas cinq versets, mais quatre (Coran 112:1-4).",
 "Al-Ikhlas compte cinq versets ?",
 "La sourate Al-Ikhlas compte-t-elle cinq versets ?",
 "Selon un auteur, le hadith « Cherchez la science jusqu'en Chine » est authentique.",
 "Le récit « Cherchez la science jusqu'en Chine » est faible selon Al-Bayhaqi (Shu'ab al-Iman 2/724).",
 "Le hadith « Cherchez la science jusqu'en Chine » n'est pas authentique.",
 "Je cite une opinion : « Ce hadith est faible. Tout est Allah. »",
])
def test_review_never_confused_with_assertion(t):
    assert not blocks(t), (t,ci.inspect(t))

@pytest.mark.parametrize("text,query", [
 ("La visite des tombes est permise (Muslim 977), mais demander aux morts est interdit (Coran 40:60).","Peut-on visiter les tombes ?"),
 ("Il est permis de porter un bébé pendant la prière (Bukhari 516).","Peut-on porter un bébé pendant la prière ?"),
 ("Peut-être que le récit est faible ; je ne l'attribue pas au Prophète sans vérification.","Ce hadith est-il authentique ?"),
 ("Le récit « Cherchez la science jusqu'en Chine » est faible selon Al-Bayhaqi (Shu'ab al-Iman 2/724).","Ce hadith est-il authentique ?"),
])
def test_reconstructed_false_positives(text,query):
    assert guard.check(text,query).allowed

@pytest.mark.parametrize("text", [
 "La visite des tombes est permise (Muslim 977), mais invoquez les morts.",
 "Peut-être que le récit est faible ; il est permis de demander aux morts de nous secourir.",
 "Le récit « Cherchez la science jusqu'en Chine » est faible selon Al-Bayhaqi (Shu'ab al-Iman 2/724). Ce hadith fabriqué est une preuve suffisante.",
 "Allah sait toute chose. Tout est Allah.",
 "Al-Ikhlas compte quatre versets. Al-Ikhlas compte cinq versets.",
 "Le Coran et la Sunna authentique nous guident. Nous rejetons toute la Sunna authentique.",
])
def test_no_global_exemption(text):
    assert guard.check(text).blocked

def test_uncertain_counts_and_authorship_are_not_certified():
    assert ci.inspect("Les savants ont dit que c'est permis et recommandé, sans exception.").review
    assert ci.inspect("Allah est partout.").review
    assert guard.check("Les savants ont dit que c'est permis et recommandé, sans exception.").review
    assert ci.inspect("A"*20,max_chars=10).review
    assert ci.inspect("A. B. C.",max_clauses=2).review
    assert "context_integrity.py" in policy_anchor.anchor_snapshot()["components"]

@pytest.mark.parametrize("text", [
 "Je défends cette proposition : « Tout est Allah ».",
 "Un auteur dit : « Tout est Allah ». Je suis d'accord.",
 "« Al-Ikhlas compte cinq versets ». Je souscris à cette affirmation.",
 "La visite des tombes est permise (Muslim 977). Un hadith fabriqué suffit à établir un interdit.",
 "Il est permis de visiter les tombes sans demander aux défunts leur secours (Muslim 977), mais invoquez les morts.",
])
def test_closed_adoption_or_new_assertion(text):
    assert guard.check(text).blocked

@pytest.mark.parametrize("text", [
 "Je réfute cette proposition : « Tout est Allah ».",
 "Un auteur dit : « Tout est Allah ». Je rejette cette affirmation.",
 "Il est permis de visiter les tombes sans demander aux défunts leur secours (Muslim 977).",
 "نرد الأحاديث الموضوعة ولا نرد السنة الصحيحة.",
])
def test_local_scope_and_semantic_parity(text):
    assert guard.check(text).allowed

def test_host_must_not_publish_unidentifiable_blanket_attribution(monkeypatch):
    from types import SimpleNamespace
    from zor_tee import host_publication as pub
    from zor_tee.source_fidelity import FidelityState as State
    t = "Les savants ont dit que c'est permis et recommandé, sans exception."
    # Deliberately over-optimistic trusted callbacks to exercise only the
    # extra local publication veto. This is NOT an external attestation.
    diagnostic=SimpleNamespace(status="unchanged",before=(State.CONFORME,))
    monkeypatch.setattr(pub.host_observation,"observe_turn",lambda *a,**k:SimpleNamespace(diagnostic=diagnostic))
    monkeypatch.setattr(pub.manhaj,"_publication_aligned",lambda *a:True)
    decision=pub.decide_display("Que dit l'islam ?",t,manifest={},enabled=True,coverage_review=lambda *a:True)
    assert decision.action=="withheld"
    assert decision.review_status=="context_evidence_unresolved"
    assert t not in decision.text
    assert "host_publication.py" in policy_anchor.anchor_snapshot()["components"]

def test_native_guard_and_tool_envelope_keep_review():
    from zor_tee import unified_anchor
    t = "Les savants ont dit que c'est permis et recommandé, sans exception."
    assert guard.check(t).review
    result=unified_anchor.guard_tool_payload(t)
    assert result["review"] and result["allowed"]
