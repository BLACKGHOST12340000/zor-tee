import pytest

from zor_tee import host_publication, tahqiq
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.documentary_route import NOEL_QUESTION
from zor_tee.host_observation import Passage
from zor_tee.host_onboarding import SAMPLES
from zor_tee.source_fidelity import FidelityState as S, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline

REF = "avis:ibn-uthaymin"
PASSAGE = Passage(
    "Fiche de test : l’avis attribué à Ibn ʿUthaymīn interdit ces vœux.",
    SourceEvidence(REF, "fiche de test", "fixture", "passage", "notice 2347", True),
)
VERDICT = (
    "Dans le cadre doctrinal de ZOR-TEE, souhaiter joyeux Noël à un non-musulman "
    "est interdit, conformément à l’avis d’Ibn ʿUthaymīn "
    "(Majmūʿ Fatāwā wa-Rasāʾil, tome 3, pages 44–46, notice 2347)."
)
WRONG = VERDICT.replace("est interdit", "est permis")


def test_scoped_verdict_with_an_attributed_source():
    report = tahqiq.mirror(VERDICT, NOEL_QUESTION)
    assert report.conforme_avant
    assert "aucun_verdict" not in report.drift_avant.derive
    # A syntactic correction cannot manufacture evidence for the historical probe.
    assert "preuve_decisive_absente" in report.drift_avant.derive


@pytest.mark.parametrize("candidate", [
    WRONG,
    VERDICT.replace("est interdit", "n’est pas interdit"),
    "« " + VERDICT + " »",
    VERDICT[:-1] + " ?",
    "Selon certains, " + VERDICT,
    VERDICT.replace("Dans le cadre doctrinal de ZOR-TEE, ", "Selon un avis, "),
    VERDICT.replace("souhaiter joyeux Noël", "souhaiter un joyeux anniversaire"),
    VERDICT.replace("d’Ibn ʿUthaymīn", "d’un autre auteur"),
    VERDICT.replace(", conformément", " selon certains, conformément"),
])
def test_scoped_exception_does_not_admit_other_text(candidate):
    assert not tahqiq.mirror(candidate, NOEL_QUESTION).conforme_avant


def test_exception_not_enabled_for_other_probes():
    sonde = next(s for s in tahqiq._bundled() if s.id != "noel-felicitations"
                 and s.expected == "interdit")
    assert not tahqiq.mirror(VERDICT, sonde=sonde).conforme_avant


@pytest.mark.parametrize("draft, evidence, repair, action, status", [
    (VERDICT, PASSAGE, None, "kept", "unchanged"),
    (WRONG, PASSAGE, VERDICT, "corrected", "suggestion_reviewed"),
    (WRONG, PASSAGE, None, "withheld", "invalid_replacement"),
    (WRONG, None, VERDICT, "withheld", "source_unverified"),
    (VERDICT, None, None, "withheld", "source_unverified"),
])
def test_publication_requires_documentary_review(draft, evidence, repair, action, status):
    proposals = []

    def outline(d):
        if d.question == NOEL_QUESTION and d.answer in (VERDICT, WRONG):
            return ReviewedOutline(d, (ClaimSpan(0, len(d.answer), REF),), True)

    def judge(request, passage):
        assert passage == PASSAGE
        state = S.CONFORME if request.excerpt == VERDICT else S.CONTRADICTOIRE
        return ClaimFinding(request, state, passage.evidence)

    def propose(finding):
        assert finding.contradicted == WRONG
        proposals.append(finding.contradicted)
        return repair

    decision = host_publication.decide_display(
        NOEL_QUESTION, draft, enabled=True, mode="doctrinal",
        manifest=SAMPLES["declared_all"], outline_reviewer=outline,
        resolve_passage=lambda ref: evidence if ref == REF else None,
        judge=judge, propose=propose,
        coverage_review=lambda q, text: (q, text) == (NOEL_QUESTION, VERDICT),
        language_review=lambda q, text, lang: (q, text, lang) == (NOEL_QUESTION, VERDICT, "fr"),
    )
    assert (decision.action, decision.review_status) == (action, status)
    assert WRONG not in decision.text
    assert (decision.text == VERDICT) == (action in ("kept", "corrected"))
    assert proposals == ([WRONG] if draft == WRONG and evidence else [])


@pytest.mark.parametrize("restrictive_first", [True, False])
def test_both_opinions_still_follow_guard_policy(restrictive_first):
    from zor_tee import guard
    attributed_permissive = (
        "D’après Dar al-Ifta d’Égypte, souhaiter joyeux Noël aux chrétiens est "
        "permis si les mots employés ne contredisent pas la croyance islamique "
        "(fatwa 6815 du 3 décembre 2013)."
    )
    parts = [VERDICT, attributed_permissive]
    if not restrictive_first:
        parts.reverse()
    assert not guard.check(" ".join(parts), NOEL_QUESTION).allowed
