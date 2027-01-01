from dataclasses import replace
from unittest.mock import patch

from zor_tee import axiome, guard, tawhid


def test_verse_links():
    rows = tawhid.attributes_from_axiome()
    assert len(rows) == 39 and sum(x["occurrences"] for x in rows) == 46
    links = {(x["attribute"], s["reference"]): [p["textid"] for p in s["label_passages"]]
             for x in rows for s in x["scenes"]}
    assert sum(map(len, links.values())) == 50
    assert links["Al-Basir", "57:3-4"] == ["quran:57:4"]
    assert links["Al-Ahad", "112:1-4"] == ["quran:112:1"]
    assert links["Al-'Aziz", "59:22-24"] == ["quran:59:23", "quran:59:24"]
    assert links["Al-Khaliq", "59:22-24"] == ["quran:59:24"]
    assert all(not s["classification_verified"] for x in rows for s in x["scenes"])


def test_mismatched_wording():
    s = axiome.Axiome().scenes()[0]
    wording = axiome._label_passages(s)["Ar-Rahman"][0]["arabic_wording"]
    for bad in (replace(s, arabe=s.arabe.replace(wording, "X"+wording, 1)),
                replace(s, attributs=s.attributs + ["unknown"]),
                replace(s, arabe=s.arabe+" extra")):
        try:
            axiome._label_passages(bad)
        except axiome.AxiomeError:
            continue
        raise AssertionError("unbound label or trailing text")


def test_not_released_under_review():
    obj = axiome.Axiome()
    with patch.object(guard, "check", return_value=guard.Verdict(True, False, review=True)):
        assert all("label_passages" not in r for r in obj.presentation()["scenes"])
        assert not obj.visual_storyboard()
