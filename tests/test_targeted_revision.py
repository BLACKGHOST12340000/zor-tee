from dataclasses import replace

import pytest

from zor_tee import targeted_revision as tr
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.source_fidelity import FidelityState as S, SourceEvidence

QUESTION = "Quelle est la durée indiquée dans Muslim 2230 ?"
KEEP = "Le récit décrit une personne qui se rend chez un devin et lui pose une question."
BAD = "La prière de cette personne n’est pas acceptée pendant quatre nuits."
GOOD = "La prière de cette personne n’est pas acceptée pendant quarante nuits."
REF = "muslim:2230"
SOURCE = SourceEvidence(REF, "fixture-source", "fixture-edition", "https://sunnah.com/muslim:2230", "fixture-passage", True)
ORIGINAL = KEEP + "\n" + BAD
FIXED = KEEP + "\n" + GOOD

def spans(answer, reference=REF):
    return ClaimSpan(0, len(KEEP), reference), ClaimSpan(len(KEEP) + 1, len(answer), reference)

def plan(draft):
    if draft.question == QUESTION and draft.answer in (ORIGINAL, FIXED):
        return tr.ReviewedOutline(draft, spans(draft.answer), True)
    return None

def judge(req):
    label = S.NON_VERIFIE
    if req.question == QUESTION:
        if req.answer == ORIGINAL and req.span in spans(ORIGINAL):
            label = S.CONTRADICTOIRE if req.excerpt == BAD else S.CONFORME
        elif req.answer == FIXED and req.span in spans(FIXED):
            label = S.CONFORME
    return ClaimFinding(req, label, SOURCE if label is not S.NON_VERIFIE else None)

def run(*, outline=plan, reviewer=judge, proposer=lambda finding: GOOD, text=ORIGINAL):
    return tr.review_once(QUESTION, text, outline_reviewer=outline,
                          claim_reviewer=reviewer, replacement_provider=proposer)

def test_real_policy_preserves_faithful_part():
    calls = []
    def propose(finding):
        calls.append(finding.request.excerpt)
        return GOOD
    r = run(proposer=propose)
    assert r.status == "suggestion_reviewed"
    assert r.suggestion == FIXED
    assert r.suggestion[:len(KEEP)].encode() == ORIGINAL[:len(KEEP)].encode()
    assert calls == [BAD]
    assert r.before == (S.CONFORME, S.CONTRADICTOIRE)
    assert r.after == (S.CONFORME, S.CONFORME)

def test_no_callbacks_no_revision():
    assert tr.review_once(QUESTION, ORIGINAL).status == "review_required"

def test_invalid_input():
    assert tr.review_once(QUESTION, None).status == "invalid_input"

def test_correct_answer_not_regenerated():
    assert run(text=FIXED, proposer=lambda f: pytest.fail("unexpected revision")).status == "unchanged"

@pytest.mark.parametrize("make", [
    lambda d: tr.ReviewedOutline(d, spans(d.answer)[:-1], True),
    lambda d: tr.ReviewedOutline(d, spans(d.answer), False),
    lambda d: tr.ReviewedOutline(replace(d, answer=d.answer + "!"), spans(d.answer), True),
    lambda d: tr.ReviewedOutline(replace(d, question=d.question + "?"), spans(d.answer), True),
    lambda d: tr.ReviewedOutline(d, (spans(d.answer)[0], replace(spans(d.answer)[1], start=0)), True),
])
def test_outline_must_cover_exact_text(make):
    def fail(_):
        pytest.fail("unexpected reviewer")
    assert run(outline=make, reviewer=fail).status == "outline_unverified"

def test_unknown_segment_blocks_edit_even_with_contradiction():
    def review(r):
        return ClaimFinding(r, S.NON_VERIFIE) if r.excerpt == KEEP else judge(r)
    assert run(reviewer=review, proposer=lambda f: pytest.fail("edit despite missing proof")).status == "source_unverified"

def test_limit_one_known_contradiction():
    def review(r):
        return ClaimFinding(r, S.CONTRADICTOIRE, SOURCE)
    assert run(reviewer=review, proposer=lambda f: pytest.fail("multiple edits")).status == "manual_revision_required"

@pytest.mark.parametrize("value", [None, "", BAD, " " + GOOD, GOOD + "\nNouvelle affirmation", "x"*4001, GOOD+"\u200f"])
def test_invalid_replacements(value):
    r = run(proposer=lambda _: value)
    assert r.status == "invalid_replacement" and r.suggestion is None

def test_added_detail_cannot_reuse_old_outline():
    r = run(proposer=lambda _: GOOD + " Le rendez-vous avait lieu le matin.")
    assert r.status == "revision_outline_unverified" and r.suggestion is None

def test_after_reviewer_must_attest_the_full_context():
    def review(r):
        decision = judge(r)
        if r.answer == FIXED:
            return replace(decision, request=replace(r, answer=ORIGINAL))
        return decision
    assert run(reviewer=review).status == "revision_unverified"

@pytest.mark.parametrize("which", [KEEP, GOOD])
def test_source_changes_require_manual_review(which):
    def review(r):
        decision = judge(r)
        if r.answer == FIXED and r.excerpt == which:
            return replace(decision, evidence=replace(SOURCE, edition="une autre édition"))
        return decision
    assert run(reviewer=review).status == "source_changed"

def test_source_reference_not_interchangeable():
    def review(r):
        return ClaimFinding(r, S.CONFORME, replace(SOURCE, reference="muslim:2230a"))
    assert run(reviewer=review).status == "source_unverified"

def test_guard_on_final_text_not_replaced_by_reviewer(monkeypatch):
    class Refused:
        allowed = False
    monkeypatch.setattr(tr.manhaj.guard, "check", lambda *_: Refused())
    assert run().status == "policy_refused"

def test_unavailable_review():
    def broken(_):
        raise TimeoutError()
    assert run(outline=broken).status == "review_error"
