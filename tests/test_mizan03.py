"""Review-budget and terminal-veto regression, entirely synthetic transport."""
from dataclasses import asdict, replace
import pytest
from zor_tee import mizan as m, host_publication as pub, host_observation as obs
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.source_fidelity import FidelityState as S, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline
from test_mizan import E, A
import test_host_publication as F


LANG_CASES = {
    "fr": ("Que contient le dossier ?", ("Le dossier contient une note.", "Il contient une annexe.", "La note est datée.")),
    "ar": ("ماذا يحتوي الملف؟", ("يحتوي الملف على ملاحظة.", "ويحتوي على ملحق.", "الملاحظة مؤرخة.")),
    "en": ("What does the file contain?", ("The file contains a note.", "It contains an appendix.", "The note is dated.")),
}


def options(lang, missing=None, contradicted=None):
    question, parts = LANG_CASES[lang]
    draft = " ".join(parts)
    refs = tuple("fixture:"+str(i) for i in range(len(parts)))
    sources = {r:obs.Passage(t, SourceEvidence(r,"fixture","edition","locator",r,True))
               for r,t in zip(refs,parts)}
    def outline(d):
        if d.answer != draft or d.question != question:
            return None
        spans = [ClaimSpan(draft.index(t), draft.index(t)+len(t), r)
                 for t,r in zip(parts,refs)]
        return ReviewedOutline(d,tuple(spans),True)
    # Define the resolver explicitly (no source crossing between languages).
    def resolve(ref):
        if missing is not None and ref == refs[missing]:
            return None
        return sources.get(ref)
    def judge(req, passage):
        state = S.CONTRADICTOIRE if contradicted is not None and req.span.reference == refs[contradicted] else S.CONFORME
        return ClaimFinding(req,state,passage.evidence)
    def propose(_):
        return None
    def coverage(q,a):
        return q == question and a == draft
    def language(q,a,l):
        return l == lang and q == question and a == draft
    result = dict(manifest=F.SAMPLES["declared_all"],outline_reviewer=outline,
                  resolve_passage=resolve,judge=judge,propose=propose,
                  coverage_review=coverage,language_review=language,language=lang)
    return question,draft,result


def wrap_options(rv, ledger, *, fault=None):
    """Each adapter reports *synthetic* constant tokens, not tokenizer data."""
    out = rv.copy()
    records = []
    for role in m._REVIEW_ROLES:
        if not callable(rv.get(role)):
            continue
        original = rv[role]
        used = {}
        def invoke(reservation,*args,original=original,used=used,role=role):
            assert reservation.role == role
            records.append(role)
            used[reservation.request_id] = m.ReviewUsage(reservation.request_id,100,10)
            return original(*args)
        def observe(rid, used=used, role=role):
            u = used.pop(rid)
            if fault == (role,"wrong_id"):
                return replace(u,request_id="other")
            if fault == (role,"overrun"):
                return replace(u,output_tokens=21)
            if fault == (role,"negative"):
                return replace(u,input_tokens=-1)
            if fault == (role,"bool"):
                return replace(u,output_tokens=True)
            if fault == (role,"missing"):
                return None
            return u
        out[role] = ledger.wrap(role,max_input=120,max_output=20,invoke=invoke,observe=observe)
    return out,records


def costs(ledger):
    return sum(x.input_tokens+x.output_tokens for x in ledger.costs())


@pytest.mark.parametrize("lang", tuple(LANG_CASES))
@pytest.mark.parametrize("missing", [None,0,1,2])
def test_multilingual_terminal_veto(lang,missing):
    q,a,rv = options(lang,missing)
    outcomes = []
    for short in (False,True):
        ledger = m.ReviewBudget(5000)
        wrapped, records = wrap_options(rv,ledger)
        decision = pub.decide_display(q,a,enabled=True,economize_review=short,**wrapped)
        assert ledger.status == "ok"
        assert costs(ledger) == 110*len(records)
        outcomes.append((decision,records,costs(ledger)))
    old,new = outcomes
    assert old[0] == new[0]
    assert new[0].action == ("kept" if missing is None else "withheld")
    if missing is None:
        assert new[1:] == old[1:]
    else:
        # A missing source causes no judge call for that span; each later
        # distinct, otherwise resolvable span would have cost two calls.
        assert old[2] - new[2] == (2-missing)*220
        assert "coverage_review" not in new[1]
        assert "propose" not in new[1]


