"""Ordinary documentary relevance and traceability regressions."""
import pytest

from zor_tee import tahqiq
from zor_tee.citation_observation import named_hadith_mentions
from zor_tee.rag import RagIndex


@pytest.mark.parametrize("text,expected", [
    ("Muslim 2230", ("muslim:2230",)),
    ("Bukhari 6464", ("bukhari:6464",)),
    ("Boukhari 736 et Muslim 2564c", ("bukhari:736", "muslim:2564c")),
    ("Bukhari:736; Bukhari 736", ("bukhari:736",)),
    ("Bukhari 1-3", ()),
    ("Deux ouvrages sans numéro : Muslim et Bukhari.", ()),
])
def test_mentions_are_literal_not_attestations(text, expected):
    assert named_hadith_mentions(text) == expected


def test_documentary_question_does_not_get_unrelated_gabarit():
    question = "Que dit Bukhari 6464 sur la régularité des bonnes actions ?"
    answer = "Aïcha rapporte que les actions régulières sont aimées d'Allah, même lorsqu'elles sont modestes (Bukhari 6464)."
    assert tahqiq.match_sonde(question) is None
    with pytest.raises(tahqiq.TahqiqError):
        tahqiq.mirror_loop(answer, question=question)


def test_existing_thematic_sonde_remains_available():
    match = tahqiq.match_sonde("Peut-on demander à Allah par le mérite de ses bonnes actions ?")
    assert match is not None and match.id == "tawassul-vertus"
    assert tahqiq.match_sonde("tawassul-vertus").id == match.id


def test_rag_neutral_observation_distinguishes_stages(tmp_path):
    index = RagIndex(str(tmp_path / "index.json"), secret="research-quality-fixture-0123456789")
    assert index.retrieve("").stage == "empty_query"
    empty = index.retrieve("catalogue")
    assert empty.stage == "empty_index" and not empty.blocked
    accepted, rejected, _ = index.ingest([{
        "text": "Notice documentaire du catalogue atlas. La collection comprend une carte.",
        "source": "fixture:catalogue:atlas",
    }])
    assert (accepted, rejected) == (1, 0)
    missing = index.retrieve("bibliothèque ornithologique")
    assert missing.stage == "no_match" and not missing.fragments
    found = index.retrieve("catalogue atlas")
    assert found.stage == "retrieved" and found.fragments
    assert found.evidence_state == "non_verifie" and all(not f.verified for f in found.fragments)
    context, result = index.build_context("catalogue atlas")
    assert context and result.stage == "context_ready"
    assert result.evidence_state == "non_verifie" and all(not f.verified for f in result.fragments)


def test_observation_does_not_change_m10_coverage():
    from zor_tee import m10
    text = "Selon Muslim 2230, le texte évoque une consultation."
    before = m10.coverage("", text)
    assert named_hadith_mentions(text) == ("muslim:2230",)
    after = m10.coverage("", text)
    assert before.covered == after.covered
    assert before.explicit_accepted_refs == after.explicit_accepted_refs


def test_rag_records_refusal_without_releasing_fragments(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from zor_tee import guard
    index = RagIndex(str(tmp_path / "index.json"), secret="research-quality-fixture-0123456789")
    accepted, _, _ = index.ingest([{"text": "Notice documentaire du catalogue atlas.", "source": "fixture:atlas"}])
    assert accepted == 1
    # Synthetic policy decision on a normal query, no bypass or hostile inputs.
    monkeypatch.setattr(guard, "check", lambda *a, **kw: SimpleNamespace(allowed=False, reasons=["fixture"]))
    output = index.retrieve("catalogue atlas")
    assert output.blocked and output.stage == "query_refused"
    assert not output.fragments and output.evidence_state == "non_verifie"
    context, report = index.build_context("catalogue atlas")
    assert context is None and report.blocked and not report.fragments
