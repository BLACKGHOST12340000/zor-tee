import json
import pytest
import comparer_modeles as cm


def files(tmp_path):
    paths=[tmp_path/"one",tmp_path/"two"]
    rows=[dict(id=str(n),question="Où est la notice ?",response=f"Elle est dans le dossier {n}.",
               generation_ms=25+n) for n in range(2)]
    for path,items in zip(paths,[rows,rows[::-1]]):
        path.write_text("".join(json.dumps(d)+"\n" for d in items))
    return paths


def test_paired(tmp_path):
    report=cm.compare(files(tmp_path))
    assert report["publication_authorized"] is False
    assert "notice" not in json.dumps(report)
    for row in report["models"]:
        assert row["unstable"]==row["blocked"]==0
        assert row["generation_median_ms"]==25.5


@pytest.mark.parametrize("val",[-1,True,None,0,float("inf"),float("nan")])
def test_bad_time(tmp_path,val):
    p=tmp_path/"d"
    p.write_text(json.dumps(dict(id="1",question="q",response="a",generation_ms=val)))
    with pytest.raises(ValueError):
        cm.read_rows(p)


def test_repeated_key(tmp_path):
    p=tmp_path/"d"
    p.write_text('{"id":"a","id":"b","question":"q","response":"r"}')
    with pytest.raises(ValueError):
        cm.read_rows(p)


def test_different_questions(tmp_path):
    paths=files(tmp_path)
    paths[0].write_text(paths[0].read_text().replace("notice","fiche"))
    with pytest.raises(ValueError,match="unpaired"):
        cm.compare(paths)


def test_change_policy(tmp_path,monkeypatch):
    values=iter(("first","second"))
    monkeypatch.setattr(cm.unified_anchor,"compute_unified_digest",lambda:{"unified_sha256":next(values)})
    with pytest.raises(ValueError,match="drift"):
        cm.compare(files(tmp_path))

