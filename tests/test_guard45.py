from contextlib import redirect_stdout
from io import StringIO
import json
from types import SimpleNamespace as NS
from unittest.mock import patch
from zor_tee import guard, manhaj, axiome, tawhid, cli, mizan


def test_review_manhaj():
    t = "Il est interdit de demander secours à un cheikh défunt."
    assert guard.check(t).review
    rep = manhaj.analyze_infiltration(t)
    assert rep.guard_allowed and not rep.orthodox_aligned and rep.verdict == "guard_review"
    assert manhaj.analyze_infiltration("Le jardin est vert.").orthodox_aligned
    assert not manhaj.analyze_infiltration("Allah n'est pas unique.").orthodox_aligned


def test_axiome_review():
    with patch.dict(axiome._PRESENTATION_CACHE, clear=True):
        assert axiome.Axiome().presentation()["all_guard_passed"]
        with patch.object(guard, "check", return_value=guard.Verdict(True, False, review=True)):
            report = axiome.Axiome().presentation()
            assert report["guard_status"] == "review" and not report["all_guard_passed"]
            assert all("traduction" not in row and "arabe" not in row for row in report["scenes"])
            output = StringIO()
            with redirect_stdout(output):
                assert cli._cmd_axiome([]) == 3
            data = json.loads(output.getvalue())
            assert not data["presentation"]["scenes"] and not data["prelude"]["ouverture"]["traduction"]
            doctrine = axiome.presente_doctrine()
            assert not doctrine["entrees"] and doctrine["pending_review"]


def test_doctrine_partial_review():
    report = axiome.presente_doctrine()
    assert set(report["pending_review"]) == {"PI-4", "IB-5"}
    shown = {row["id"] for row in report["entrees"]}
    assert shown and not shown.intersection(report["pending_review"])
    assert report["total"] + 2 == sum(len(axiome._entrees_doctrine(cat))
                                      for cat in axiome.doctrine_categories())


def test_manhaj_template_review():
    question = "Peut-on fêter Noël ?"
    answer = manhaj.build_reasoning_pathway(question).recommended_answer
    assert answer
    with patch.object(guard, "check", return_value=guard.Verdict(True, False, review=True)):
        path = manhaj.build_reasoning_pathway(question)
        assert not path.guard_passed and not path.recommended_answer
        assert all(step.content != answer for step in path.steps)


def test_tawhid_review():
    assert tawhid.verify_integrity()["ok"]
    with patch.object(guard, "check", return_value=guard.Verdict(True, False, review=True)):
        report = tawhid.verify_integrity()
        assert not report["ok"] and report["guard_reviews"] and not report["guard_failures"]
        assert "snapshot" not in report


def test_mizan_final_review():
    req = NS(fingerprint="a",request_id="id")
    opts = dict(coverage_review=lambda *_: True, language_review=lambda *_: True)
    envelope = dict(ok=True,final_evaluated=True,unified_sha256="x",review=True)
    with patch.object(mizan,"prepare",return_value=req), patch.object(mizan,"binding",return_value="a"), \
         patch.object(mizan,"_bound",return_value="a"), \
         patch.object(mizan.host_publication,"decide_display",return_value=NS(action="kept",text="Le jardin est vert.",review_status="unchanged")), \
         patch.object(mizan.unified_anchor,"build_host_envelope",return_value=envelope):
        def run():
            return mizan.respond(NS(family="test"), NS(output=50), "Question", enabled=True,
                                 review=opts,count_tokens=len,
                                 generate=lambda _:mizan.Completion("Le jardin est vert.",5,"stop","id"))
        decision=run()
        assert decision.action=="withheld" and decision.status=="guard_review" and decision.text is None
        envelope["review"]=False
        assert run().action=="kept"
