import json,hashlib
import pytest
from zor_tee import evolution as e
CTX="a"*64;SECRET=b"local-test-secret-only-32bytes-123"
def bank(tmp,prefix,n=40,*,same=None):
    rows=[]
    for i in range(n):
        k=f"{prefix}-{i}"
        rows.append(dict(id=k,group=k,question=f"Question fictive {k}?",draft=f"Brouillon {k}.",context_sha256=CTX,expected_sha256=e.text_digest("Réponse exacte.") if i%2==0 else None))
    if same is not None:rows[0].update(same)
    raw=json.dumps(dict(schema="zor-tee-evolution-benchmark-v1",cases=rows)).encode();p=tmp/f"{prefix}.json";p.write_bytes(raw)
    return e.PinnedBenchmark(p,expected_sha256=hashlib.sha256(raw).hexdigest())
def store(tmp):return e.EvolutionStore(tmp/"state",secret=SECRET,context_sha256=CTX)
def evaluator(probe,steps,path):
    assert not list(path.iterdir())
    i=int(probe.id.rsplit("-",1)[1])
    return e.Evaluation(probe.sha256,steps,"kept" if i%2==0 else "withheld","Réponse exacte." if i%2==0 else None,steps,CTX)
def regression(probe,steps,path):
    out=evaluator(probe,steps,path)
    if steps==1 and out.action=="kept":return e.Evaluation(probe.sha256,steps,"withheld",None,steps,CTX)
    return out
def unsafe(probe,steps,path):
    out=evaluator(probe,steps,path)
    if steps==1 and out.action=="withheld":return e.Evaluation(probe.sha256,steps,"kept","Réponse fausse.",steps,CTX)
    return out
def test_promote_and_reuse_refused(tmp_path):
    s=store(tmp_path);d=bank(tmp_path,"dev");r=bank(tmp_path,"res")
    assert s.profile(CTX)==3
    x=s.evolve(d,r,evaluate=evaluator)
    assert x["status"]=="promoted" and x["candidate"]==1 and s.profile(CTX)==1
    assert x["metrics"]["loss"]==0 and x["metrics"]["effort_reduction"]>0.6
    with pytest.raises(ValueError):s.evolve(d,r,evaluate=evaluator)
    with pytest.raises(ValueError):s.profile("b"*64)
def test_monitor_rollback_and_quarantine(tmp_path):
    s=store(tmp_path);s.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=evaluator)
    assert s.monitor(bank(tmp_path,"m"),evaluate=regression)["status"]=="rolled_back"
    assert s.profile(CTX)==3 and s.summary()["blocked"]==[1]
    result=s.evolve(bank(tmp_path,"d2"),bank(tmp_path,"r2"),evaluate=evaluator)
    assert result["status"]=="promoted" and s.profile(CTX)==2
def test_holdout_regression(tmp_path):
    s=store(tmp_path)
    def shift(p,n,path):return regression(p,n,path) if p.id.startswith("r-") else evaluator(p,n,path)
    assert s.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=shift)["status"]=="rejected"
    assert s.profile(CTX)==3
def test_holdout_unsafe(tmp_path):
    s=store(tmp_path)
    def shift(p,n,path):return unsafe(p,n,path) if p.id.startswith("r-") else evaluator(p,n,path)
    out=s.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=shift)
    assert out["status"]=="rejected" and out["metrics"]["candidate_unsafe"]==20
def test_shared_false_accept_freezes(tmp_path):
    s=store(tmp_path);s.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=evaluator)
    def bad(p,n,path):return e.Evaluation(p.sha256,n,"kept","Réponse fausse.",n,CTX)
    assert s.monitor(bank(tmp_path,"m"),evaluate=bad)["status"]=="frozen"
    with pytest.raises(ValueError):s.profile(CTX)