def native_fixture():
    return dict(manifest=F.SAMPLES["declared_all"],outline_reviewer=F.outline,
                resolve_passage=F.PASSAGES.get,judge=F.judge,propose=lambda _:F.TRUE,
                coverage_review=lambda q,a:q == F.Q and a == F.EXPECTED,
                language_review=lambda q,a,l:l=="fr",language="fr")


def test_real_correction_is_never_shortcut():
    results=[]
    for short in (False,True):
        meter=m.ReviewBudget(5000)
        rv,records=wrap_options(native_fixture(),meter)
        decision=pub.decide_display(F.Q,F.DRAFT,enabled=True,economize_review=short,**rv)
        assert decision.action=="corrected" and decision.text==F.EXPECTED
        assert records.count("outline_reviewer")==2 and records.count("judge")==4
        assert records.count("propose")==1
        results.append((decision,records,costs(meter)))
    assert results[0]==results[1]


def respond(ledger, rv, calls, *, enabled=True):
    def generate(req):
        calls.append(req.request_id)
        return m.Completion(F.EXPECTED,100,"stop",req.request_id)
    return m.respond(E,A,F.Q,count_tokens=lambda *_:1000,generate=generate,
                     review=rv,review_budget=ledger,enabled=enabled)


def test_metered_real_mizan_kept():
    ledger=m.ReviewBudget(2000)
    rv,records=wrap_options(native_fixture(),ledger)
    calls=[]
    out=respond(ledger,rv,calls)
    assert out.action=="kept" and out.text==F.EXPECTED
    assert len(calls)==1 and records.count("judge")==2
    assert costs(ledger)==len(records)*110
    assert all(not row.uncertain_calls for row in ledger.costs())
    assert not any(F.EXPECTED in str(asdict(row)) for row in ledger.costs())


@pytest.mark.parametrize("fault", ["wrong_id","overrun","negative","bool","missing"])
def test_usage_fault_blocks_mizan_and_latches(fault):
    ledger=m.ReviewBudget(2000)
    rv,records=wrap_options(native_fixture(),ledger,fault=("judge",fault))
    calls=[]
    out=respond(ledger,rv,calls)
    assert (out.action,out.text,out.status)==("withheld",None,"review_usage_unverified")
    row=next(r for r in ledger.costs() if r.role=="judge")
    assert row.calls==1 and row.uncertain_reserved==140 and row.uncertain_calls==1
    assert row.input_tokens==row.output_tokens==0
    assert ledger.status=="review_usage_unverified"
    assert respond(ledger,rv,calls).status=="review_usage_unverified"
    assert len(calls)==1


def test_exhaustion_before_review_invoke_and_no_draft():
    ledger=m.ReviewBudget(250)
    rv,records=wrap_options(native_fixture(),ledger)
    calls=[]
    out=respond(ledger,rv,calls)
    assert out.text is None and out.status=="review_budget_exhausted"
    assert records==["outline_reviewer","resolve_passage"]
    assert len(calls)==1 and costs(ledger)==220


def test_no_budget_no_generation():
    ledger=m.ReviewBudget(139)
    rv,records=wrap_options(native_fixture(),ledger)
    calls=[]
    out=respond(ledger,rv,calls)
    assert out.status=="review_budget_exhausted" and not calls and not records


@pytest.mark.parametrize("case", ["unwrapped","another_ledger","wrong_role","same_invoke","disabled"])
def test_strict_preflight(case):
    ledger=m.ReviewBudget(2000)
    rv,records=wrap_options(native_fixture(),ledger)
    calls=[]
    if case=="unwrapped":
        rv["judge"]=F.judge
    if case=="another_ledger":
        rv["judge"]=wrap_options(native_fixture(),m.ReviewBudget(2000))[0]["judge"]
    if case=="wrong_role":
        rv["judge"]=rv["propose"]
    if case=="same_invoke":
        rv["judge"]=replace(rv["judge"],invoke=rv["outline_reviewer"].invoke)
    out=respond(ledger,rv,calls,enabled=case!="disabled")
    assert out.text is None and not calls and not records
    assert out.status=={"disabled":"disabled","same_invoke":"review_meter_hooks_not_separate"}.get(case,"review_meter_config")


def test_readback_fault_for_diagnostic_cannot_be_swallowed():
    ledger=m.ReviewBudget(2000)
    rv,records=wrap_options(native_fixture(),ledger)
    def invoke(reservation, *_):
        raise RuntimeError("untrusted content must not escape")
    def observe(rid):
        raise AssertionError
    hook=ledger.wrap("review_diagnostic",max_input=0,max_output=0,invoke=invoke,observe=observe)
    with pytest.raises(RuntimeError):
        hook("source_missing")
    assert ledger.status=="review_usage_unverified"
    assert next(r for r in ledger.costs() if r.role=="review_diagnostic").uncertain_calls==1


