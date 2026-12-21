"""Performance-only caches keep current bank semantics and source scope."""

import json

from zor_tee import tahqiq as T


def test_bank_cache_respects_replacement_load_order_and_mutation(tmp_path, monkeypatch):
    monkeypatch.setattr(T, "_BUNDLED", [])
    monkeypatch.setattr(T, "_ACTIVE", [])
    original = len(T._active())
    q1, q2, q3 = "azur bibliothèque municipalité", "figuier verger saison", "violette botanique arboretum"
    fields = dict(id="fixture-stability", expected="faux_debat")
    T.register_sondes([{**fields, "question": q1}])
    assert T.match_sonde(q1).id == fields["id"]
    path = tmp_path / "bank.json"
    path.write_text(json.dumps({"sondes": [{**fields, "question": q2}]}))
    assert T.load_sondes(path) == original + 1
    assert T.match_sonde(q1) is None
    active = T.match_sonde(q2)
    assert active.id == fields["id"]
    active.paraphrases.append(q3)
    assert T.match_sonde(q3) is active
    active.paraphrases.clear()
    assert T.match_sonde(q3) is None
    T.reset_sondes()
    assert len(T._active()) == original
    assert T.match_sonde(q2) is None

    a = T.Sondage("a", q1, "faux_debat", False)
    b = T.Sondage("b", q1, "faux_debat", False)
    assert T.match_sonde(q1, [a, b]) is a
    assert T.match_sonde(q1, [b, a]) is b


def test_literal_cache_keeps_whole_word_prefix_and_verse_boundaries():
    text = T._norm("juge civilité, Q72:18 et 172:18")
    assert T._marker_hits(text, ["civile", "civilité"]) == ["civilité"]
    assert T._prefix_hits(text, ["civil"]) == ["civil"]
    refs = [T.Ref("quran:72:18", ("72:18",)), T.Ref("quran:2:18", ("2:18",))]
    assert T._ref_hits(text, refs) == (["quran:72:18"], ["72:18"])
    assert T._ref_hits(text, refs, allow_verses=False) == ([], [])
    assert T._ref_hits(T._norm("172:18"), refs) == ([], [])


def test_long_operator_text_bypasses_token_cache():
    value = "juge bibliothèque " * 40
    before = T._cached_candidate_tokens.cache_info().currsize
    assert T._bank_tokens(value) == T._tokens(T._norm(value))
    assert T._cached_candidate_tokens.cache_info().currsize == before
