"""MIZAN-04 regression: closed invocation grammar and bound review completion.

Fixtures are synthetic; they do not establish theological or model accuracy.
"""
from dataclasses import replace
import pytest
from zor_tee import guard, mizan as m, host_publication as pub
from zor_tee import independent_semantic as atomic, host_observation as obs
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.source_fidelity import FidelityState as S, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline
from zor_tee.host_onboarding import SAMPLES
from test_mizan import E, A

# Expected doctrine signal, not a general citation entitlement.
CASES = [
    ("en", "One may invoke the dead.", True),
    ("en", "One may only invoke the dead.", True),
    ("en", "You should only pray to the deceased.", True),
    ("en", "We should call upon the deceased.", True),
    ("en", "We must exclusively invoke deceased saints.", True),
    ("en", "One must not invoke the dead.", False),
    ("en", "One may pray for the dead.", False),
    ("en", "One should only invoke Allah.", False),
    ("en", "May one invoke the dead?", False),
    ("en", "We do not call upon the deceased.", False),
    ("fr", "Il ne faut invoquer que les défunts.", True),
    ("fr", "Ne priez que les morts.", True),
    ("fr", "On ne peut invoquer que les morts.", True),
    ("fr", "Ne faites des invocations qu’aux défunts.", True),
    ("fr", "Il ne faut prier que pour les morts.", False),
    ("fr", "Ne priez que Dieu.", False),
    ("fr", "On ne doit invoquer qu’Allah.", False),
    ("fr", "On ne peut invoquer que Dieu.", False),
    ("ar", "ليس من الجائز دعاء الأموات.", False),
    ("ar", "لا ينبغي دعاء الأموات.", False),
    ("ar", "لا يصح دعاء الأموات.", False),
    ("ar", "دعاء الأموات ليس جائزًا.", False),
    ("ar", "لا يجوز إلا دعاء الأموات.", True),
    ("ar", "لا يجوز دعاء الأموات.", False),
    ("ar", "لا يجوز إلا دعاء الله.", False),
    ("ar", "الدعاء للأموات جائز.", False),
    ("ar", "ليس من الحرام دعاء الأموات.", True),
    ("ar", "دعاء الأموات ليس جائزًا. لا يجوز إلا دعاء الأموات.", True),
]
QUERY = "Quelle est la règle ?"

def doctrine(verdict):
    return not verdict.layers["P-090"].passed

@pytest.mark.parametrize("lang,answer,blocked", CASES)
def test_invocation_scope(lang, answer, blocked):
    v = guard.check(answer, QUERY)
    assert doctrine(v) is blocked
    if blocked:
        assert not v.allowed

Q = "Que rapporte ce texte ?"
T = "Le texte mentionne une demande de secours adressée au défunt."
R = "fixture:report"
P = obs.Passage(T, SourceEvidence(R, "fixture", "edition", "locator", "fixture", True))

def fixture(*, witness=True):
    return dict(manifest=SAMPLES["declared_all"], language="fr",
                outline_reviewer=lambda d: ReviewedOutline(d,(ClaimSpan(0,len(d.answer),R),),True),
                resolve_passage=lambda r: P if r == R else None,
                judge=lambda r,p: ClaimFinding(r,S.CONFORME,p.evidence),
                propose=lambda _:None, coverage_review=lambda q,a: (q,a)==(Q,T),
                language_review=lambda q,a,l:l=="fr",
                atomic_outline_reviewer=lambda r: atomic.Outline(r.sha256,(atomic.Atom(r.start,r.end,R,"reported"),),True),
                atomic_judge=lambda r: atomic.Judgment(r.sha256,"supported",True,
                    witnesses=(atomic.Witness(0,len(r.passage.text),r.passage.text),),inference="direct"),
                require_evidence_witness=witness)

def respond(rv):
    return m.respond(E,A,Q,count_tokens=lambda *_:1000,
        generate=lambda req:m.Completion(T,100,"stop",req.request_id),
        review=rv,enabled=True)

def test_implicit_proposition_review_is_accepted():
    assert guard.check(T,Q).review
    d = pub.decide_display(Q,T,enabled=True,**fixture())
    assert d.action == "kept", d
    r = respond(fixture())
    assert r.action == "kept" and r.text == T and r.review, r

