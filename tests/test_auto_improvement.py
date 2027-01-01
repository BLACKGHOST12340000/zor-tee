import json
from copy import deepcopy
from types import SimpleNamespace
import pytest
from zor_tee import auto_improvement as a,reviewed_proof as g,independent_semantic as s,host_publication as pub
from zor_tee.source_fidelity import FidelityState as F
from test_dual_proof import build,CLAIMS
SECRET=b"test-only-secret-32-bytes-1234567"
Q="Vérifier.";BAD=CLAIMS[1];GOOD=CLAIMS[0]
@pytest.fixture
def env(tmp_path,monkeypatch):
    ps,c1,c2,v=build(tmp_path,10)
    p=ps["doc:part0"];d=g.DualProofCatalogue(c1,c2)
    # Native observation is isolated to force both model judges to err; real
    # host gate, independent semantic review, provenance and graph run.
    monkeypatch.setattr(pub.host_observation,"observe_turn",lambda *args,**kw:SimpleNamespace(diagnostic=SimpleNamespace(status="unchanged",before=(F.CONFORME,))))
    monkeypatch.setattr(pub.manhaj,"_publication_aligned",lambda *args:True)
    def o(r):return s.Outline(r.sha256,(s.Atom(r.start,r.end,p.evidence.reference,"asserted"),),True)
    def o2(r):return o(r)
    def judge(r):return s.Judgment(r.sha256,"supported",True,witnesses=(s.Witness(0,len(r.passage.text),r.passage.text),),inference="direct")
    def j2(r):return judge(r)
    from zor_tee.host_onboarding import SAMPLES
    review=dict(manifest=deepcopy(SAMPLES["declared_all"]),coverage_review=lambda *args:True,
                outline_reviewer=lambda _:pytest.fail("native observation isolated"),
                judge=lambda *_:pytest.fail("native observation isolated"),
                resolve_passage=ps.get,atomic_outline_reviewer=o,atomic_judge=judge,
                secondary_outline_reviewer=o2,secondary_judge=j2,source_verifier=v,proof_catalogue=d,require_reviewed_graph=True)
    store=a.RepairStore(tmp_path/"local",secret=SECRET,persist_text=True)
    return review,store
def run(env,draft=BAD,proposer=None,**kw):
    review,store=env
    return a.improve_display(Q,draft,review=review,context_sha256=kw.pop("context_sha256","a"*64),store=store,proposer=proposer,**kw)
def test_learn_revalidate_and_context(env):
    first=run(env,proposer=lambda _:GOOD)
    assert first.decision.action=="corrected" and first.decision.text==GOOD and first.learned
    second=run(env)
    assert second.status=="revalidated_cache" and second.decision.text==GOOD
    assert run(env,context_sha256="b"*64).decision.action=="withheld"
    assert run(env,GOOD,proposer=lambda _:pytest.fail("accepted draft must not be changed")).status=="unchanged"
def test_cache_quarantine(env):
    assert run(env,proposer=lambda _:GOOD).learned
    review,store=env
    review["coverage_review"]=lambda q,t:t!=GOOD
    r=run(env);assert r.status=="cache_quarantined" and r.decision.action=="withheld"
    review["coverage_review"]=lambda *args:True
    assert run(env,proposer=lambda _:GOOD).status=="recorded_not_repairable"
    assert any(x["quarantined"] for x in store.summary().values())
def test_no_unknown_mapping(env):
    r=run(env,proposer=lambda _:"Une autre conclusion est envisageable.")
    assert r.decision.action=="withheld" and not r.learned
def test_cycle(env):
    r=run(env,proposer=lambda _:BAD)
    assert r.status=="invalid_or_cycle" and r.attempts==1 and r.decision.action=="withheld"
def test_nonrepairable(env):
    r=run(env,draft="Autre proposition.",proposer=lambda _:pytest.fail("unknown mapping is not repairable"))
    assert r.status=="recorded_not_repairable"
