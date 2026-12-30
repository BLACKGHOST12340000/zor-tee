import pytest,json
from pathlib import Path
from zor_tee import source_entailment as s
R=Path(__file__).resolve().parents[1]
@pytest.mark.parametrize("source,claim,expected",[
("Objet fictif 4 : valeur 104.","La valeur est 904.","contradicted"),
("Object A : value 15.","The value of object A is 15.","supported"),
("Object A : value 15.","The value of object B is 20.","not_applicable"),
("المستند ٣ : القيمة ٢٥.","القيمة ٢٥.","supported"),
("Box K: mass 1.25 kg.","The box K weighs 1250 grams.","supported"),
("Boîte K : masse 2,5 kg.","La masse de la boîte K dépasse 2501 grammes.","contradicted"),
("Box K: mass 2 kg.","The box K weighs more than 2000 grams.","contradicted"),
("Object A : value 15.","According to B, the value is 10.","not_applicable"),
("Object A : value 15.","The value is 10?","not_applicable"),
("Object A : value 15.","Example: the value is 10.","not_applicable"),
("Object A : value 15.","A different record. The value is 10.","not_applicable"),
("Object A : value 15. Object B : value 20.","The value is 10.","not_applicable"),
("Object A : value 15.","The value used to be 10.","not_applicable"),
("Object A : value 15 kg.","The value is 10.","not_applicable"),
("Object A : value 15.","The value is not 10.","not_applicable"),
])
def test_numeric(source,claim,expected):assert s.compare(source,claim).state==expected