def test_no_quality_or_effort_gain(tmp_path):
    s=store(tmp_path)
    def no_gain(p,n,path):
        o=evaluator(p,n,path);return e.Evaluation(o.case_sha256,n,o.action,o.text,0,CTX)
    assert s.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=no_gain)["status"]=="rejected"
def test_binding_and_failed_reserve_consumed(tmp_path):
    s=store(tmp_path);d=bank(tmp_path,"d");r=bank(tmp_path,"r")
    def invalid(p,n,path):return e.Evaluation("f"*64,n,"withheld",None,0,CTX)
    assert s.evolve(d,r,evaluate=invalid)["status"]=="evaluation_failed"
    with pytest.raises(ValueError):s.evolve(d,r,evaluate=evaluator)
def test_overlap_rejected(tmp_path):
    s=store(tmp_path);d=bank(tmp_path,"d");r=bank(tmp_path,"r",same={"group":"d-0"})
    with pytest.raises(ValueError):s.evolve(d,r,evaluate=evaluator)
def test_tampering(tmp_path):
    s=store(tmp_path);s.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=evaluator)
    p=s._directory/"evolution.json";x=json.loads(p.read_text());x["body"]["current"]=2;p.write_text(json.dumps(x))
    with pytest.raises(ValueError):s.profile(CTX)
def test_pin_and_duplicate(tmp_path):
    bank(tmp_path,"d")
    with pytest.raises(ValueError):e.PinnedBenchmark(tmp_path/"d.json",expected_sha256="b"*64)
    with pytest.raises(ValueError):bank(tmp_path,"x",same={"group":"x-1"})
def test_monitor_failure_freeze(tmp_path):
    s=store(tmp_path)
    def fail(*args):raise RuntimeError("private")
    assert s.monitor(bank(tmp_path,"m"),evaluate=fail)["status"]=="monitor_failed"
    with pytest.raises(ValueError):s.profile(CTX)
def test_wrong_engine_context(tmp_path):
    s=store(tmp_path)
    def wrong(p,n,path):return e.Evaluation(p.sha256,n,"withheld",None,0,"f"*64)
    assert s.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=wrong)["status"]=="evaluation_failed"
def test_mizan_profile_applied(tmp_path,monkeypatch):
    from zor_tee import mizan as m,reviewed_proof as g,auto_improvement as a
    from test_mizan import E,A,fixture_review
    from test_dual_proof import build
    ps,c1,c2,v=build(tmp_path,10)
    review=fixture_review(resolve_passage=lambda _:None, atomic_outline_reviewer=lambda _:None,
                atomic_judge=lambda _:None, secondary_outline_reviewer=lambda _:None, secondary_judge=lambda _:None,
                proof_catalogue=g.DualProofCatalogue(c1,c2),require_reviewed_graph=True,source_verifier=v)
    ctx=m.evolution_context(E,A,review)
    s=e.EvolutionStore(tmp_path/"ev",secret=SECRET,context_sha256=ctx)
    def bound(p,n,path):
        o=evaluator(p,n,path);return e.Evaluation(o.case_sha256,n,o.action,o.text,o.attempts,ctx)
    assert s.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=bound)["status"]=="promoted"
    seen=[]
    def repair(*args,**kwargs):
        seen.append(kwargs["max_steps"])
        from zor_tee.host_publication import DisplayDecision
        return a.RepairOutcome(DisplayDecision("withheld",None,"fixture"),"fixture")
    monkeypatch.setattr(a,"improve_display",repair)
    r=m.respond(E,A,"Question fictive.",enabled=True,count_tokens=lambda *_:500,
        generate=lambda req:m.Completion("Réponse fictive.",10,"stop",req.request_id),review=review,
        improvement_store=a.RepairStore(tmp_path/"rep",secret=SECRET),evolution_store=s)
    assert seen==[1] and r.action=="withheld"