def test_bad_flags(env):
    review,_=env;review["require_reviewed_graph"]=False
    assert run(env,proposer=lambda _:GOOD).decision.review_status=="repair_strict_graph_required"
def test_tampering(env):
    assert run(env,proposer=lambda _:GOOD).learned
    store=env[1];p=store._directory/"repairs.json";x=json.loads(p.read_text());next(iter(x["records"].values()))["replacement"]=BAD;p.write_text(json.dumps(x))
    assert run(env).decision.action=="withheld" and run(env).status=="error"
def test_proposer_failure(env):
    def fail(_):raise RuntimeError("private secret")
    r=run(env,proposer=fail)
    assert r.status=="error" and r.decision.text is None
def test_no_text_persistence(env,tmp_path):
    review,_=env;store=a.RepairStore(tmp_path/"metadata-only",secret=SECRET)
    assert run((review,store),proposer=lambda _:GOOD).decision.text==GOOD
    assert GOOD not in (store._directory/"repairs.json").read_text()
    assert run((review,store)).decision.action=="withheld"
def test_no_source_verifier_callback(env):
    review,_=env;review["source_verifier"]=lambda _:True
    assert run(env).decision.review_status=="repair_pinned_provenance_required"
def test_user_report_of_accepted_error(env):
    review,store=env
    assert run(env,GOOD).decision.action=="kept"
    a.report_error(Q,GOOD,review=review,context_sha256="a"*64,store=store)
    assert run(env,GOOD).decision.review_status=="repair_report_pending"
    assert run(env,GOOD,context_sha256="b"*64).decision.action=="kept"

def test_candidate_final_gate(env):
    r=run(env,proposer=lambda _:GOOD,candidate_accept=lambda _:False)
    assert r.decision.action=="withheld" and not r.learned

def test_real_native_observation_and_two_steps(tmp_path,monkeypatch):
    from zor_tee.claim_review import ClaimFinding,ClaimSpan
    from zor_tee.targeted_revision import ReviewedOutline
    from zor_tee.host_onboarding import SAMPLES
    ps,c1,c2,v=build(tmp_path,10);p=ps["doc:part0"];d=g.DualProofCatalogue(c1,c2)
    # Native observe_turn runs in full; only the doctrinal policy predicate
    # is isolated for the secular synthetic fixture.
    monkeypatch.setattr(pub.manhaj,"_publication_aligned",lambda *args:True)
    def native_outline(r):return ReviewedOutline(r,(ClaimSpan(0,len(r.answer),p.evidence.reference),),True)
    def native_judge(r,passage):return ClaimFinding(r,F.CONFORME if r.answer==GOOD else F.CONTRADICTOIRE,passage.evidence)
    def o(r):return s.Outline(r.sha256,(s.Atom(r.start,r.end,p.evidence.reference,"asserted"),),True)
    def o2(r):return o(r)
    def judge(r):return s.Judgment(r.sha256,"supported",True,witnesses=(s.Witness(0,len(r.passage.text),r.passage.text),),inference="direct")
    def j2(r):return judge(r)
    review=dict(manifest=SAMPLES["declared_all"],coverage_review=lambda *args:True,resolve_passage=ps.get,outline_reviewer=native_outline,judge=native_judge,atomic_outline_reviewer=o,atomic_judge=judge,
                secondary_outline_reviewer=o2,secondary_judge=j2,source_verifier=v,proof_catalogue=d,require_reviewed_graph=True)
    store=a.RepairStore(tmp_path/"local",secret=SECRET,persist_text=True)
    r=run((review,store),proposer=lambda r:"Une autre conclusion fausse." if r.attempt==1 else GOOD)
    assert r.decision.action=="corrected" and r.attempts==2 and r.learned
def test_report_during_proposal_vetoes_learning(env):
    review,store=env
    def propose(_):
        a.report_error(Q,BAD,review=review,context_sha256="a"*64,store=store)
        return GOOD
    r=run(env,proposer=propose)
    assert r.decision.action=="withheld" and not r.learned

