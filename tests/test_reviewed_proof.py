from pathlib import Path
from dataclasses import replace
import hashlib,json,pytest
from zor_tee import reviewed_proof as g,source_quorum as q,host_observation as h,independent_semantic as s
from zor_tee.source_fidelity import SourceEvidence

def fixture(tmp_path,n=3,missing=False,conflict=False,mutate=None):
    # Fictional source sentences deliberately outside automatic grammar.
    lines=["Le dossier d'origine satisfait les critères initiaux."]+[f"Transition documentaire numéro {i}: la validation amont suffit à la validation aval." for i in range(n)]
    if conflict:lines.append("Le dossier aval n'a pas satisfait les critères.")
    body=" ".join(lines)
    ref="doc:reviewed-graph";p=h.Passage(body,SourceEvidence(ref,"fixture","fixture-v1","page 1","fixture-id",True))
    base=dict(reference=ref,source_id="fixture",edition="fixture-v1",locator="page 1",evidence_id="fixture-id",text_sha256=g.text_hash(body))
    facts=[];pos=0
    for i,line in enumerate(lines):
        if i==0:pre=[];target="case:r0"
        elif conflict and i==len(lines)-1:pre=[];target=f"!case:r{n}"
        else:pre=[f"case:r{i-1}"];target=f"case:r{i}"
        if not (missing and i==n//2+1):
            facts.append(dict(premises=pre,conclusion=target,start=pos,end=pos+len(line),span_sha256=g.text_hash(line)))
        pos+=len(line)+1
    claims={"Le dossier final satisfait le critère.":f"case:r{n}","Final clearance has not been obtained.":f"!case:r{n}","الملف النهائي يستوفي الشرط.":f"case:r{n}","Un autre dossier est conforme.":"other:r0"}
    record=dict(**base,nodes=facts,claims=[dict(text_sha256=g.text_hash(k),stance="asserted",literal=v) for k,v in claims.items()])
    if mutate:mutate(record)
    raw=json.dumps(dict(schema="zor-tee-reviewed-proof-v1",records=[record]),ensure_ascii=False).encode();path=tmp_path/"proof.json";path.write_bytes(raw)
    proof=g.PinnedProofCatalogue(path,expected_sha256=hashlib.sha256(raw).hexdigest())
    raw=json.dumps(dict(schema="zor-tee-provenance-v1",records=[base])).encode();path=tmp_path/"source.json";path.write_bytes(raw)
    provenance=q.PinnedCatalogue(path,expected_sha256=hashlib.sha256(raw).hexdigest())
    return p,proof,provenance
@pytest.mark.parametrize("n",[1,10,50,100])
def test_exact_mapping_and_proof(tmp_path,n):
    p,c,_=fixture(tmp_path,n)
    r=c.compare(p,"Le dossier final satisfait le critère.","asserted")
    assert r.status=="supported" and len(r.witnesses)==n+1
    assert c.compare(p,"Final clearance has not been obtained.","asserted").status=="contradicted"
    assert c.compare(p,"الملف النهائي يستوفي الشرط.","asserted").status=="supported"
    assert c.compare(p,"Un autre dossier est conforme.","asserted").status=="unclear"
    assert c.compare(p,"Le dossier final répond au critère.","asserted").status=="unmapped"
    assert c.compare(p,"Le dossier final satisfait le critère.","reported").status=="unmapped"
@pytest.mark.parametrize("missing,conflict,expected",[(True,False,"unclear"),(False,True,"conflict")])
def test_gap_and_conflict(tmp_path,missing,conflict,expected):
    p,c,_=fixture(tmp_path,15,missing,conflict)
    assert c.compare(p,"Le dossier final satisfait le critère.","asserted").status==expected
def test_ref_digest_and_spans(tmp_path):
    p,c,_=fixture(tmp_path)
    assert c.compare(replace(p,text=p.text+" "),"Le dossier final satisfait le critère.","asserted").status=="invalid"
    assert c.compare(replace(p,evidence=replace(p.evidence,locator="page 2")),"Le dossier final satisfait le critère.","asserted").status=="invalid"
    assert c.compare(replace(p,evidence=replace(p.evidence,reference="doc:other")),"Le dossier final satisfait le critère.","asserted").status=="unmapped"
    p,c,_=fixture(tmp_path,mutate=lambda x:x["nodes"][0].update(span_sha256="a"*64))
    assert c.compare(p,"Le dossier final satisfait le critère.","asserted").status=="invalid"
def test_wrong_catalogue_hash(tmp_path):
    p,c,_=fixture(tmp_path)
    with pytest.raises(ValueError):g.PinnedProofCatalogue(tmp_path/"proof.json",expected_sha256="0"*64)

def test_actual_gate(tmp_path):
    p,c,v=fixture(tmp_path,10)
    def o(r):return s.Outline(r.sha256,(s.Atom(r.start,r.end,p.evidence.reference,"asserted"),),True)
    def o2(r):return o(r)
    def j(r):
        text=r.passage.text
        return s.Judgment(r.sha256,"supported",True,witnesses=(s.Witness(0,len(text),text),),inference="direct")
    def j2(r):return j(r)
    common=dict(policy_sha256="a"*64,outline_reviewer=o,resolve_passage=lambda _:p,judge=j,secondary_outline_reviewer=o2,secondary_judge=j2,source_verifier=v)
    def run(text,**kwargs):return s.review("Vérifier.",text,**common,**kwargs)
    assert run("Final clearance has not been obtained.",require_independent_quorum=True).status=="review_complete"
    assert run("Final clearance has not been obtained.",proof_catalogue=c,require_reviewed_graph=True).status=="reviewed_graph_contradicted"
    assert run("Le dossier final satisfait le critère.",proof_catalogue=c,require_reviewed_graph=True).status=="review_complete"
    assert run("Le dossier final répond au critère.",proof_catalogue=c,require_reviewed_graph=True).status=="reviewed_graph_unmapped"
    assert run("Le dossier final satisfait le critère.",require_reviewed_graph=True).status=="graph_catalogue_missing"
    assert run("Le dossier final satisfait le critère.",proof_catalogue=c).status=="graph_config_invalid"
    assert run("Le dossier final répond au critère.",proof_catalogue=c,require_independent_quorum=True).status=="review_complete"

def test_host_web_forwarding(monkeypatch):
    from zor_tee import host_publication as pub
    captured={}
    def fake(*args,**kwargs):
        captured.update(kwargs)
        return pub.DisplayDecision("withheld",None,"fixture")
    monkeypatch.setattr(pub,"decide_display",fake)
    pub.decide_web_display("Q","A",enabled=True,manifest={},coverage_review=lambda *_:True,resolve_web_passage=lambda *_:None,require_reviewed_graph=True,proof_catalogue="fixture")
    assert captured["require_reviewed_graph"] is True and captured["proof_catalogue"]=="fixture"