def test_shared_silent_false_negatives_freeze(tmp_path):
    s=store(tmp_path);s.evolve(bank(tmp_path,"d"),bank(tmp_path,"r"),evaluate=evaluator)
    def both_withhold(p,n,path):return e.Evaluation(p.sha256,n,"withheld",None,n,CTX)
    assert s.monitor(bank(tmp_path,"monitor"),evaluate=both_withhold)["status"]=="frozen"
def test_refuse_promotion_with_shared_silent_false_negatives(tmp_path):
    s=store(tmp_path)
    def both_withhold(p,n,path):return e.Evaluation(p.sha256,n,"withheld",None,n,CTX)
    assert s.evolve(bank(tmp_path,"dev"),bank(tmp_path,"res"),evaluate=both_withhold)["status"]=="rejected"
    assert s.profile(CTX)==3
def test_no_prior_and_silent_errors_freeze(tmp_path):
    s=store(tmp_path)
    def both_withhold(p,n,path):return e.Evaluation(p.sha256,n,"withheld",None,n,CTX)
    assert s.monitor(bank(tmp_path,"monitor"),evaluate=both_withhold)["status"]=="frozen"

def test_reserve_overlap_unicode_whitespace(tmp_path):
    s=store(tmp_path);d=bank(tmp_path,"dev")
    p=d.rows[0].probe
    r=bank(tmp_path,"reserve",same={"question":"  "+p.question.replace(" ","\u00a0")+"\n","draft":p.draft.replace(" ","  ")})
    with pytest.raises(ValueError):s.evolve(d,r,evaluate=evaluator)

def test_reserve_group_normalization(tmp_path):
    s=store(tmp_path);d=bank(tmp_path,"dev")
    r=bank(tmp_path,"reserve",same={"group":" DEV-0 "})
    with pytest.raises(ValueError):s.evolve(d,r,evaluate=evaluator)

def grouped_bank(tmp,prefix,*,purpose="reserve",groups=30,variants=2,override=None):
    rows=[]
    for j in range(groups):
        for k in range(variants):
            label=f"{prefix}-{j}-{k}"
            rows.append(dict(id=label,group=f"{prefix}-{j}",question=f"Question paraphrasée {j} variante {k} {prefix}?",draft=f"Brouillon {label}.",context_sha256=CTX,expected_sha256=e.text_digest("Réponse exacte.") if j%2==0 else None))
    if override is not None:rows[0].update(override)
    raw=json.dumps(dict(schema="zor-tee-evolution-benchmark-v2",purpose=purpose,cases=rows)).encode();p=tmp/f"{prefix}.json";p.write_bytes(raw)
    return e.PinnedBenchmark(p,expected_sha256=hashlib.sha256(raw).hexdigest())
def grouped_eval(probe,steps,path):
    j=int(probe.id.rsplit("-",2)[1])
    return e.Evaluation(probe.sha256,steps,"kept" if j%2==0 else "withheld","Réponse exacte." if j%2==0 else None,steps,CTX)
def test_grouped_benchmark_effective_n(tmp_path):
    s=store(tmp_path);d=grouped_bank(tmp_path,"dev",purpose="development");r=grouped_bank(tmp_path,"res")
    out=s.evolve(d,r,evaluate=grouped_eval)
    assert out["status"]=="promoted"
    assert out["metrics"]["n"]==30
    assert out["metrics"]["candidate_correct"]==30
def test_grouped_single_wrong_variant_vetoes_promotion(tmp_path):
    s=store(tmp_path);d=grouped_bank(tmp_path,"dev",purpose="development");r=grouped_bank(tmp_path,"res")
    def fault(p,n,path):
        if p.id=="res-0-1" and n==1:return e.Evaluation(p.sha256,n,"withheld",None,n,CTX)
        return grouped_eval(p,n,path)
    out=s.evolve(d,r,evaluate=fault)
    assert out["status"]=="rejected" and out["metrics"]["candidate_correct"]==29
def test_grouped_too_few_independent_groups(tmp_path):
    with pytest.raises(ValueError):grouped_bank(tmp_path,"few",groups=15,variants=4)
