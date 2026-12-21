"""Independent synthetic host reviewers for finite expected test pairs."""
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.host_observation import Passage
from zor_tee.host_onboarding import SAMPLES
from zor_tee.source_fidelity import FidelityState, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline
from zor_tee.terrain_credit import TerrainCreditReview


def terrain_review(expected_pairs):
    # Bind both the exact question and answer before Terrain runs. Use
    # separate test callbacks through the real host review entry point.
    passages = {}
    keys = {}
    for i, (question, answer) in enumerate(sorted(set(expected_pairs))):
        reference = f"fixture:terrain-{i}"
        keys[question, answer] = reference
        evidence = SourceEvidence(
            reference, "synthetic-terrain-fixture", "test edition",
            "complete test answer", f"fixture-{i}", True,
        )
        passages[reference] = Passage(answer, evidence)

    def outline(draft):
        reference = keys.get((draft.question, draft.answer))
        if reference is None:
            return None
        return ReviewedOutline(draft, (ClaimSpan(0, len(draft.answer), reference),), True)

    def judge(request, passage):
        matched = passage.text == request.excerpt
        return ClaimFinding(
            request, FidelityState.CONFORME if matched else FidelityState.NON_VERIFIE,
            passage.evidence if matched else None,
        )

    def coverage(question, answer):
        return (question, answer) in keys

    return TerrainCreditReview(
        manifest=SAMPLES["declared_all"], outline_reviewer=outline,
        resolve_passage=passages.get, judge=judge, coverage_review=coverage,
    )