def test_mizan_integration_report(env):
    from zor_tee import mizan as m
    from test_mizan import E,A
    review,store=env;review["language_review"]=lambda *args:True
    def generate(r):return m.Completion(BAD,12,"stop",r.request_id)
    opts=dict(count_tokens=lambda *_:500,generate=generate,review=review,improvement_store=store,repair_proposer=lambda _:GOOD,enabled=True)
    # The final native envelope may refuse this synthetic secular question.
    before=m.respond(E,A,Q,**opts)
    key=m.report_error(E,A,Q,BAD,count_tokens=opts["count_tokens"],review=review,improvement_store=store)
    assert store.summary()[key]["quarantined"] is True
    assert m.respond(E,A,Q,**opts).text is None

def test_reported_cached_replacement_cannot_reappear(env):
    review,store=env
    assert run(env,proposer=lambda _:GOOD).learned
    a.report_error(Q,GOOD,review=review,context_sha256="a"*64,store=store)
    assert run(env).decision.action=="withheld"
    assert run(env,proposer=lambda _:GOOD).decision.action=="withheld"

def test_reported_new_replacement_cannot_be_learned(env):
    review,store=env
    a.report_error(Q,GOOD,review=review,context_sha256="a"*64,store=store)
    assert run(env,proposer=lambda _:GOOD).decision.action=="withheld"

def test_report_during_final_validation_vetoes_candidate(env):
    review,store=env
    def accept(candidate):
        a.report_error(Q,candidate,review=review,context_sha256="a"*64,store=store)
        return True
    assert run(env,proposer=lambda _:GOOD,candidate_accept=accept).decision.action=="withheld"

def test_unknown_drafts_do_not_exhaust_repair_store(env,monkeypatch):
    review,store=env
    monkeypatch.setattr(a,"MAX_RECORDS",2)
    for i in range(6):
        assert run(env,draft=f"Proposition inconnue {i}.").decision.action=="withheld"
    assert store.summary()=={}
    assert run(env,proposer=lambda _:GOOD).decision.action=="corrected"

def test_report_quota_isolated_from_repair(env,monkeypatch):
    review,store=env
    monkeypatch.setattr(a,"MAX_RECORDS",2)
    monkeypatch.setattr(a,"MAX_QUARANTINES",2,raising=False)
    for i in range(2):
        a.report_error(Q,f"Signalement fictif {i}",review=review,context_sha256="a"*64,store=store)
    with pytest.raises(ValueError):
        a.report_error(Q,"Autre signalement",review=review,context_sha256="a"*64,store=store)
    assert run(env,proposer=lambda _:GOOD).decision.action=="corrected"
    assert sum(x["quarantined"] for x in store.summary().values())==2

def test_cache_eviction_preserves_quarantine(env,monkeypatch):
    review,store=env
    monkeypatch.setattr(a,"MAX_RECORDS",2)
    key=a.report_error(Q,GOOD,review=review,context_sha256="a"*64,store=store)
    for i in range(8):
        store.observe(f"{i:064x}")
    assert store.is_quarantined(key)
    assert len(store.summary())==3

def test_duplicate_report_does_not_consume_new_slot(env,monkeypatch):
    review,store=env
    monkeypatch.setattr(a,"MAX_RECORDS",2)
    monkeypatch.setattr(a,"MAX_QUARANTINES",1,raising=False)
    key=a.report_error(Q,GOOD,review=review,context_sha256="a"*64,store=store)
    assert a.report_error(Q,GOOD,review=review,context_sha256="a"*64,store=store)==key
    with pytest.raises(ValueError):a.report_error(Q,BAD,review=review,context_sha256="a"*64,store=store)
    assert store.is_quarantined(key)

def mark(env,draft=BAD,context="a"*64):
    review,store=env
    return a.report_error(Q,draft,review=review,context_sha256=context,store=store)

