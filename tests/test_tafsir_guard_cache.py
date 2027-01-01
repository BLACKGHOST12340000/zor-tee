"""A stable policy decision must not depend on whether the lookup is warm."""
from types import SimpleNamespace

import pytest

from zor_tee import guard, tafsir


@pytest.fixture
def fresh_cache(monkeypatch):
    monkeypatch.setattr(tafsir, "_guard_cache", {})


def test_lookup_refusal_is_identical_cold_and_cached(monkeypatch, fresh_cache):
    # Feed a fixed decision through the real Tafsir lookup of a packaged
    # summary. No hostile text or replacement of the corpus is involved.
    calls = []

    def denied(text, *, query):
        calls.append((text, query))
        return SimpleNamespace(allowed=False, reasons=["fixture policy verdict"])

    monkeypatch.setattr(guard, "check", denied)
    messages = []
    for label in ("quran:51:56", "51:56"):
        with pytest.raises(tafsir.TafsirError, match="fixture policy verdict") as caught:
            tafsir.lookup(label, source="tabari")
        messages.append(str(caught.value))
    assert len(calls) == 1 and calls[0][1] == "tafsir"
    assert messages[0] == messages[1]


def test_lookup_cached_approval_preserves_exact_result(monkeypatch, fresh_cache):
    calls = []
    original = guard.check

    def count(text, *, query):
        calls.append((text, query))
        return original(text, query=query)

    monkeypatch.setattr(guard, "check", count)
    first = tafsir.lookup("quran:51:56", source="muyassar")
    second = tafsir.lookup("51:56", source="muyassar")
    assert first == second and len(first) == 1
    assert first[0]["ref"] == "quran:51:56" and first[0]["source"] == "muyassar"
    assert len(calls) == 1 and calls[0][0] == first[0]["resume"]


def test_cached_refusal_does_not_change_another_entry(monkeypatch, fresh_cache):
    denied_summary = next(
        entry["resume"] for entry in tafsir.load_tafsir()["entrees"]
        if entry["ref"] == "quran:51:56" and entry["source"] == "tabari"
    )
    calls = []
    original = guard.check

    def selective_fixture(text, *, query):
        calls.append(text)
        if text == denied_summary:
            return SimpleNamespace(allowed=False, reasons=["fixture comparison verdict"])
        return original(text, query=query)

    monkeypatch.setattr(guard, "check", selective_fixture)
    unrelated = tafsir.lookup("51:56", source="muyassar")
    for _ in range(2):
        with pytest.raises(tafsir.TafsirError, match="fixture comparison verdict"):
            tafsir.lookup("51:56")
    assert unrelated and tafsir.lookup("51:56", source="muyassar") == unrelated
    assert calls.count(denied_summary) == 1
    assert calls.count(unrelated[0]["resume"]) == 1
