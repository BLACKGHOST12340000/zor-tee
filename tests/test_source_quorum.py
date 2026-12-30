"""Authentic byte identity + independently configured review protocol.
Synthetic judges are not Islamic scholars or actual model inference.
"""
import hashlib,json
from dataclasses import replace
from pathlib import Path
import pytest
from zor_tee import local_quran as l, source_quorum as q, independent_semantic as s, host_observation as h, host_publication as pub
from zor_tee.source_fidelity import SourceEvidence, FidelityState

ROOT=Path(__file__).resolve().parents[1];TEXT=ROOT/"resources/tanzil/tanzil-uthmani-v1.1-original.txt"
POLICY="a"*64
REF="quran:112:1"
QUESTION="Quel passage est concerné ?"
ANSWER="Le passage mérite une vérification."
@pytest.fixture(scope="module")
def snap():return l.open_tanzil(TEXT)

def test_every_6236_verse_body_and_locator(snap):
    total=0
    for line in TEXT.read_text().splitlines():
        if not line or line.startswith("#"):continue
        ch,v,body=line.split("|",2)
        ref=f"quran:{ch}:{v}"
        passage=q.quran_passage(snap,ref)
        assert passage.text==body and passage.evidence.reference==ref and q.verify_quran(snap,passage)
        assert not q.verify_quran(snap,replace(passage,text=body+" "))
        assert not q.verify_quran(snap,replace(passage,evidence=replace(passage.evidence,locator=passage.evidence.locator+"0")))
        total+=1
    assert total==6236

@pytest.mark.parametrize("ref",["quran:112:1-4","quran:2:1-3","quran:114:1-6","quran:1:1-7"])
def test_exact_range(snap,ref):
    p=q.quran_passage(snap,ref)
    assert p and q.verify_quran(snap,p)
    assert not q.verify_quran(snap,replace(p,text="\n".join(reversed(p.text.split("\n")))))
@pytest.mark.parametrize("ref",["quran:112:1-5","quran:112:4-1","quran:112:1-1","quran:2:1-286","quran:112:01","quran:0:1","112:1","Quran:112:1","quran:112:1-٢"])
def test_no_guess_of_range_or_alias(snap,ref):
    assert q.quran_passage(snap,ref) is None

def test_true_coordinate_false_text_is_not_authenticated(snap):
    original=q.quran_passage(snap,REF);different=q.quran_passage(snap,"quran:112:2")
    forged=replace(original,text=different.text,evidence=replace(original.evidence,evidence_id=q.text_digest(different.text)))
    assert h._passage(forged,REF)  # old resolver assertion is structurally valid
    assert q.attest(forged,POLICY,quran_snapshot=snap)=="quran_source_mismatch"
    assert q.attest(original,POLICY)=="quran_snapshot_missing"

@pytest.mark.parametrize("change",[{"source_id":"fixture"},{"edition":"unverified translation"},{"locator":"https://tanzil.net/#112:2"},{"evidence_id":"x"},{"reference":"Quran:112:1"},{"reference":"112:1"}])
def test_quran_provenance_metadata_cannot_be_swapped(snap,change):
    p=q.quran_passage(snap,REF);p=replace(p,evidence=replace(p.evidence,**change))
    calls=[]
    def external(r):
        calls.append(r);return q.Attestation(r.sha256,"verified","b"*64)
    assert q.attest(p,POLICY,quran_snapshot=snap,source_verifier=external)=="quran_source_mismatch"
    assert not calls

def synthetic_passage():
    return h.Passage("Fixture documentaire neutre : objet A, valeur 19.",SourceEvidence("doc:fixture","catalogue-test","edition-test","page 1","id-19",True))

def catalogue(tmp_path,p):
    data=dict(schema="zor-tee-provenance-v1",records=[dict(reference=p.evidence.reference,source_id=p.evidence.source_id,
         edition=p.evidence.edition,locator=p.evidence.locator,text_sha256=q.text_digest(p.text),evidence_id=p.evidence.evidence_id)])
    path=tmp_path/"catalogue.json";raw=json.dumps(data,ensure_ascii=False).encode();path.write_bytes(raw)
    return q.PinnedCatalogue(path,expected_sha256=hashlib.sha256(raw).hexdigest()),path

def test_separate_catalogue_exact_bytes_and_metadata(tmp_path):
    p=synthetic_passage();verifier,path=catalogue(tmp_path,p)
    assert q.attest(p,POLICY,source_verifier=verifier)=="verified"
    assert q.attest(p,POLICY)=="source_verifier_missing"
    assert q.attest(replace(p,text=p.text.replace("19","91")),POLICY,source_verifier=verifier)=="provenance_mismatch"
    assert q.attest(replace(p,evidence=replace(p.evidence,edition="other")),POLICY,source_verifier=verifier)=="provenance_mismatch"
    path.write_bytes(b"{}")
    with pytest.raises(ValueError,match="digest mismatch"):
        q.PinnedCatalogue(path,expected_sha256=verifier.sha256)

