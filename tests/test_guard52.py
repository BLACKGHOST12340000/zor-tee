import asyncio
from zor_tee import cascade, guard, seed
from zor_tee.source_entailment import compare_sources


def test_disputed_premises():
    for positive, negative, rule, target in [
        ("File r0 is approved.", "File r0 is not approved.",
         "If r0 is approved, then r1 is approved.", "File r1 is approved."),
        ("Le dossier r0 est valide.", "Le dossier r0 n'est pas valide.",
         "Si r0 est valide, alors r1 est valide.", "Le dossier r1 est valide."),
        ("الملف r0 معتمد.", "الملف r0 ليس معتمدا.",
         "يكفي اعتماد الملف r0 لكي يعتمد الملف r1.", "الملف r1 معتمد."),
    ]:
        for docs in ([positive, negative, rule], [rule, negative, positive]):
            result = compare_sources(docs, target)
            assert result.state == "conflict" and len(result.witnesses) == 3
            assert compare_sources(docs + [target], target).witnesses == ((4, 1),)


def test_independent_route_and_cycle():
    docs = ["File r0 is approved.", "File r0 is not approved.",
            "If r0 is approved, then r1 is approved.",
            "If r1 is approved, then r2 is approved.",
            "If r2 is approved, then r1 is approved."]
    assert compare_sources(docs, "File r2 is not approved.").state == "conflict"
    docs.extend(["File r3 is approved.", "If r3 is approved, then r1 is approved."])
    result = compare_sources(docs, "File r2 is approved.")
    assert result.state == "supported" and result.witnesses == ((4, 1), (6, 1), (7, 1))


def test_local_packet_review():
    from unittest.mock import patch
    # Exercise only the offline receive path, even without the optional HTTP client.
    with patch.object(cascade, "_AIOHTTP_AVAILABLE", True):
        node = cascade.MeshDaemon("local", seed.SeedManager("fixture"*8), guard.Guard())
    for i, (text, expected) in enumerate([
        ("Il est interdit de demander secours à un cheikh défunt.", "rejected"),
        ("Les fleurs du jardin.", "success"),
        ("Allah n'est pas unique.", "rejected"),
    ]):
        packet = node._sign_payload({"pulse_id": str(i), "content": text})
        out = asyncio.run(node.receive_mesh_packet(packet, "local"))
        assert out["status"] == expected, out
        if i == 0:
            assert out["message"] == "guard_review"


def test_partial_and_conflicting_documentary_review():
    from zor_tee.claim_review import ClaimFinding, ClaimSpan
    from zor_tee.host_observation import Passage
    from zor_tee.host_onboarding import SAMPLES
    from zor_tee.host_publication import decide_display
    from zor_tee.source_fidelity import FidelityState as S, SourceEvidence
    from zor_tee.targeted_revision import ReviewedOutline
    first = "Les fleurs sont jaunes."
    text = first + " Le jardin est fermé."
    spans = (ClaimSpan(0, len(first), "a"), ClaimSpan(len(first)+1, len(text), "b"))
    for outline, second, expected in [
        (spans[:1], S.CONFORME, "outline_unverified"),
        (spans, S.NON_VERIFIE, "source_unverified"),
        (spans, S.CONTRADICTOIRE, "invalid_replacement"),
        (spans, S.CONFORME, "unchanged"),
    ]:
        def resolve(ref):
            return Passage(first if ref == "a" else text[len(first)+1:],
                           SourceEvidence(ref, "fixture", "v1", ref, "test", True))
        result = decide_display("Question", text, manifest=SAMPLES["declared_all"],
            enabled=True, outline_reviewer=lambda d: ReviewedOutline(d, outline, True),
            resolve_passage=resolve, coverage_review=lambda *_: True, propose=lambda _: None,
            judge=lambda r, p: ClaimFinding(r, second if r.span.reference == "b" else S.CONFORME, p.evidence))
        assert result.review_status == expected, result
        assert (result.text == text) == (expected == "unchanged")
