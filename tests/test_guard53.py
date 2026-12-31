from zor_tee import isnad, m10
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.host_observation import Passage
from zor_tee.host_onboarding import SAMPLES
from zor_tee.host_publication import decide_display
from zor_tee.source_fidelity import FidelityState as S, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline


def test_variant_not_parent():
    for label in ("Muslim 2033 d", "Muslim 2033 (d)", "Muslim 2033d",
                  "صحيح مُسْلِمٍ ٢٠٣٣ d", "مسلم ۲۰۳۳d"):
        result = m10.coverage("", label)
        assert not result.covered and result.unresolved_refs == ["muslim:2033d"]
        assert not result.explicit_accepted_refs
    assert m10.coverage("", "مسلم ٢١٧٩").explicit_accepted_refs == ["muslim:2179"]
    assert m10.coverage("", "Muslim 2033 à Paris").explicit_accepted_refs == ["muslim:2033"]
    assert m10.coverage("", "Muslim 2033 d-2034").unresolved_refs == ["muslim:2033d-2034"]


def test_reference_binding():
    for label, ref, matches in [
        ("Muslim 2033 d", "muslim:2033", False),
        ("Muslim 2033d", "muslim:2179", False),
        ("مسلم ٢٠٣٣ d", "muslim:2033", False),
        ("Muslim 2179", "bukhari:2179", False),
        ("Muslim 2179", "muslim:2179", True),
    ]:
        text = "Référence : " + label + "."
        seen = []
        def resolve(key):
            seen.append(key)
            return Passage("Synthetic fixture", SourceEvidence(key, "fixture", "v1", key, "test", True))
        out = decide_display("Question", text, manifest=SAMPLES["declared_all"],
            enabled=True, outline_reviewer=lambda d: ReviewedOutline(d, (ClaimSpan(0,len(text),ref),), True),
            resolve_passage=resolve, coverage_review=lambda *_: True, propose=lambda _: None,
            judge=lambda r,p: ClaimFinding(r, S.CONFORME, p.evidence))
        assert seen == ([ref] if matches else []), (text, seen, out)
        assert (out.action == "kept") == matches, out
        if not matches:
            assert out.review_status == "source_unverified" and out.text != text


def test_unconfirmed_opposition():
    chain = [isnad.ChainLinkInput(name, "haddathana") for name in
             ("Abdullah ibn Umar", "Nafi' Mawla Ibn Umar", "Malik ibn Anas", "Al-Bukhari")]
    for left, right in [("permits", "recommends"), ("unknown", "unknown"),
                        ("obligates", "permits"), ("prohibits", "typo")]:
        comparison = isnad.compare_hadiths(chain, chain, polarity_a=left, polarity_b=right,
                                          content_scope_confirmed=True)
        assert comparison.relationship == "unassessed" and not comparison.text_attested
