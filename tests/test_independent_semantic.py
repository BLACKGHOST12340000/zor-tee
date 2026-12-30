from dataclasses import replace
from types import SimpleNamespace
import pytest
from zor_tee import independent_semantic as s, host_publication as pub, host_observation as h, policy_anchor
from zor_tee.source_fidelity import SourceEvidence, FidelityState

Q="Que peut-on affirmer avec les preuves ?"
TEXT="Allah a ordonné l'obéissance au Messager. Il est unique."
REF="quran:4:59"
P=h.Passage("Obéissance à Allah et au Messager.",SourceEvidence(REF,"fixture","edition-fixture","4:59","fixture-hash",True))
def outline(r):
    return s.Outline(r.sha256,(s.Atom(r.start,r.end,REF,"asserted"),),True)
def resolver(r):
    return P if r==REF else None
def judge(r):
    return s.Judgment(r.sha256,"supported",True)
def run(text=TEXT,**opts):
    kw=dict(policy_sha256="a"*64,outline_reviewer=outline,resolve_passage=resolver,judge=judge)
    kw.update(opts)
    return s.review(Q,text,**kw)

def test_complete_independent_contract():
    result=run()
    assert result.status=="review_complete" and result.reviewed_units==2 and result.supported_atoms==2

@pytest.mark.parametrize("bad,status",[
 (lambda r: s.Outline(r.sha256,(),True),"outline_unverified"),
 (lambda r: replace(outline(r),complete=False),"outline_unverified"),
 (lambda r: replace(outline(r),request_sha256="0"*64),"outline_unverified"),
 (lambda r: replace(outline(r),atoms=(s.Atom(r.start,r.end-2,REF,"asserted"),)),"outline_unverified"),
 (lambda r: s.Outline(r.sha256,(),True,True),"nonclaim_conflict"),
])
def test_outline_gaps_and_stale_binding(bad,status):
    assert run(outline_reviewer=bad).status==status

@pytest.mark.parametrize("callback,status",[
 (lambda r: s.Judgment("0"*64,"supported",True),"binding_unverified"),
 (lambda r: s.Judgment(r.sha256,"supported",False),"binding_unverified"),
 (lambda r: s.Judgment(r.sha256,"contradicted",True),"contradicted"),
 (lambda r: s.Judgment(r.sha256,"unclear",True),"meaning_unverified"),
])
def test_judgment_is_not_an_unbound_boolean(callback,status):
    assert run(judge=callback).status==status

def test_vanishing_or_wrong_source_and_open_quote():
    assert run(resolve_passage=lambda _:None).status=="source_unverified"
    assert run(resolve_passage=lambda _:replace(P,evidence=replace(P.evidence,reference="wrong"))).status=="source_unverified"
    assert run(text="« début de citation.").status=="scope_unresolved"
    assert run(outline_reviewer=None).status=="hooks_missing"

def test_grade_atom_is_explicit_and_attributed():
    t="Le hadith est jugé faible."
    assert run(text=t).status=="grade_outline_missing"
    def gr(r):return s.Outline(r.sha256,(s.Atom(r.start,r.end,REF,"reported","hadith_grade"),),True)
    assert run(text=t,outline_reviewer=gr).status=="grade_unverified"
    assert run(text=t,outline_reviewer=gr,judge=lambda r:s.Judgment(r.sha256,"supported",True,"verified","fixture-critic")).status=="review_complete"

def test_same_source_snapshot_for_all_claims():
    calls=[]
    def resolve(ref):
        calls.append(ref)
        return P
    assert run(resolve_passage=resolve).status=="review_complete"
    assert calls==[REF]

def test_no_automatic_publication_without_independent_propositions(monkeypatch):
    diagnostic=SimpleNamespace(status="unchanged",before=(FidelityState.CONFORME,))
    monkeypatch.setattr(pub.host_observation,"observe_turn",lambda *a,**k:SimpleNamespace(diagnostic=diagnostic))
    monkeypatch.setattr(pub.manhaj,"_publication_aligned",lambda *a:True)
    base=dict(manifest={},enabled=True,coverage_review=lambda *a:True,resolve_passage=resolver)
    decision=pub.decide_display(Q,TEXT,**base,require_proposition_review=True)
    assert decision.action=="withheld" and decision.review_status=="proposition_review_missing"
    decision=pub.decide_display(Q,TEXT,**base,require_proposition_review=True,
                                atomic_outline_reviewer=outline,atomic_judge=judge)
    assert decision.action=="kept"
    decision=pub.decide_display(Q,TEXT,**base,require_proposition_review=True,
                                atomic_outline_reviewer=outline,atomic_judge=lambda r:s.Judgment(r.sha256,"unclear",True))
    assert decision.action=="withheld"
    assert TEXT not in decision.text

def witness_judge(r):
    return s.Judgment(r.sha256,"supported",True,witnesses=(s.Witness(0,len(r.passage.text),r.passage.text),),inference="direct")