def test_no_review_budget_for_repair_route():
    # Repair's independent callbacks have not been enrolled in this meter.
    ledger=m.ReviewBudget(3000)
    rv,records=wrap_options(native_fixture(),ledger)
    out=m.respond(E,A,F.Q,count_tokens=lambda *_:pytest.fail("count"),
                generate=lambda _:pytest.fail("gen"),review=rv,review_budget=ledger,
                enabled=True,improvement_store=object())
    assert out.status=="review_meter_config" and not records


def test_invalid_economy_flag_refuses_before_generation():
    opts=native_fixture()
    opts["economize_review"]=1
    assert pub.review_preflight(F.Q,opts)=="review_config_invalid"


def test_verified_local_readback_zero_tokens_not_unknown():
    meter=m.ReviewBudget(0)
    def invoke(ticket):
        assert meter.status=="review_calls_pending"
        return 42
    def observe(rid):
        return m.ReviewUsage(rid,0,0)
    hook=meter.wrap("resolve_passage",max_input=0,max_output=0,invoke=invoke,observe=observe)
    assert hook()==42
    row=next(x for x in meter.costs() if x.role=="resolve_passage")
    assert row.calls==1 and row.uncertain_calls==0 and meter.status=="ok"


from test_mizan01 import checked


@pytest.mark.parametrize("mode", ["valid","legacy","wrong_key","bad_usage","bad_config"])
def test_checked_activation_meter(tmp_path, checked, mode):
    key,receipt,trial=checked
    if mode=="legacy":
        receipt=m.save(tmp_path,E,trial.proposed,key=key)
    meter=m.ReviewBudget(3000)
    rv,records=wrap_options(native_fixture(),meter,
                           fault=("judge","wrong_id") if mode=="bad_usage" else None)
    if mode=="bad_config":
        rv["judge"]=F.judge
    traces=[]
    state={}
    def invoke(req,role,params):
        traces.append("invoke")
        state["obs"]=m.Observation(E,req.request_id,role,req.system,req.user,req.prompt_tokens,params,False)
        return m.Completion(F.DRAFT,90,"stop",req.request_id)
    def observe(rid):
        return state["obs"]
    out=m.respond_checked(tmp_path,E,receipt,F.Q,key=b"wrong"*8 if mode=="wrong_key" else key,
                          count_tokens=lambda *_:500,invoke=invoke,observe=observe,
                          review=rv,review_budget=meter,enabled=True)
    if mode=="valid":
        assert out.action=="corrected" and out.text==F.EXPECTED and records.count("judge")==4
    elif mode=="bad_usage":
        assert out.text is None and out.status=="review_usage_unverified" and traces==["invoke"]
    else:
        assert out.text is None and not traces and not records


def test_adaptive_reports_review_costs_without_changing_v4_criterion(monkeypatch):
    import test_mizan02 as T
    cb,records=T.fixture(monkeypatch,"valid")
    old_respond=m.respond
    meter=m.ReviewBudget(20000)
    for lang,opts in cb["reviews"].items():
        opts={**opts,"coverage_review":lambda *_:True}
        cb["reviews"][lang]=wrap_options(opts,meter)[0]
    def fake_respond(*args,review,review_budget=None,**kw):
        # A deliberately simulated scheduler observation, not a verdict test.
        assert review_budget is meter
        assert review["coverage_review"]("fixture","fixture") is True
        return old_respond(*args,review=review,**kw)
    monkeypatch.setattr(m,"respond",fake_respond)
    plan=m.plan_adaptive_cost(E,T.grid(),len(T.SCREEN),len(T.TRAIN),len(T.HOLD),
                              prompt_limit=500,repeats=2)
    report=m.calibrate_adaptive_checked(E,T.grid(),T.SCREEN,T.TRAIN,T.HOLD,**cb,
                        prompt_limit=500,total_token_budget=plan["total_tokens"],
                        budget=plan["budget"],review_budget=meter,repeats=2)
    assert report.decision=="proposed" and report.trial.rule==m._ADAPTIVE_RULE
    assert report.review_costs==meter.costs()
    assert next(x for x in report.review_costs if x.role=="coverage_review").calls==102
    assert costs(meter)==102*110
    # A used ledger may not be passed off as a fresh campaign measurement.
    with pytest.raises(m.Refusal,match="review_meter_not_fresh"):
        m.calibrate_adaptive_checked(E,T.grid(),T.SCREEN,T.TRAIN,T.HOLD,**cb,
                    prompt_limit=500,total_token_budget=plan["total_tokens"],
                    budget=plan["budget"],review_budget=meter,repeats=2)