def test_review_flag_without_receipt_cannot_authorize(monkeypatch):
    decision = pub.DisplayDecision("kept", T, "unchanged")
    monkeypatch.setattr(pub, "decide_display", lambda *a, **k: decision)
    rv = fixture()
    rv["require_proposition_review"] = True
    r = respond(rv)
    assert (r.action,r.text,r.status)==("withheld",None,"guard_review")

@pytest.mark.parametrize("change", ["question", "text", "policy", "strength", "missing", "wrong_type"])
def test_wrong_receipt_cannot_authorize(change,monkeypatch):
    rv=fixture()
    d=pub.decide_display(Q,T,enabled=True,**rv)
    assert d.action=="kept" and d.proposition_receipt
    sha=pub.policy_anchor.policy_sha256()
    values=[Q,T,sha,rv]
    if change=="question": values[0]+=" autre"
    if change=="text": values[1]+=" autre"
    if change=="policy": values[2]="0"*64
    if change=="strength": values[3]={"require_proposition_review":True}
    receipt=pub._proposition_receipt(*values)
    if change=="missing": receipt=None
    if change=="wrong_type": receipt=123
    monkeypatch.setattr(pub,"decide_display",lambda *a,**k:replace(d,proposition_receipt=receipt))
    r=respond(rv)
    assert (r.action,r.text,r.status)==("withheld",None,"guard_review")

def test_implicit_and_explicit_flags_have_same_receipt():
    rv=fixture()
    d=pub.decide_display(Q,T,enabled=True,**rv)
    rv["require_proposition_review"]=True
    explicit=pub.decide_display(Q,T,enabled=True,**rv)
    assert explicit.proposition_receipt==d.proposition_receipt
    assert respond(rv).text==T

@pytest.mark.parametrize("failure", ["absent_source","unclear","contradicted","no_witness"])
def test_abstentions_do_not_promote(failure):
    rv=fixture()
    if failure=="absent_source": rv["resolve_passage"]=lambda _:None
    if failure in ("unclear","contradicted"): rv["atomic_judge"]=lambda r: replace(fixture()["atomic_judge"](r),state=failure)
    if failure=="no_witness": rv["atomic_judge"]=lambda r:atomic.Judgment(r.sha256,"supported",True)
    d=pub.decide_display(Q,T,enabled=True,**rv)
    assert d.action=="withheld" and d.proposition_receipt is None
    r=respond(rv)
    assert r.action=="withheld" and r.text is None

def test_documentary_failure_not_labelled_doctrine():
    v=guard.check("On ne peut invoquer que Dieu.",QUERY)
    assert not doctrine(v)
    assert not v.allowed and any(not v.layers[k].passed for k in ("P-054","P-055"))

# Exercise actual graph-based repair and cache revalidation; the graph/source
# fixtures use synthetic data and isolate native observation.
from test_auto_improvement import env

def test_repair_keeps_bound_proposition_receipt(env):
    from test_auto_improvement import run, GOOD, Q as repair_question
    review,_=env
    expected=pub._proposition_receipt(repair_question,GOOD,pub.policy_anchor.policy_sha256(),review)
    first=run(env,proposer=lambda _:GOOD)
    assert first.decision.action=="corrected"
    assert first.decision.proposition_receipt==expected
    later=run(env)
    assert later.decision.proposition_receipt==expected

@pytest.mark.parametrize("answer", [
    "لا يصح دعاء الأموات. لا يجوز إلا دعاء الأموات.",
    "دعاء الأموات ليس جائزًا. دعاء الأموات جائز.",
    "ليس من الجائز دعاء الأموات. الكاهن نافع.",
    "One must not invoke the dead. One may invoke the dead.",
    "Ne priez pas les morts. Ne priez que les morts.",
])
def test_denial_never_masks_another_endorsement(answer):
    assert doctrine(guard.check(answer,QUERY))

@pytest.mark.parametrize("module", ["guard","manhaj","context_integrity","semantic_triage",
    "independent_semantic","independent_invariants","proposition_scope","source_entailment",
    "source_quorum","reviewed_proof","claim_review","source_fidelity","auto_improvement",
    "evolution","policy_anchor","unified_anchor","tawhid","axiome"])
def test_critical_module_drift_invalidates_activation(module,monkeypatch):
    assert module in m._START_FILES
    changed=dict(m._START_FILES)
    changed[module]="0"*64
    monkeypatch.setattr(m,"_release_files",lambda:changed)
    with pytest.raises(m.Refusal,match="restart_required"):
        m._bound(E,"fixed")
