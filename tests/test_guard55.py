import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from zor_tee import tahqiq as t


def test_legacy_selection():
    ok = dict(question="Question", reponse="Autre", ideal="Les fleurs du jardin.")
    assert json.loads(t.dataset([ok]))["chosen"] == ok["ideal"]
    with TemporaryDirectory(dir=".") as d:
        path = Path(d) / "test.candidate.json"
        for text in ("Allah n'est pas unique.", "Un savant autorise cette pratique. Il y a donc consensus."):
            try:
                t.dataset([ok, dict(ok, ideal=text)], path=path)
            except t.TahqiqError:
                assert not path.exists()
            else:
                raise AssertionError("unreviewed candidate")


def test_complete_frame():
    s = t._active()[0]
    ref = replace(s.refs_decisives[0], doc="x"*1500)
    try:
        t._squelette_for(replace(s, refs_decisives=[ref]*3))
    except t.TahqiqError:
        return
    raise AssertionError("partial frame")


def test_language_review():
    for fmt in ("sft", "dpo"):
        for line in t.dataset_from_bank(format=fmt).jsonl.splitlines():
            meta = json.loads(line)["meta"]
            assert meta["training_verified"] is False
            assert meta["notes_language_review_required"] == (meta["langue"] != "fr")