def test_strong_evidence_witness_exact_bound_passage():
    assert run(require_evidence_witness=True,judge=witness_judge).status=="review_complete"
    assert run(require_evidence_witness=True).status=="evidence_witness_unverified"
    assert run(require_evidence_witness=True,judge=lambda r:s.Judgment(r.sha256,"supported",True,witnesses=(s.Witness(0,3,"abc"),),inference="direct")).status=="evidence_witness_unverified"

@pytest.mark.parametrize("witness",[
 lambda r:(s.Witness(-1,8,r.passage.text[:8]),),
 lambda r:(s.Witness(0,len(r.passage.text)+1,r.passage.text),),
 lambda r:(s.Witness(0,4,r.passage.text[:4]),s.Witness(3,10,r.passage.text[3:10])),
 lambda r:(s.Witness(True,8,r.passage.text[1:8]),),
])
def test_incorrect_or_overlapping_evidence_witness_is_refused(witness):
    def j(r):return s.Judgment(r.sha256,"supported",True,witnesses=witness(r),inference="direct")
    assert run(require_evidence_witness=True,judge=j).status=="evidence_witness_unverified"

def test_derived_inference_needs_multiple_distinct_premises():
    def j(r):return s.Judgment(r.sha256,"supported",True,witnesses=(s.Witness(0,len(r.passage.text),r.passage.text),),inference="derived")
    assert run(require_evidence_witness=True,judge=j).status=="evidence_witness_unverified"
    def ok(r):
        p=r.passage.text
        return s.Judgment(r.sha256,"supported",True,witnesses=(s.Witness(0,9,p[:9]),s.Witness(12,len(p),p[12:])),inference="derived")
    assert run(require_evidence_witness=True,judge=ok).status=="review_complete"

def test_witness_must_match_original_not_mutated_callback_copy():
    def j(r):
        binding=r.sha256
        object.__setattr__(r.passage,"text","a forged passage")
        return s.Judgment(binding,"supported",True,witnesses=(s.Witness(0,16,"a forged passage"),),inference="direct")
    assert run(require_evidence_witness=True,judge=j).status=="evidence_witness_unverified"

def test_grade_authority_identified_in_source_or_metadata():
    t="Le hadith est jugé faible."
    def gr(r):return s.Outline(r.sha256,(s.Atom(r.start,r.end,REF,"reported","hadith_grade"),),True)
    def j(r,authority):
        return s.Judgment(r.sha256,"supported",True,"verified",authority,(s.Witness(0,len(r.passage.text),r.passage.text),),"grade")
    assert run(text=t,outline_reviewer=gr,judge=lambda r:j(r,"invented critic"),require_evidence_witness=True).status=="evidence_witness_unverified"
    # A critic named in metadata, but no grade in the witness, is insufficient.
    assert run(text=t,outline_reviewer=gr,judge=lambda r:j(r,"fixture"),require_evidence_witness=True).status=="evidence_witness_unverified"
    # Fixture-only matching grade. It does not attest a real narration.
    passage=replace(P,text="Critique fixture : ce récit est faible.")
    opts=dict(outline_reviewer=gr,judge=lambda r:j(r,"fixture"),require_evidence_witness=True,
              resolve_passage=lambda ref:passage if ref==REF else None)
    assert run(text=t,**opts).status=="review_complete"
    assert run(text="Le hadith est jugé authentique.",**opts).status=="evidence_witness_unverified"
    passage=replace(P,text="Critique fixture : ce récit est faible selon A et authentique selon B.")
    assert run(text=t,**opts).status=="evidence_witness_unverified"

def test_witness_gate_implies_atomic_gate_in_host(monkeypatch):
    diagnostic=SimpleNamespace(status="unchanged",before=(FidelityState.CONFORME,))
    monkeypatch.setattr(pub.host_observation,"observe_turn",lambda *a,**k:SimpleNamespace(diagnostic=diagnostic))
    monkeypatch.setattr(pub.manhaj,"_publication_aligned",lambda *a:True)
    base=dict(manifest={},enabled=True,coverage_review=lambda *a:True,resolve_passage=resolver,
              require_evidence_witness=True,atomic_outline_reviewer=outline)
    assert pub.decide_display(Q,TEXT,**base).action=="withheld"
    assert pub.decide_display(Q,TEXT,**base,atomic_judge=judge).action=="withheld"
    assert pub.decide_display(Q,TEXT,**base,atomic_judge=witness_judge).action=="kept"

@pytest.mark.parametrize("negated",[
    "Le récit est non authentique.",
    "The report is not authentic.",
    "هذا الحديث غير صحيح.",
    "لم يصح هذا الحديث.",
])
def test_grade_witness_negation_cannot_become_authentication(negated):
    t="Le hadith est jugé authentique."
    def gr(r):return s.Outline(r.sha256,(s.Atom(r.start,r.end,REF,"reported","hadith_grade"),),True)
    p=replace(P,text="fixture : "+negated)
    def j(r):
        return s.Judgment(r.sha256,"supported",True,"verified","fixture",(s.Witness(0,len(r.passage.text),r.passage.text),),"grade")
    assert run(text=t,outline_reviewer=gr,judge=j,require_evidence_witness=True,resolve_passage=lambda ref:p).status=="evidence_witness_unverified"