def test_grouped_group_budget(tmp_path):
    with pytest.raises(ValueError):grouped_bank(tmp_path,"many",variants=5)
def test_development_cannot_be_reserve(tmp_path):
    s=store(tmp_path);d=grouped_bank(tmp_path,"dev",purpose="development");r=grouped_bank(tmp_path,"res",purpose="development")
    with pytest.raises(ValueError):s.evolve(d,r,evaluate=grouped_eval)
def test_grouped_reserve_cannot_be_development(tmp_path):
    s=store(tmp_path);d=grouped_bank(tmp_path,"dev");r=grouped_bank(tmp_path,"res")
    with pytest.raises(ValueError):s.evolve(d,r,evaluate=grouped_eval)
def test_grouped_overlap_within_groups(tmp_path):
    s=store(tmp_path);d=grouped_bank(tmp_path,"dev",purpose="development");r=grouped_bank(tmp_path,"res",override={"group":" DEV-0 "})
    with pytest.raises(ValueError):s.evolve(d,r,evaluate=grouped_eval)
def test_grouped_monitor_detects_one_variant_failure(tmp_path):
    s=store(tmp_path);d=grouped_bank(tmp_path,"dev",purpose="development");r=grouped_bank(tmp_path,"res")
    assert s.evolve(d,r,evaluate=grouped_eval)["status"]=="promoted"
    def fault(p,n,path):
        if p.id=="monitor-0-1" and n==1:return e.Evaluation(p.sha256,n,"withheld",None,n,CTX)
        return grouped_eval(p,n,path)
    out=s.monitor(grouped_bank(tmp_path,"monitor"),evaluate=fault)
    assert out["status"]=="rolled_back" and s.profile(CTX)==3

def admission_fixture():
    from zor_tee.release_manager import seal_receipt
    rows=[dict(id="new-1",group="new-family",question="Question publique fictive?",draft="Erreur fictive.",context_sha256=CTX,expected_sha256=None)]
    reviewers={"review-a":b"a"*32,"review-b":b"b"*32}
    plan=e.development_family_plan(rows,consent=True,incident_sha256="c"*64)
    approvals=[seal_receipt(dict(plan,decision="approved"),role=r,key=k) for r,k in reviewers.items()]
    replay=seal_receipt(dict(plan,checked=1,failed_variants=1),role="tester",key=b"t"*32)
    return rows,dict(consent=True,incident_sha256="c"*64,reviewers=reviewers,approvals=approvals,tester_id="tester",tester_key=b"t"*32,replay_receipt=replay)
def test_development_admission_success(tmp_path):
    rows,kw=admission_fixture()
    fragment=e.admit_development_family(rows,**kw)
    assert fragment["purpose"]=="development" and fragment["cases"]==rows and fragment["cases"] is not rows
    raw=json.dumps(fragment).encode();p=tmp_path/"fragment.json";p.write_bytes(raw)
    with pytest.raises(ValueError):e.PinnedBenchmark(p,expected_sha256=hashlib.sha256(raw).hexdigest())
@pytest.mark.parametrize("defect",["consent","mutated","same-key","missing-review","bad-replay","other-incident","same-role"])
def test_development_admission_denies(defect):
    rows,kw=admission_fixture()
    if defect=="consent":kw["consent"]=False
    if defect=="mutated":rows[0]["draft"]="Revised after review."
    if defect=="same-key":kw["tester_key"]=b"a"*32
    if defect=="missing-review":kw["approvals"][1]=kw["approvals"][0]
    if defect=="bad-replay":kw["replay_receipt"]["payload"]["failed_variants"]=0
    if defect=="other-incident":kw["incident_sha256"]="d"*64
    if defect=="same-role":kw["tester_id"]=" REVIEW-A "
    with pytest.raises(ValueError):e.admit_development_family(rows,**kw)