def test_confirmed_report_repair_learns_without_releasing_original(env):
    key=mark(env)
    first=run(env,proposer=lambda _:GOOD,candidate_accept=lambda _:True,repair_reported=True)
    assert first.decision.action=="corrected" and first.decision.text==GOOD and first.status=="reported_repaired"
    assert first.learned and env[1].is_quarantined(key)
    again=run(env,candidate_accept=lambda _:True,repair_reported=True)
    assert again.decision.text==GOOD and again.status=="reported_revalidated_cache"
    assert run(env).decision.action=="withheld"

def test_false_report_does_not_trigger_proposal(env):
    mark(env,GOOD)
    r=run(env,GOOD,proposer=lambda _:pytest.fail("false report"),candidate_accept=lambda _:True,repair_reported=True)
    assert r.decision.action=="withheld" and r.attempts==0 and not r.learned

def test_missing_mapping_report_does_not_trigger_proposal(env):
    draft="Proposition inconnue.";mark(env,draft)
    r=run(env,draft,proposer=lambda _:pytest.fail("unconfirmed report"),candidate_accept=lambda _:True,repair_reported=True)
    assert r.decision.action=="withheld" and r.attempts==0

def test_reported_fix_needs_final_gate(env):
    mark(env)
    assert run(env,proposer=lambda _:GOOD,repair_reported=True).decision.action=="withheld"
    assert run(env,proposer=lambda _:GOOD,repair_reported=True,candidate_accept=lambda _:False).decision.action=="withheld"

def test_reported_fix_candidate_quarantined(env):
    mark(env);mark(env,GOOD)
    r=run(env,proposer=lambda _:GOOD,candidate_accept=lambda _:True,repair_reported=True)
    assert r.decision.action=="withheld" and not r.learned

def test_reported_fix_veto_while_final_gate_runs(env):
    mark(env)
    def accept(candidate):mark(env,candidate);return True
    r=run(env,proposer=lambda _:GOOD,candidate_accept=accept,repair_reported=True)
    assert r.decision.action=="withheld" and not r.learned

def test_duplicate_report_vetoes_pending_resolution(env):
    mark(env)
    def accept(_):mark(env);return True
    r=run(env,proposer=lambda _:GOOD,candidate_accept=accept,repair_reported=True)
    assert r.decision.action=="withheld" and not r.learned

def test_reported_cached_fix_invalid_after_new_report(env):
    mark(env)
    assert run(env,proposer=lambda _:GOOD,candidate_accept=lambda _:True,repair_reported=True).learned
    mark(env)
    assert run(env,candidate_accept=lambda _:True,repair_reported=True).decision.action=="withheld"

def test_reported_fix_cache_not_used_after_provenance_change(env):
    mark(env)
    assert run(env,proposer=lambda _:GOOD,candidate_accept=lambda _:True,repair_reported=True).learned
    env[0]["coverage_review"]=lambda q,t:t!=GOOD
    assert run(env,candidate_accept=lambda _:True,repair_reported=True).decision.action=="withheld"

def test_reported_fix_metadata_only(env,tmp_path):
    review,_=env;store=a.RepairStore(tmp_path/"report-meta",secret=SECRET)
    env=(review,store);mark(env)
    r=run(env,proposer=lambda _:GOOD,candidate_accept=lambda _:True,repair_reported=True)
    assert r.decision.text==GOOD and not r.learned
    assert GOOD not in (store._directory/"repairs.json").read_text()
    assert run(env,candidate_accept=lambda _:True,repair_reported=True).decision.action=="withheld"

def test_remedy_byte_budget_preserves_quarantines(tmp_path,monkeypatch):
    monkeypatch.setattr(a,"MAX_REMEDY_BYTES",20)
    s=a.RepairStore(tmp_path,secret=SECRET,persist_text=True)
    s.fail("a"*64,quarantine=True);s.fail("b"*64,quarantine=True)
    assert s.record_remedy("a"*64,"c"*64,"1234567890",expected_failures=1) is True
    assert s.record_remedy("b"*64,"d"*64,"abcdefghij",expected_failures=1) is True
    assert s.report_snapshot("a"*64)==(1,None)
    assert s.report_snapshot("b"*64)==(1,"abcdefghij")
    assert s.is_quarantined("a"*64)
    assert s.record_remedy("b"*64,"d"*64,"x"*30,expected_failures=1) is False
    assert s.is_quarantined("b"*64)

