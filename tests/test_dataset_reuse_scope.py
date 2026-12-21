"""Scope at admission and consumption never replaces current rights or evidence."""
from zor_tee.dataset_admission import admit_preference, write_json
from zor_tee.dataset_consumption import revalidate_attested_preference
from test_dataset_admission_10181 import Q, CHOSEN, REJECTED, REF, _validator


def test_scope_is_new_on_read_and_never_an_archived_trust_flag(tmp_path):
    rights_calls = []
    def rights(decision):
        rights_calls.append(decision.request.answer)
        return "fixture-rights"
    opts = dict(validator=_validator, rights_review=rights)
    def admit(**kwargs):
        return admit_preference(Q, CHOSEN, REJECTED, chosen_reference=REF,
                                rejected_reference=REF, **opts, **kwargs)
    assert admit() is None and not rights_calls
    assert admit(coverage_review=lambda *_: False) is None and not rights_calls
    assert admit(require_coverage=False, coverage_review=lambda *_: False) is None
    doc = admit(coverage_review=lambda q,a: (q,a)==(Q,CHOSEN))
    assert doc is not None and rights_calls == [CHOSEN, REJECTED]
    path = tmp_path / "scope.json"
    write_json(path, doc)
    before = path.read_bytes()
    rights_calls.clear()
    assert revalidate_attested_preference(path, **opts) is None
    assert revalidate_attested_preference(path, **opts, coverage_review=lambda *_: 1) is None
    assert not rights_calls
    assert revalidate_attested_preference(path, **opts,
        coverage_review=lambda q,a: (q,a)==(Q,CHOSEN)) == doc
    assert rights_calls == [CHOSEN, REJECTED] and path.read_bytes() == before
    # Compatibility is opt-in and still verifies both proofs and both rights.
    rights_calls.clear()
    assert admit(require_coverage=False) is not None
    assert revalidate_attested_preference(path, **opts, require_coverage=False) == doc
    assert rights_calls == [CHOSEN, REJECTED] * 2
