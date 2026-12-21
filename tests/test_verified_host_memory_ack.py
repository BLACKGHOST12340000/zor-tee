import pytest

from zor_tee.hifz import HifzStore
from zor_tee.verified_host import UnverifiedCognitiveResponse, VerifiedHost
from test_audit_verified_host_10181 import Q, REF, answer, new, validator_for


def broken():
    raise OSError("private sink failure")


@pytest.mark.parametrize(("strict", "returned", "accepted"), [
    (False, None, True), (False, True, True), (False, False, False),
    (False, 1, False), (False, "ok", False), (False, broken, False),
    (True, None, False), (True, True, True), (True, False, False),
    (True, 1, False), (True, broken, False),
])
def test_cognitive_delivery_requires_sink_contract(strict, returned, accepted):
    text=answer()
    observed=[]
    def sink(decision):
        observed.append(decision.request)
        return returned() if callable(returned) else returned
    gated=VerifiedHost(validator_for(text)).cognitive_callback(
        lambda _:text, lambda *_:REF, record_evidence=sink, require_durable_ack=strict,
        coverage_review=lambda q, a: (q, a) == (Q, text)
    )
    if accepted:
        assert gated(Q)==text
    else:
        with pytest.raises(UnverifiedCognitiveResponse) as error:
            gated(Q)
        assert "private sink failure" not in str(error.value)
    assert len(observed)==1
    assert (observed[0].question, observed[0].answer, observed[0].reference)==(Q,text,REF)


def test_cognitive_no_credit_on_explicit_negative_ack(tmp_path,monkeypatch):
    a,_=new(tmp_path,monkeypatch); a.installer()
    text=answer()
    t=a.terrain_actif()
    t.cognitif=VerifiedHost(validator_for(text)).cognitive_callback(
        lambda _:text, lambda *_:REF, record_evidence=lambda _:False,
        coverage_review=lambda q, a: (q, a) == (Q, text))
    result=t.une_manche(question=Q)
    assert result.erreur_technique and result.hasanat==result.dhanb==0
    assert not t.ledger.entries


def test_trace_reports_duplicate_without_promoting_raw_metadata(tmp_path,monkeypatch):
    a,store=new(tmp_path,monkeypatch); a.installer()
    text=answer()
    assert store.learn(Q,text)["stored"]
    out=VerifiedHost(validator_for(text),ancrage=a,store=store).trace_turn(
        Q,text,REF,budget_ms=500,coverage_review=lambda q,a:(q,a)==(Q,text))
    assert out.trace_accepted and not out.memory_stored
    assert out.reason=="trace accepted; duplicate memory, provenance unchanged"
    assert HifzStore(str(tmp_path/"memory.json"))._records[0].tags==[]