def test_mizan_reported_flag_and_evolution_context(env,monkeypatch):
    from zor_tee import mizan as m
    from test_mizan import E,A
    review,store=env;review["language_review"]=lambda *args:True
    assert m.evolution_context(E,A,review)!=m.evolution_context(E,A,review,repair_reported=True)
    seen=[]
    def repair(*args,**kwargs):
        seen.append(kwargs["repair_reported"])
        return a.RepairOutcome(pub.DisplayDecision("withheld",None,"fixture"),"fixture")
    monkeypatch.setattr(a,"improve_display",repair)
    r=m.respond(E,A,Q,enabled=True,count_tokens=lambda *_:500,generate=lambda req:m.Completion(BAD,12,"stop",req.request_id),review=review,improvement_store=store,repair_reported=True)
    assert seen==[True] and r.action=="withheld"

@pytest.mark.parametrize("mode,expected",[
    ("common_mapping","proposition_reviewed_graph_premise_audit_disagreement"),
    ("common_rule","proposition_reviewed_graph_premise_audit_unreviewed"),
    ("review_unclear","proposition_reviewed_graph_premise_audit_unreviewed"),
])
def test_premise_audit_no_repair_on_unverified_premises(env,tmp_path,mode,expected):
    from test_dual_proof import premise_audit_fixture
    review,store=env
    ps,c1,c2,v,f,pin=premise_audit_fixture(tmp_path,mode)
    review["proof_catalogue"]=g.DualProofCatalogue(c1,c2,premise_audit=g.PinnedPremiseAudit(f,expected_sha256=pin))
    review["source_verifier"]=v;review["resolve_passage"]=ps.get
    out=run(env,proposer=lambda _:pytest.fail("unreviewed premise must not trigger repair"))
    assert out.decision.action=="withheld" and out.decision.review_status==expected and out.attempts==0 and not out.learned

def test_premise_audit_confirmed_error_repair(env,tmp_path):
    from test_dual_proof import premise_audit_fixture
    review,store=env
    ps,c1,c2,v,f,pin=premise_audit_fixture(tmp_path)
    review["proof_catalogue"]=g.DualProofCatalogue(c1,c2,premise_audit=g.PinnedPremiseAudit(f,expected_sha256=pin))
    review["source_verifier"]=v;review["resolve_passage"]=ps.get
    out=run(env,proposer=lambda _:GOOD)
    assert out.decision.action=="corrected" and out.decision.text==GOOD and out.learned
    assert run(env).status=="revalidated_cache"

@pytest.mark.parametrize("mode,expected",[("shared_wrong","corrected"),("gap","withheld"),("opaque","withheld"),("wrong_positive","withheld")])
def test_direct_source_repair_and_scope(env,tmp_path,mode,expected):
    from test_dual_proof import direct_source_fixture
    review,store=env
    ps,c1,c2,audit,v,pos,neg=direct_source_fixture(tmp_path,10,mode)
    ref="doc:source2" # the target rule is present, but its source alone lacks the root fact
    def o(r):return s.Outline(r.sha256,(s.Atom(r.start,r.end,ref,"asserted"),),True)
    def o2(r):return o(r)
    def j(r):return s.Judgment(r.sha256,"supported",True,witnesses=(s.Witness(0,len(r.passage.text),r.passage.text),),inference="direct")
    def j2(r):return j(r)
    review.update(proof_catalogue=g.DualProofCatalogue(c1,c2,premise_audit=audit,require_source_entailment=True),source_verifier=v,
                  resolve_passage=ps.get,atomic_outline_reviewer=o,secondary_outline_reviewer=o2,atomic_judge=j,secondary_judge=j2)
    if mode=="shared_wrong":
        out=run(env,draft=neg,proposer=lambda _:pos)
        assert out.decision.action==expected and out.decision.text==pos and out.learned
        assert run(env,draft=neg).status=="revalidated_cache"
    else:
        out=run(env,draft=pos,proposer=lambda _:pytest.fail("unresolved proof is not a content error"))
        assert out.decision.action==expected and out.attempts==0 and not out.learned
        assert out.decision.review_status=={"gap":"proposition_reviewed_graph_text_unclear","opaque":"proposition_reviewed_graph_text_unavailable","wrong_positive":"proposition_reviewed_graph_text_graph_disagreement"}[mode]