@pytest.mark.parametrize("n",[10,25,50,75,120,240])
def test_natural_chain(n):
    clauses=["File R0 has approval status."]+[f"If R{i} is approved, then R{i+1} is approved." for i in range(n)]
    src=" ".join(clauses)
    pos=f"File R{n} is approved.";neg=f"File R{n} is not approved."
    r=s.compare(src,pos);assert r.state=="supported" and len(r.witnesses)==n+1
    assert s.compare(src,neg).state=="contradicted"
    del clauses[n//2];r=s.compare(" ".join(clauses),pos);assert r.state=="unclear"
    assert s.compare(src+" The following exception changes the rule.",pos).state=="not_applicable"
def test_chain_no_reverse():
    assert s.compare("File R1 has approval status. If R0 is approved, then R1 is approved.","File R0 is approved.").state=="unclear"
def test_chain_no_rule_no_conclusion():
    assert s.compare("File R1 has approval status.","File R1 is not approved.").state=="not_applicable"
def test_frozen_chain_bank():
    labels={x["id"]:x["expected"] for x in map(json.loads,(R/"research_context_v5/chain-labels.jsonl").open())}
    for x in map(json.loads,(R/"research_context_v5/chain-blind.jsonl").open()):
        assert s.compare(x["source"],x["proposition"]).state==labels[x["id"]]
def test_actual_common_error_after_attestation(tmp_path):
    from zor_tee import independent_semantic as a, source_quorum as q, host_observation as h
    from zor_tee.source_fidelity import SourceEvidence
    import hashlib
    ref="doc:fixture";p=h.Passage("Object A : value 15.",SourceEvidence(ref,"fixture","fixture-v1","page 1","id",True))
    rec=dict(reference=ref,source_id="fixture",edition="fixture-v1",locator="page 1",text_sha256=q.text_digest(p.text),evidence_id="id")
    raw=json.dumps(dict(schema="zor-tee-provenance-v1",records=[rec])).encode();f=tmp_path/"catalogue.json";f.write_bytes(raw)
    reg=q.PinnedCatalogue(f,expected_sha256=hashlib.sha256(raw).hexdigest())
    calls=[]
    def o(r):return a.Outline(r.sha256,(a.Atom(r.start,r.end,ref,"asserted"),),True)
    def o2(r):return o(r)
    def j(r):
        calls.append(1);t=r.passage.text
        return a.Judgment(r.sha256,"supported",True,witnesses=(a.Witness(0,len(t),t),),inference="direct")
    def j2(r):return j(r)
    opts=dict(policy_sha256="a"*64,outline_reviewer=o,resolve_passage=lambda r:p,judge=j,require_independent_quorum=True,secondary_outline_reviewer=o2,secondary_judge=j2,source_verifier=reg)
    assert a.review("Verify.","The value is 15.",**opts).status=="review_complete"
    assert a.review("Verify.","The value is 16.",**opts).status=="independent_source_contradicted"
    assert len(calls)==4
    def wrong_scope(r):return a.Outline(r.sha256,(a.Atom(r.start,r.end,ref,"reported"),),True)
    def wrong_scope2(r):return wrong_scope(r)
    opts.update(outline_reviewer=wrong_scope,secondary_outline_reviewer=wrong_scope2)
    assert a.review("Verify.","  The value is 16.  ",**opts).status=="independent_source_contradicted"

@pytest.mark.parametrize("qualifier",["Chain is weak","chaîne faible","très faible","إسناده ضعيف","ضعيف جدا","weak through many routes","weak for the remainder","ضعيف بمجموع طرقه"])
def test_qualified_grade_cannot_be_collapsed(qualifier):
    from zor_tee import independent_semantic as a,source_quorum as q,host_observation as h
    from zor_tee.source_fidelity import SourceEvidence
    matn="Fixture narrative.";text=matn+" Critique-test : "+qualifier+"."
    p=h.Passage(text,SourceEvidence("doc:x","fixture","fixture","page 1","id",True))
    grade=next(x for x in ("weak","faible","ضعيف") if x in qualifier)
    g0=text.index(grade);rec=q.GradeBinding(0,len(matn),g0,g0+len(grade),q.text_digest(matn),"Critique-test","weak")
    claim="Le critique classe ce hadith faible.";u=a.UnitRequest("Vérifier.",claim,0,len(claim),"a"*64)
    req=a.EvidenceRequest(u,a.Atom(0,len(claim),"doc:x","reported","hadith_grade",rec.matn_sha256),p)
    j=a.Judgment(req.sha256,"supported",True,"verified","Critique-test",(a.Witness(0,len(text),text),),"grade")
    assert q.valid_grade_binding(rec,p)
    assert not a._grade_record_support(j,req,rec)

@pytest.mark.parametrize("n",[10,50,100,200])
def test_multisource_chain_signed(n):
    sources=["File R0 is approved."]+[f"If R{i} is approved, then R{i+1} is approved." for i in range(n)]
    bundles=[" ".join(sources[i::4]) for i in range(4)]
    assert s.compare_sources(bundles,f"File R{n} is approved.").state=="supported"
    assert s.compare_sources(bundles,f"File R{n} is not approved.").state=="contradicted"
    sources.pop(n//2)
    assert s.compare_sources([" ".join(sources[i::4]) for i in range(4)],f"File R{n} is approved.").state=="unclear"

@pytest.mark.parametrize("language,source,claim,expected",[
    ("fr",["Le dossier r0 est valide.","Si r0 est valide, alors r1 est valide."],"Le dossier r1 est valide.","supported"),
    ("ar",["الملف r0 معتمد.","يكفي اعتماد الملف r0 لكي يعتمد الملف r1."],"الملف r1 ليس معتمدا.","contradicted"),
    ("en",["File r0 is not approved.","If r0 is not approved, then r1 is approved."],"File r1 is approved.","supported"),
    ("en",["File r0 is approved.","If r0 is approved, then r1 is not approved."],"File r1 is approved.","contradicted"),
    ("en",["File r1 is approved.","If r0 is approved, then r1 is approved."],"File r0 is approved.","unclear"),
    ("en",["File r0 is approved.","File r0 is not approved."],"File r0 is approved.","conflict"),
    ("en",["File r0 is approved.","If r0 is approved, then r1 is approved.","Except in special cases."],"File r1 is approved.","not_applicable"),
    ("en",["File r0 is approved."],"According to somebody, file r0 is approved.","not_applicable"),
])
def test_multisource_signed_context(language,source,claim,expected):
    assert s.compare_sources(source,claim).state==expected

def test_multisource_date_scope():
    source=["In register A on 2025-01-01: file r0 is approved.",
            "In register A on 2025-01-01: if r0 is approved, then r1 is approved.",
            "In register A on 2025-02-01: file r1 is not approved.",
            "In register B on 2025-01-01: file r1 is not approved."]
    assert s.compare_sources(source,"In register A on 2025-01-01: file r1 is approved.").state=="supported"
    assert s.compare_sources(source,"In register A on 2025-02-01: file r1 is approved.").state=="contradicted"
    assert s.compare_sources(source,"In register B on 2025-01-01: file r1 is approved.").state=="contradicted"
    assert s.compare_sources(source,"In register A on 2025-03-01: file r1 is approved.").state=="unclear"
    assert s.compare_sources(source,"File r1 is approved.").state=="unclear"
def test_multisource_invalid_date():
    assert s.compare_sources(["In register A on 2025-02-30: file r0 is approved."],"File r0 is approved.").state=="not_applicable"
