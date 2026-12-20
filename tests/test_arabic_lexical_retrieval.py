"""Retrieval alone is not evidence; spelling folds only for word matching."""
import unicodedata

import pytest

from zor_tee import antiamnesia, rag
from zor_tee._textnorm import arabic_lexical_tokens


SECRET = "test-only-operation-aaaaaaaaaaaaaaaaaaaa"
VOCALIZED = "تُحْفَظُ مَخَطَّطَاتُ الْبَلَدِيَّةِ فِي الْأَرْشِيفِ الْعَامِّ."
UNMARKED = "تحفظ مخططات البلدية في الأرشيف العام."
OTHER_ARABIC = "الغزلان ترعى صباحا قرب النهر."
FRENCH = "Les plans municipaux sont conservés aux archives publiques."
ENGLISH = "The municipal plans are kept in public archives."


@pytest.mark.parametrize("text, expected", [
    ("مَخَطَّطَات،الأَرْشِيف؛العام", ["مخططات", "الأرشيف", "العام"]),
    ("مخـطّـطات١٢أرشيف", ["مخططات", "أرشيف"]),
    ("سُئِل: سئل، سيل؛ عِلْم، عُلِم", ["سئل", "سئل", "سيل", "علم", "علم"]),
    ("١٥٠،٢٧؛؟", []),
    ("الأَرْشِيف-Rapport 6114", ["الأرشيف"]),
])
def test_arabic_word_extraction(text, expected):
    assert arabic_lexical_tokens(unicodedata.normalize("NFKC", text)) == expected


@pytest.mark.parametrize("text, expected", [
    ("La pièce d’identité dûment co-signée", ["pièce", "d’identité", "dûment", "co-signée"]),
    ("This signed form is in the public archives", ["signed", "form", "public", "archives"]),
])
def test_latin_rag_tokens_unchanged(text, expected):
    assert rag._tokens(text) == expected


@pytest.mark.parametrize("stored, query", [
    (VOCALIZED, UNMARKED),
    (UNMARKED, VOCALIZED),
    (VOCALIZED, UNMARKED.replace("مخططات", "مخـططـات").replace("البلدية ", "البلدية،")),
])
def test_antiamnesia_rag_arabic_round_trip(tmp_path, stored, query):
    store_path = tmp_path / "memory.json"
    index_path = tmp_path / "rag.json"
    first = antiamnesia.MemoryStore(str(store_path), secret=SECRET)
    result = first.capture(stored, source="doc:archives", verified=True)
    assert result.accepted
    assert first.capture(OTHER_ARABIC, source="doc:nature", verified=True).accepted
    remembered = antiamnesia.MemoryStore(str(store_path), secret=SECRET)
    memory_before = store_path.read_bytes()
    found = remembered.find(query)
    assert [(r.content, score) for r, score in found] == [(stored, 1.0)]
    initial = rag.RagIndex(str(index_path), secret=SECRET)
    assert initial.add_memory_store(remembered) == (2, 0)
    index_before = index_path.read_bytes()
    reloaded = rag.RagIndex(str(index_path), secret=SECRET)
    retrieval = reloaded.retrieve(query)
    assert retrieval.stage == "retrieved" and retrieval.evidence_state == "non_verifie"
    assert [(f.text, f.source, f.verified) for f in retrieval.fragments] == [(stored, "doc:archives", False)]
    assert store_path.read_bytes() == memory_before
    assert index_path.read_bytes() == index_before
    assert not reloaded.retrieve("العسل الورود المناحل").fragments
    assert not remembered.find("العسل الورود المناحل")


def test_french_and_english_retrieval_with_mixed_documents(tmp_path):
    store = antiamnesia.MemoryStore(str(tmp_path / "memory.json"), secret=SECRET)
    for i, text in enumerate((FRENCH, ENGLISH, VOCALIZED)):
        assert store.capture(text, source=f"doc:{i}", verified=True).accepted
    index = rag.RagIndex(str(tmp_path / "rag.json"), secret=SECRET)
    assert index.add_memory_store(store) == (3, 0)
    for text in (FRENCH, ENGLISH):
        assert [(r.content, score) for r, score in store.find(text)] == [(text, 1.0)]
        out = index.retrieve(text)
        assert out.fragments[0].text == text
        assert out.scores[0] == 1.0
        assert not any(f.verified for f in out.fragments)