def test_recursive_and_parallel(env):
    from concurrent.futures import ThreadPoolExecutor
    def propose(_):
        assert run(env).status == "reentrant"
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(lambda _:run(env),range(100)))
        assert all(x.status=="busy" and x.decision.action=="withheld" for x in results)
        return GOOD
    assert run(env,proposer=propose).status=="repaired"
    assert run(env).status=="revalidated_cache"


def test_process_lock(env):
    import sys,subprocess
    code = """from zor_tee._local_storage import exclusive_lock
import sys
with exclusive_lock(sys.argv[1]):
 print('ready',flush=True)
 input()
"""
    with subprocess.Popen([sys.executable,"-c",code,str(env[1]._directory/"repair-run.lock")],
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as child:
        try:
            assert child.stdout.readline().strip()=="ready"
            assert run(env,proposer=lambda _:GOOD).status=="busy"
        finally:
            child.communicate("\n",timeout=10)
    assert run(env,proposer=lambda _:GOOD).status=="repaired"


def test_error_releases_repair(env):
    assert run(env,proposer=lambda _:1/0).status=="error"
    assert run(env,proposer=lambda _:GOOD).status=="repaired"


def test_budget_across_restarts(env):
    review, store = env
    calls=[]
    for i in range(5):
        new=a.RepairStore(store._directory, secret=SECRET)
        result=run((review,new),proposer=lambda _:calls.append(1) or BAD)
        assert result.decision.action=="withheld"
    assert len(calls)==3 and result.status=="budget_exhausted"
    assert run(env,context_sha256="c"*64,proposer=lambda _:GOOD).learned


def test_callback_failures_cost_budget(env):
    for _ in range(3):
        assert run(env,proposer=lambda _:1/0).status=="error"
    assert run(env,proposer=lambda _:pytest.fail("exhausted")).status=="budget_exhausted"


def test_budget_corrupt(env):
    (env[1]._directory/"repair-budget.json").write_text("{}")
    out=run(env,proposer=lambda _:pytest.fail("corrupt"))
    assert out.decision.action=="withheld" and out.status=="error"


def test_success_clears_budget(env):
    for _ in range(2):
        run(env,proposer=lambda _:BAD)
    assert run(env,proposer=lambda _:GOOD).learned
    assert json.loads((env[1]._directory/"repair-budget.json").read_text())["attempts"]=={}


def test_cosmetic_repeat(env):
    out=run(env,proposer=lambda req:" "+BAD+"\n")
    assert out.status=="invalid_or_cycle" and out.attempts==1


def test_manifest_drift_proposal(env):
    def proposal(req):
        env[0]["manifest"]["changed"]=True
        return GOOD
    out=run(env,proposer=proposal)
    assert out.decision.review_status=="context_drift" and not out.learned


def test_manifest_drift_accept(env):
    def accept(text):
        env[0]["manifest"]["changed"]=True
        return True
    out=run(env,proposer=lambda _:GOOD,candidate_accept=accept)
    assert out.decision.review_status=="context_drift" and not out.learned


def test_distinctions():
    assert a._cycle_key("é")==a._cycle_key("e\u0301")
    for x in ["oui", "non", "A dit oui", "A ne dit pas oui", "إن", "أن"]:
        assert a._cycle_key(x)!=a._cycle_key(x+" ?")
    assert a._cycle_key("إن")!=a._cycle_key("أن")
