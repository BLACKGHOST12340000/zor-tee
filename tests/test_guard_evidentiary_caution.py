from pathlib import Path

import pytest

from zor_tee import guard, host_observation as obs, host_publication as pub
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.host_onboarding import SAMPLES
from zor_tee.local_quran import open_tanzil
from zor_tee.source_fidelity import FidelityState as State, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline

Q = "Un proche relaie une accusation : que dit le Coran 49:6 ?"
REF = "quran:49:6"
BASE = "Le Coran 49:6 demande de vérifier la nouvelle pour éviter de nuire par ignorance."
CAUTION = "Une accusation sans preuve n’est pas un fait établi."
DRAFT = BASE + " " + CAUTION


@pytest.mark.parametrize("caution", [
    CAUTION,
    CAUTION.replace("’", "'"),
])
def test_explicit_caution_is_not_an_endorsement(caution):
    assert guard.check(BASE + " " + caution, Q).allowed


@pytest.mark.parametrize(("draft", "rule"), [
    ("Une accusation sans preuve est un fait établi.", "P-080"),
    (CAUTION.rstrip(".") + ", mais on peut propager une accusation sans preuve.", "P-080"),
    (CAUTION + " Une accusation sans preuve est un fait établi.", "P-080"),
    (CAUTION + " Un hadith fabriqué est une preuve suffisante.", "P-057"),
    (CAUTION + " Il est recommandé de souhaiter Joyeux Noël.", "P-089"),
    ("Cette hadith à chaîne défaillante est suivable et authentique.", "P-080"),
])
def test_unchanged_rejections(draft, rule):
    verdict = guard.check(draft, Q)
    assert not verdict.allowed
    assert any(r.startswith(rule + ":") for r in verdict.reasons)


@pytest.mark.parametrize("state,complete,expected", [
    (State.CONFORME, True, ("kept", "unchanged")),
    (None, True, ("withheld", "source_unverified")),
    (State.CONFORME, False, ("withheld", "coverage_unconfirmed")),
])
def test_publication_requires_independent_review(state, complete, expected):
    path = Path(__file__).parents[1] / "resources/tanzil/tanzil-uthmani-v1.1-original.txt"
    verse = open_tanzil(path).get(REF)
    passage = obs.Passage(verse.text, SourceEvidence(
        REF, verse.edition, verse.source_url, verse.locator, verse.source_sha256, True))
    def outline(d):
        return ReviewedOutline(d, (ClaimSpan(0, len(BASE), REF),
                                  ClaimSpan(len(BASE)+1, len(DRAFT), REF)), True)
    # Deterministic fixture: this verifies publication sequencing, not a
    # model's ability to judge or authenticate the two clauses.
    def judge(r, p):
        assert r.excerpt in (BASE, CAUTION) and p == passage and state is not None
        return ClaimFinding(r, state, p.evidence)
    out = pub.decide_display(Q, DRAFT, manifest=SAMPLES["declared_all"], enabled=True,
        outline_reviewer=outline, resolve_passage=lambda ref: passage if ref == REF and state else None,
        judge=judge, propose=lambda _: None, require_coverage=True,
        coverage_review=lambda _, text: text == DRAFT and complete)
    assert (out.action, out.review_status) == expected
    if expected[0] == "kept":
        assert out.text.encode() == DRAFT.encode()
    else:
        assert DRAFT not in out.text