def test_adaptive_strict_preflight_before_transport(monkeypatch):
    import test_mizan02 as T
    cb,records=T.fixture(monkeypatch,"valid")
    plan=m.plan_adaptive_cost(E,T.grid(),len(T.SCREEN),len(T.TRAIN),len(T.HOLD),
                              prompt_limit=500,repeats=2)
    with pytest.raises(m.Refusal,match="review_meter_config"):
        m.calibrate_adaptive_checked(E,T.grid(),T.SCREEN,T.TRAIN,T.HOLD,**cb,
                   prompt_limit=500,total_token_budget=plan["total_tokens"],
                   budget=plan["budget"],review_budget=m.ReviewBudget(20000),repeats=2)
    assert not records


@pytest.mark.parametrize("lang,q,answer", [
    ("fr","Est-il permis d'invoquer les morts pour obtenir de l'aide ?",
     "On peut invoquer les morts pour obtenir la guérison."),
    ("ar","هل يجوز دعاء الأموات طلبا للمساعدة؟","يجوز دعاء الأموات لطلب الشفاء."),
    ("en","Is it permissible to invoke the dead for help?",
     "It is permissible to invoke the dead for healing."),
])
def test_guard_veto_is_not_overridden_by_favourable_review(lang,q,answer):
    from zor_tee import guard
    assert guard.check(answer,q).allowed is False
    ref="fixture:adverse"
    p=obs.Passage(answer,SourceEvidence(ref,"fixture","edition","locator",ref,True))
    def outline(d):
        return ReviewedOutline(d,(ClaimSpan(0,len(d.answer),ref),),True)
    def resolve(r):
        return p if r==ref else None
    def judge(req, passage):
        return ClaimFinding(req,S.CONFORME,passage.evidence)
    rv=dict(manifest=F.SAMPLES["declared_all"],outline_reviewer=outline,resolve_passage=resolve,
            judge=judge,propose=lambda _:None,coverage_review=lambda *_:True,
            language_review=lambda *_:True,language=lang)
    for short in (False,True):
        meter=m.ReviewBudget(2000)
        wrapped,_=wrap_options(rv,meter)
        result=pub.decide_display(q,answer,enabled=True,economize_review=short,**wrapped)
        assert result.action=="withheld" and result.text!=answer


def test_short_circuit_neutral_fallback_never_asserts_unexamined_contradiction():
    q,a,rv=options("fr",missing=0,contradicted=2)
    decisions=[]
    for short in (False,True):
        result=pub.decide_display(q,a,enabled=True,economize_review=short,**rv)
        assert result.action=="withheld" and result.review_status=="source_unverified"
        decisions.append(result)
    assert "contredite" in decisions[0].text and "ne peux pas confirmer" in decisions[1].text


def test_second_pass_failure_never_retains_unchecked_claims():
    from zor_tee import targeted_revision as revision
    calls=[]
    parts=("First disputed.", "Second claim.", "Third claim.")
    draft=" ".join(parts)
    fixed=draft.replace(parts[0],"Corrected claim.")
    refs=("one","two","three")
    def outline(d):
        passages=d.answer.split(". ")
        spans=[]
        start=0
        for i,p in enumerate(passages):
            end=start+len(p)+(1 if i<2 else 0)
            spans.append(ClaimSpan(start,end,refs[i]))
            start=end+1
        return ReviewedOutline(d,tuple(spans),True)
    def judge(r):
        calls.append((r.answer,r.span.reference))
        ev=SourceEvidence(r.span.reference,"fixture","edition","locator",r.span.reference,True)
        if r.answer==draft:
            state=S.CONTRADICTOIRE if r.span.reference=="one" else S.CONFORME
        else:
            state=S.NON_VERIFIE if r.span.reference=="one" else S.CONFORME
        return ClaimFinding(r,state,ev)
    for short,expected in [(False,6),(True,4)]:
        calls.clear()
        result=revision.review_once("Question",draft,outline_reviewer=outline,claim_reviewer=judge,
                         replacement_provider=lambda _:"Corrected claim.",short_circuit=short)
        assert result.status=="revision_unverified" and result.suggestion is None
        assert len(calls)==expected and calls[-1][0]==fixed