@pytest.mark.parametrize("check",[
    lambda r:True,
    lambda r:q.Attestation("0"*64,"verified","b"*64),
    lambda r:q.Attestation(r.sha256,"verified","not-a-digest"),
    lambda r:q.Attestation(r.sha256,"unavailable","b"*64),
])
def test_unbound_provenance_refused(check):
    assert q.attest(synthetic_passage(),POLICY,source_verifier=check)!="verified"

def outline(r,ref=REF):return s.Outline(r.sha256,(s.Atom(r.start,r.end,ref,"asserted"),),True)
def secondary(r):return outline(r)
def witness(r):
    t=r.passage.text
    return s.Judgment(r.sha256,"supported",True,witnesses=(s.Witness(0,len(t),t),),inference="direct")
def second_witness(r):return witness(r)

def run(snap,**kw):
    opt=dict(policy_sha256=POLICY,outline_reviewer=outline,resolve_passage=lambda ref:q.quran_passage(snap,ref),judge=witness,
             require_independent_quorum=True,secondary_outline_reviewer=secondary,secondary_judge=second_witness,quran_snapshot=snap)
    opt.update(kw)
    return s.review(QUESTION,ANSWER,**opt)

def test_full_quorum_exact_quran_passage(snap):
    assert run(snap).status=="review_complete"
    assert run(snap,secondary_judge=None).status=="quorum_hooks_missing"
    assert run(snap,secondary_judge=witness).status=="hooks_not_separate"
    assert run(snap,quran_snapshot=None).status=="quran_snapshot_missing"

def test_scope_disagreement_and_omissions(snap):
    def split(r):
        mid=r.start+10
        return s.Outline(r.sha256,(s.Atom(r.start,mid,REF,"asserted"),s.Atom(mid,r.end,REF,"asserted")),True)
    def position(r):return s.Outline(r.sha256,(s.Atom(r.start,r.end,REF,"reported"),),True)
    for x in (split,position):
        assert run(snap,secondary_outline_reviewer=x).status=="outline_disagreement"

def test_alternative_valid_reference_must_pass_both_judges(snap):
    calls=[]
    def second(r):return outline(r,"quran:112:2")
    def j1(r):
        calls.append((1,r.atom.reference));return witness(r)
    def j2(r):
        calls.append((2,r.atom.reference));return witness(r)
    result=run(snap,secondary_outline_reviewer=second,judge=j1,secondary_judge=j2)
    assert result.status=="review_complete" and result.supported_atoms==2
    assert set(calls)=={(1,REF),(2,REF),(1,"quran:112:2"),(2,"quran:112:2")}

@pytest.mark.parametrize("state",["contradicted","unclear"])
def test_disagreeing_judge_withholds_without_dogmatic_claim(snap,state):
    assert run(snap,secondary_judge=lambda r:s.Judgment(r.sha256,state,True)).status=="judge_disagreement"
    assert run(snap,judge=lambda r:s.Judgment(r.sha256,state,True)).status=="quorum_not_supported"

def test_second_judge_must_bind_content_and_witness(snap):
    def j(r):return s.Judgment(r.sha256,"supported",True)
    assert run(snap,secondary_judge=j).status=="judge_disagreement"
    def j2(r):
        return s.Judgment(r.sha256,"supported",True,inference="direct",witnesses=(s.Witness(0,6,"wrong!"),))
    assert run(snap,secondary_judge=j2).status=="secondary_witness_unverified"

def test_two_agreeing_judges_cannot_override_forged_source(snap):
    p=q.quran_passage(snap,REF);bad=replace(p,text=p.text+" ")
    assert run(snap,resolve_passage=lambda _:bad).status=="quran_source_mismatch"

def test_source_snapshot_resolved_once_for_both_judges(snap):
    calls=[]
    def resolver(ref):calls.append(ref);return q.quran_passage(snap,ref)
    assert run(snap,resolve_passage=resolver).status=="review_complete"
    assert calls==[REF]

def test_bound_method_reuse_rejected(snap):
    class Service:
        def judge(self,r):return witness(r)
    t=Service()
    assert run(snap,judge=t.judge,secondary_judge=t.judge).status=="hooks_not_separate"

