"""Regression for pure lexical memoization, without changing Hifz validation."""
import pytest
from zor_tee import guard, manhaj
from zor_tee.hifz import HifzStore
@pytest.mark.parametrize('sentence',[
    "Allah est Unique (Coran 112:1).",
    "L'association à Allah est interdite.",
    "Il ne faut pas adorer les idoles.",
    "Fasting Ramadan is required.",
    "A fabricated narration is not valid evidence.",
    "لا يجوز عبادة غير الله",
    "", "C'est un texte académique (Coran 112:1).",
])
def test_lexical_cache_equivalent(sentence):
    expected=guard._sentence_has_rejection_uncached(sentence)
    assert guard._sentence_has_rejection(sentence)==expected
    assert guard._sentence_has_rejection(sentence)==expected

def test_hifz_keeps_full_validation_on_reload(tmp_path,monkeypatch):
    monkeypatch.setenv("ZOR_HIFZ_SECRET","local-functional-test-secret-only-1234567890")
    store=HifzStore(str(tmp_path/"s.json"))
    assert store.learn("Question A ?", "Allah est Unique (Coran 112:1).")["stored"]
    actual=HifzStore._validate
    calls=[]
    def instrument(self,q,a):
        calls.append((q,a))
        return actual(self,q,a)
    monkeypatch.setattr(HifzStore,"_validate",instrument)
    assert store.learn("Question B ?", "Allah est Unique (Coran 112:1).")["stored"]
    assert {q for q,a in calls}=={"Question A ?","Question B ?"}
    calls.clear()
    assert HifzStore(str(tmp_path/"s.json")).stats()["records"]==2
    assert {q for q,a in calls}=={"Question A ?","Question B ?"}

@pytest.mark.parametrize("text",["Allah est Unique.", "Allah is One.", "La prière est prescrite.", "الله أحد"])
def test_prototype_score_cache_equivalent(text):
    from zor_tee import semantics
    n=semantics._normalize(text)
    assert semantics._prototype_scores(n)==semantics._prototype_scores_uncached(n)
    assert semantics._prototype_scores(n)==semantics._prototype_scores_uncached(n)

def test_m10_whole_word_pattern_unchanged():
    from zor_tee import m10
    assert m10._word_match("Coran", "le coran est cité")
    assert not m10._word_match("Coran", "coranique")
