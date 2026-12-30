import json,hashlib,pytest
from pathlib import Path
from zor_tee import reviewed_proof as g,source_quorum as q,host_observation as h,independent_semantic as s
from zor_tee.source_fidelity import SourceEvidence
from dataclasses import replace
CLAIMS=("La décision finale est acquise.","The final decision has not been reached.","القرار النهائي قد تحقق.")
def build(tmp,n=10,mode="ok"):
    # Independent authoring not claimed: two synthetic catalogues.
    # Split long chain across four documents, with exact source spans.
    records=[];passages={};count=4
    for part in range(count):
        ref=f"doc:part{part}";lines=[];nodes=[];pos=0
        for i in range(n+1):
            if i%count!=part:continue
            line=f"Étape {i} : le dossier initial satisfait le critère." if i==0 else f"Étape {i} : la réussite de la phase {i-1} entraîne celle de la phase {i}."
            if not (mode=="gap" and i==n//2):
                nodes.append(dict(premises=[] if i==0 else [f"case:r{i-1}"],conclusion=f"case:r{i}",start=pos,end=pos+len(line),span_sha256=g.text_hash(line)))
            lines.append(line);pos+=len(line)+1
        if mode=="conflict" and part==3:
            line="Le résultat final n'est pas acquis."
            nodes.append(dict(premises=[],conclusion=f"!case:r{n}",start=pos,end=pos+len(line),span_sha256=g.text_hash(line)));lines.append(line)
        body=" ".join(lines)
        base=dict(reference=ref,source_id=f"fixture-{part}",edition="fixture-v1",locator="page 1",evidence_id=f"id-{part}",text_sha256=g.text_hash(body))
        passages[ref]=h.Passage(body,SourceEvidence(ref,base["source_id"],base["edition"],base["locator"],base["evidence_id"],True))
        claims=[dict(text_sha256=g.text_hash(c),stance="asserted",literal=(f"!case:r{n}" if j==1 else f"case:r{n}")) for j,c in enumerate(CLAIMS)]
        if mode=="unmapped":claims=claims[:1]
        records.append(dict(**base,nodes=nodes,claims=claims))
    a=json.loads(json.dumps(records));b=json.loads(json.dumps(records))
    if mode in ("bad_mapping","shared_bad_mapping"):
        for r in a:r["claims"][1]["literal"]=f"case:r{n}"
        if mode=="shared_bad_mapping":
            for r in b:r["claims"][1]["literal"]=f"case:r{n}"
    if mode=="bad_rule":b[0]["nodes"][0]["conclusion"]="case:other"
    if mode=="scope_disagreement":b[0]["claims"][0]["stance"]="reported"
    def pin(name,records,indent):
        raw=json.dumps(dict(schema="zor-tee-reviewed-proof-v1",records=records),indent=indent).encode();p=tmp/name;p.write_bytes(raw)
        return g.PinnedProofCatalogue(p,expected_sha256=hashlib.sha256(raw).hexdigest())
    pa=pin("a.json",a,None);pb=pin("b.json",b,2)
    raw=json.dumps(dict(schema="zor-tee-provenance-v1",records=[{k:v for k,v in x.items() if k not in ("claims","nodes")} for x in records])).encode()
    p=tmp/"provenance.json";p.write_bytes(raw);v=q.PinnedCatalogue(p,expected_sha256=hashlib.sha256(raw).hexdigest())
    return passages,pa,pb,v
def run(tmp,n,mode,claim):
    ps,a,b,v=build(tmp,n,mode)
    d=g.DualProofCatalogue(a,b);p=ps["doc:part0"]
    def o(r):return s.Outline(r.sha256,(s.Atom(r.start,r.end,p.evidence.reference,"asserted"),),True)
    def o2(r):return o(r)
    def j(r):return s.Judgment(r.sha256,"supported",True,witnesses=(s.Witness(0,len(r.passage.text),r.passage.text),),inference="direct")
    def j2(r):return j(r)
    def resolve(ref):
        if mode=="missing_source" and ref=="doc:part2":return None
        if mode=="mutated_source" and ref=="doc:part2":return replace(ps[ref],text=ps[ref].text+" falsifié")
        return ps.get(ref)
    common=dict(policy_sha256="a"*64,outline_reviewer=o,resolve_passage=resolve,judge=j,secondary_outline_reviewer=o2,secondary_judge=j2,source_verifier=v)
    old=s.review("Vérifier.",claim,**common,require_independent_quorum=True)
    new=s.review("Vérifier.",claim,**common,proof_catalogue=d,require_reviewed_graph=True)
    return old.status,new.status
@pytest.mark.parametrize("n",[10,50,100,200])
def test_multisource(tmp_path,n):
    ps,a,b,v=build(tmp_path,n);d=g.DualProofCatalogue(a,b)
    out=d.compare_bundle(ps["doc:part0"],CLAIMS[0],"asserted",resolve_passage=ps.get,verify_passage=lambda p:q.attest_with_grade(p,"a"*64,source_verifier=v)[0]=="verified")
    assert out.status=="supported" and len(out.witnesses)==n+1 and len({w[0] for w in out.witnesses})==4
@pytest.mark.parametrize("mode,claim,expected",[
("ok",0,"review_complete"),("ok",1,"reviewed_graph_contradicted"),("gap",0,"reviewed_graph_unclear"),
("conflict",0,"reviewed_graph_conflict"),("unmapped",2,"reviewed_graph_unmapped"),
("bad_mapping",1,"reviewed_graph_catalogue_disagreement"),("shared_bad_mapping",1,"review_complete"),
("bad_rule",0,"reviewed_graph_catalogue_disagreement"),("scope_disagreement",0,"reviewed_graph_catalogue_disagreement"),
("missing_source",0,"reviewed_graph_bundle_source_unverified"),("mutated_source",0,"reviewed_graph_bundle_source_unverified")])
def test_gate(tmp_path,mode,claim,expected):
    assert run(tmp_path,50,mode,CLAIMS[claim])==("review_complete",expected)
def test_equal_pins(tmp_path):
    ps,a,b,v=build(tmp_path)
    with pytest.raises(ValueError):g.DualProofCatalogue(a,a)

def lineage_fixture(tmp,mode):
    ps,a,b,v=build(tmp,10)
    records=[];bindings={}
    for i,(ref,p) in enumerate(ps.items()):
        k=f"leaf{i}";bindings[ref]=k
        records.append(dict(id=k,digest=g.text_hash(p.text),parents=[],complete=True))
    if mode=="shared":
        records.append(dict(id="ancestor",digest="f"*64,parents=[],complete=True))
        for r in records[:4]:r["parents"]=["ancestor"]
    if mode=="missing":records[0]["parents"]=["unknown"]
    if mode=="cycle":records[0]["parents"]=["leaf1"];records[1]["parents"]=["leaf0"]
    if mode=="wrong":records[0]["digest"]="b"*64
    raw=json.dumps(dict(schema="zor-tee-lineage-v1",records=records,bindings=bindings)).encode()
    file=tmp/"lineage.json";file.write_bytes(raw)
    return ps,a,b,v,file,hashlib.sha256(raw).hexdigest()

@pytest.mark.parametrize("mode",["missing","cycle"])
def test_lineage_invalid_graph(tmp_path,mode):
    ps,a,b,v,p,pin=lineage_fixture(tmp_path,mode)
    with pytest.raises(ValueError):g.PinnedLineageCatalogue(p,expected_sha256=pin)

def test_lineage_wrong_binding(tmp_path):
    ps,a,b,v,p,pin=lineage_fixture(tmp_path,"wrong")
    with pytest.raises(ValueError):g.DualProofCatalogue(a,b,lineage=g.PinnedLineageCatalogue(p,expected_sha256=pin))

@pytest.mark.parametrize("mode",["distinct","shared"])
def test_multiple_sources_not_two_proofs(tmp_path,mode):
    ps,a,b,v,p,pin=lineage_fixture(tmp_path,mode)
    d=g.DualProofCatalogue(a,b,lineage=g.PinnedLineageCatalogue(p,expected_sha256=pin))
    r=d.compare_bundle(ps["doc:part0"],CLAIMS[0],"asserted",resolve_passage=ps.get,verify_passage=lambda _:True)
    assert r.status=="insufficient_independence"
    assert d.sha256!=g.DualProofCatalogue(a,b).sha256

@pytest.mark.parametrize("mode,expected",[("distinct","supported"),("shared","insufficient_independence")])
def test_two_complete_independent_paths(tmp_path,mode,expected):
    ps,a,b,v,p,pin=lineage_fixture(tmp_path,mode)
    # Construct two separate proof routes to the same target from actual,
    # different source bodies; these are synthetic curated mappings.
    records=json.loads((tmp_path/"a.json").read_text())["records"]
    for i,r in enumerate(records):
        r["nodes"]=[dict(r["nodes"][0],premises=[],conclusion="case:r10")] if i<2 else [dict(r["nodes"][0],premises=[],conclusion=f"case:unrelated{i}")]
    def make(name,indent):
        raw=json.dumps(dict(schema="zor-tee-reviewed-proof-v1",records=records),indent=indent).encode()
        f=tmp_path/name;f.write_bytes(raw);return g.PinnedProofCatalogue(f,expected_sha256=hashlib.sha256(raw).hexdigest())
    d=g.DualProofCatalogue(make("p1.json",1),make("p2.json",2),lineage=g.PinnedLineageCatalogue(p,expected_sha256=pin))
    r=d.compare_bundle(ps["doc:part0"],CLAIMS[0],"asserted",resolve_passage=ps.get,verify_passage=lambda _:True)
    assert r.status==expected
    if expected=="supported":assert {w[0] for w in r.witnesses}=={"doc:part0","doc:part1"}

def span_fixture(tmp,mode,negative=False):
    # Synthetic documentary witnesses, not religious claims.
    text="Le dossier contient une preuve complète et déterminante pour la décision finale."
    first=text
    second={
        "exact":text,
        "format":text.upper().replace(" "," \u00a0 ").replace("É","E"),
        "embedded":"Introduction distincte. "+text+" Conclusion indépendante du passage.",
        "distinct":"Les observations de la seconde archive établissent séparément le résultat.",
    }[mode]
    records=[];passages={};lineage=[];bindings={}
    for i,body in enumerate((first+" Annexe A.",second+" Annexe B.")):
        ref=f"doc:witness{i}";span=first if i==0 else second
        data=dict(reference=ref,source_id=f"archive-{i}",edition="v1",locator="p1",evidence_id=f"e-{i}",text_sha256=g.text_hash(body))
        passages[ref]=h.Passage(body,SourceEvidence(ref,data["source_id"],data["edition"],data["locator"],data["evidence_id"],True))
        literal="!case:target" if negative else "case:target"
        records.append(dict(data,nodes=[dict(premises=[],conclusion=literal,start=0,end=len(span),span_sha256=g.text_hash(span))],claims=[dict(text_sha256=g.text_hash(CLAIMS[0]),stance="asserted",literal="case:target")]))
        bindings[ref]=f"w{i}";lineage.append(dict(id=f"w{i}",digest=data["text_sha256"],parents=[],complete=True))
    def pin(name,obj,indent=0):
        raw=json.dumps(obj,ensure_ascii=False,indent=indent).encode();p=tmp/name;p.write_bytes(raw);return p,hashlib.sha256(raw).hexdigest()
    a,ha=pin("a.json",dict(schema="zor-tee-reviewed-proof-v1",records=records),1)
    b,hb=pin("b.json",dict(schema="zor-tee-reviewed-proof-v1",records=records),2)
    l,hl=pin("lineage.json",dict(schema="zor-tee-lineage-v1",records=lineage,bindings=bindings))
    d=g.DualProofCatalogue(g.PinnedProofCatalogue(a,expected_sha256=ha),g.PinnedProofCatalogue(b,expected_sha256=hb),lineage=g.PinnedLineageCatalogue(l,expected_sha256=hl))
    return d.compare_bundle(passages["doc:witness0"],CLAIMS[0],"asserted",resolve_passage=passages.get,verify_passage=lambda _:True)
@pytest.mark.parametrize("mode",["exact","format","embedded","distinct"])
@pytest.mark.parametrize("negative",[False,True])
def test_source_witness_independence(tmp_path,mode,negative):
    expected=("contradicted" if negative else "supported") if mode=="distinct" else "insufficient_independence"
    assert span_fixture(tmp_path,mode,negative).status==expected

def test_independence_irrelevant_branches_do_not_exhaust_goal_search():
    # 17 independent proofs of an unrelated atom would exceed the per-atom cap.
    class Lineage:
        def evidence(self,ref):return frozenset({("node",ref)})
    nodes=[g.Node((),"case:unrelated",0,1,"a"*64) for _ in range(17)]
    nodes += [g.Node((),"case:target",0,1,"b"*64),g.Node((),"case:target",0,1,"c"*64)]
    assert g._independent_witness(nodes,list(map(str,range(len(nodes)))),Lineage(),"case:target")==frozenset({17,18})

def premise_audit_fixture(tmp,mode="ok",n=10):
    ps,a,b,v=build(tmp,n)
    records=json.loads((tmp/"a.json").read_text())["records"]
    base=[json.loads(json.dumps(r)) for r in records]
    rows=[]
    for r in base:
        for node in r["nodes"]:
            rows.append(dict(rule_sha256=g.premise_rule_sha256(r["reference"],r["text_sha256"],g.Node(tuple(node["premises"]),node["conclusion"],node["start"],node["end"],node["span_sha256"])),state="approved"))
    claims=[dict(text_sha256=g.text_hash(c),stance="asserted",literal=f"!case:r{n}" if j==1 else f"case:r{n}") for j,c in enumerate(CLAIMS)]
    if mode=="common_mapping":
        for r in records:r["claims"][1]["literal"]=f"case:r{n}"
    if mode=="common_rule":
        # Both maps misread the final conditional as an unconditional fact.
        for r in records:
            for node in r["nodes"]:
                if node["conclusion"]==f"case:r{n}":node["premises"]=[]
    if mode=="review_rejected":rows[0]["state"]="rejected"
    if mode=="review_unclear":rows[0]["state"]="unclear"
    if mode=="missing_rule":rows.pop(0)
    if mode=="missing_claim":claims.pop(0)
    if mode=="unknown_claim":claims[0]["literal"]=None
    if mode=="duplicate_rule":rows.append(rows[0])
    if mode=="duplicate_claim":claims.append(claims[0])
    def pin(name,obj,indent=0):
        raw=json.dumps(obj,ensure_ascii=False,indent=indent).encode();p=tmp/name;p.write_bytes(raw);return p,hashlib.sha256(raw).hexdigest()
    f,ha=pin("c1.json",dict(schema="zor-tee-reviewed-proof-v1",records=records),1)
    j,hb=pin("c2.json",dict(schema="zor-tee-reviewed-proof-v1",records=records),2)
    a=g.PinnedProofCatalogue(f,expected_sha256=ha);b=g.PinnedProofCatalogue(j,expected_sha256=hb)
    audit,haudit=pin("premises.json",dict(schema="zor-tee-premise-audit-v1",context_sha256=g.text_hash("Vérifier."),claims=claims,rules=rows))
    return ps,a,b,v,audit,haudit

@pytest.mark.parametrize("mode,expected",[
    ("ok","supported"),("common_mapping","premise_audit_disagreement"),("common_rule","premise_audit_unreviewed"),
    ("review_rejected","premise_audit_disagreement"),("review_unclear","premise_audit_unreviewed"),
    ("missing_rule","premise_audit_unreviewed"),("missing_claim","premise_audit_unreviewed"),("unknown_claim","premise_audit_unreviewed")])
def test_third_premise_audit(tmp_path,mode,expected):
    ps,a,b,v,f,pin=premise_audit_fixture(tmp_path,mode,50)
    audit=g.PinnedPremiseAudit(f,expected_sha256=pin)
    d=g.DualProofCatalogue(a,b,premise_audit=audit)
    assert d.sha256!=g.DualProofCatalogue(a,b).sha256
    result=d.compare_bundle(ps["doc:part0"],CLAIMS[1 if mode=="common_mapping" else 0],"asserted",resolve_passage=ps.get,verify_passage=lambda _:True,context="Vérifier.")
    assert result.status==expected
@pytest.mark.parametrize("mode",["duplicate_rule","duplicate_claim"])
def test_third_premise_audit_duplicates(tmp_path,mode):
    ps,a,b,v,f,pin=premise_audit_fixture(tmp_path,mode)
    with pytest.raises(ValueError):g.PinnedPremiseAudit(f,expected_sha256=pin)
@pytest.mark.parametrize("context",[None,"Vérifier en 2025.","Vérifier la déclaration citée."])
def test_third_premise_audit_context_binding(tmp_path,context):
    ps,a,b,v,f,pin=premise_audit_fixture(tmp_path)
    d=g.DualProofCatalogue(a,b,premise_audit=g.PinnedPremiseAudit(f,expected_sha256=pin))
    r=d.compare_bundle(ps["doc:part0"],CLAIMS[0],"asserted",resolve_passage=ps.get,verify_passage=lambda _:True,context=context)
    assert r.status=="premise_audit_context_mismatch"

def test_third_premise_audit_negative(tmp_path):
    ps,a,b,v,f,pin=premise_audit_fixture(tmp_path)
    d=g.DualProofCatalogue(a,b,premise_audit=g.PinnedPremiseAudit(f,expected_sha256=pin))
    assert d.compare_bundle(ps["doc:part0"],CLAIMS[1],"asserted",resolve_passage=ps.get,verify_passage=lambda _:True,context="Vérifier.").status=="contradicted"

def direct_source_fixture(tmp,n=10,mode="shared_wrong"):
    # All catalogues can agree on the wrong mapping. Exact texts still state
    # a closed independently parseable implication chain.
    records=[];passages={};audit_rules=[]
    positive=f"File r{n} is approved.";negative=f"File r{n} is not approved."
    for part in range(4):
        ref=f"doc:source{part}";lines=[];nodes=[];pos=0
        for i in range(n+1):
            if i%4!=part:continue
            line="File r0 is approved." if i==0 else f"If r{i-1} is approved, then r{i} is approved."
            if mode=="gap" and i==n//2:line=f"File r{i} was scanned, but no approval status was given."
            if mode=="opaque" and i==n//2:line="An opaque unreviewed condition."
            node=dict(premises=[] if i==0 else [f"case:r{i-1}"],conclusion=f"case:r{i}",start=pos,end=pos+len(line),span_sha256=g.text_hash(line))
            nodes.append(node);lines.append(line);pos+=len(line)+1
        body=" ".join(lines);rec=dict(reference=ref,source_id=f"source-{part}",edition="v1",locator="p1",evidence_id=f"ev{part}",text_sha256=g.text_hash(body))
        passages[ref]=h.Passage(body,SourceEvidence(ref,rec["source_id"],rec["edition"],rec["locator"],rec["evidence_id"],True))
        claims=[dict(text_sha256=g.text_hash(positive),stance="asserted",literal=f"!case:r{n}" if mode=="wrong_positive" else f"case:r{n}"),dict(text_sha256=g.text_hash(negative),stance="asserted",literal=f"case:r{n}" if mode=="shared_wrong" else f"!case:r{n}")]
        records.append(dict(rec,nodes=nodes,claims=claims))
        audit_rules.extend(dict(rule_sha256=g.premise_rule_sha256(ref,rec["text_sha256"],g.Node(tuple(x["premises"]),x["conclusion"],x["start"],x["end"],x["span_sha256"])),state="approved") for x in nodes)
    def pin(name,obj,indent):
        raw=json.dumps(obj,indent=indent).encode();p=tmp/name;p.write_bytes(raw);return p,hashlib.sha256(raw).hexdigest()
    a,ha=pin("a.json",dict(schema="zor-tee-reviewed-proof-v1",records=records),1);b,hb=pin("b.json",dict(schema="zor-tee-reviewed-proof-v1",records=records),2)
    f,hf=pin("audit.json",dict(schema="zor-tee-premise-audit-v1",context_sha256=g.text_hash("Vérifier."),claims=claims,rules=audit_rules),1)
    v,hv=pin("provenance.json",dict(schema="zor-tee-provenance-v1",records=[{k:v for k,v in x.items() if k not in ("nodes","claims")} for x in records]),0)
    return passages,g.PinnedProofCatalogue(a,expected_sha256=ha),g.PinnedProofCatalogue(b,expected_sha256=hb),g.PinnedPremiseAudit(f,expected_sha256=hf),q.PinnedCatalogue(v,expected_sha256=hv),positive,negative

@pytest.mark.parametrize("depth",[10,50,100,200])
def test_direct_text_veto_three_shared_errors(tmp_path,depth):
    ps,a,b,third,v,pos,neg=direct_source_fixture(tmp_path,depth)
    d=g.DualProofCatalogue(a,b,premise_audit=third,require_source_entailment=True)
    opt=dict(resolve_passage=ps.get,verify_passage=lambda _:True,context="Vérifier.")
    assert d.compare_bundle(ps["doc:source0"],neg,"asserted",**opt).status=="text_contradicted"
    assert d.compare_bundle(ps["doc:source0"],pos,"asserted",**opt).status=="supported"

@pytest.mark.parametrize("mode,expected",[("gap","text_unclear"),("opaque","text_unavailable"),("wrong_positive","text_graph_disagreement")])
def test_direct_text_scope_and_missing_premises(tmp_path,mode,expected):
    ps,a,b,third,v,pos,neg=direct_source_fixture(tmp_path,50,mode)
    d=g.DualProofCatalogue(a,b,premise_audit=third,require_source_entailment=True)
    assert d.compare_bundle(ps["doc:source0"],pos,"asserted",resolve_passage=ps.get,verify_passage=lambda _:True,context="Vérifier.").status==expected