def test_host_quorum_implies_previous_gates(snap,monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(pub.host_observation,"observe_turn",lambda *a,**k:SimpleNamespace(diagnostic=SimpleNamespace(status="unchanged",before=(FidelityState.CONFORME,))))
    monkeypatch.setattr(pub.manhaj,"_publication_aligned",lambda *a:True)
    base=dict(manifest={},enabled=True,coverage_review=lambda *a:True,resolve_passage=lambda ref:q.quran_passage(snap,ref),
        require_independent_quorum=True,atomic_outline_reviewer=outline,atomic_judge=witness,
        secondary_outline_reviewer=secondary,quran_snapshot=snap)
    assert pub.decide_display(QUESTION,ANSWER,**base).action=="withheld"
    assert pub.decide_display(QUESTION,ANSWER,**base,secondary_judge=second_witness).action=="kept"
    rejected=pub.decide_display(QUESTION,ANSWER,**base,secondary_judge=lambda r:s.Judgment(r.sha256,"contradicted",True))
    assert rejected.action=="withheld" and rejected.review_status=="proposition_judge_disagreement" and ANSWER not in rejected.text

def grade_fixture(tmp_path):
    # Artificial text solely to test linkage; this is not a hadith or
    # religious authentication judgement.
    matn="Fixture narrative alpha."
    critic="Critique-test"
    degree="faible"
    text=matn+" "+critic+" : "+degree+"."
    p=h.Passage(text,SourceEvidence("critique:fixture-alpha","catalogue-test","edition-test","page 2","id-alpha",True))
    start=text.index(degree)
    binding=q.GradeBinding(0,len(matn),start,start+len(degree),q.text_digest(matn),critic,"weak")
    record=dict(reference=p.evidence.reference,source_id=p.evidence.source_id,edition=p.evidence.edition,
        locator=p.evidence.locator,text_sha256=q.text_digest(p.text),evidence_id=p.evidence.evidence_id,grade=q.asdict(binding))
    raw=json.dumps(dict(schema="zor-tee-provenance-v2",records=[record]),ensure_ascii=False).encode()
    path=tmp_path/"grade-catalogue.json";path.write_bytes(raw)
    return p,binding,q.PinnedCatalogue(path,expected_sha256=hashlib.sha256(raw).hexdigest())

def grade_run(tmp_path,*,identity=None,wrong_authority=False,omit_matn=False,answer="Le critique classe ce hadith faible.",verifier=True):
    p,binding,registry=grade_fixture(tmp_path)
    def primary(r):
        return s.Outline(r.sha256,(s.Atom(r.start,r.end,p.evidence.reference,"reported","hadith_grade",binding.matn_sha256 if identity is None else identity),),True)
    def secondary(r):return primary(r)
    def j(r):
        t=r.passage.text
        start=binding.grade_start if omit_matn else 0
        return s.Judgment(r.sha256,"supported",True,"verified","test" if wrong_authority else binding.critic,
            (s.Witness(start,len(t),t[start:]),),"grade")
    def j2(r):return j(r)
    return s.review(QUESTION,answer,policy_sha256=POLICY,outline_reviewer=primary,secondary_outline_reviewer=secondary,
        resolve_passage=lambda ref:p,judge=j,secondary_judge=j2,require_independent_quorum=True,
        source_verifier=registry if verifier else None)

def test_numberless_matn_grade_bound_to_pinned_record(tmp_path):
    assert grade_run(tmp_path).status=="review_complete"
    assert grade_run(tmp_path,identity="0"*64).status=="grade_matn_unverified"
    assert grade_run(tmp_path,identity="").status=="grade_matn_unverified"
    assert grade_run(tmp_path,answer="Le critique classe ce hadith authentique.").status=="evidence_witness_unverified"
    assert grade_run(tmp_path,verifier=False).status=="source_verifier_missing"

def test_grade_cannot_be_witnessed_on_unrelated_span_or_critic(tmp_path):
    assert grade_run(tmp_path,omit_matn=True).status in ("evidence_witness_unverified","grade_record_unverified")
    assert grade_run(tmp_path,wrong_authority=True).status in ("evidence_witness_unverified","grade_record_unverified")

def test_external_grade_record_binding_is_checked(tmp_path):
    p,binding,registry=grade_fixture(tmp_path)
    def bad(r):return q.Attestation(r.sha256,"verified","b"*64,replace(binding,matn_sha256="0"*64))
    assert q.attest(p,POLICY,source_verifier=bad)=="grade_provenance_mismatch"

def test_explicit_grade_without_matn_record_rejected(tmp_path):
    p=synthetic_passage();registry,_=catalogue(tmp_path,p)
    def g1(r):return s.Outline(r.sha256,(s.Atom(r.start,r.end,p.evidence.reference,"reported","hadith_grade","c"*64),),True)
    def g2(r):return g1(r)
    result=s.review(QUESTION,"Le hadith est faible.",policy_sha256=POLICY,outline_reviewer=g1,secondary_outline_reviewer=g2,
        resolve_passage=lambda ref:p,judge=witness,secondary_judge=second_witness,require_independent_quorum=True,source_verifier=registry)
    assert result.status=="grade_matn_unverified"

def test_grade_in_next_clause_does_not_become_generic_claim(snap):
    result=s.review(QUESTION,"Le récit est mentionné. Il est sahih.",policy_sha256=POLICY,outline_reviewer=outline,
          secondary_outline_reviewer=secondary,resolve_passage=lambda ref:q.quran_passage(snap,ref),
          judge=witness,secondary_judge=second_witness,require_independent_quorum=True,quran_snapshot=snap)
    assert result.status=="grade_outline_missing"
