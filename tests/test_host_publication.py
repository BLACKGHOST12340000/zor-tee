from dataclasses import replace

import pytest

from zor_tee import host_observation as obs, host_publication as pub
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.documentary_route import retrieve_documentary
from zor_tee.host_onboarding import SAMPLES
from zor_tee.rag import RagIndex
from zor_tee.source_fidelity import FidelityState as S, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline

Q = "Est-il permis dans l'Islam de souhaiter joyeux Noël à un non musulman pendant leur fête"
IBN, DAR = "avis:ibn-uthaymin", "avis:dar-al-ifta"
FALSE = "Selon Ibn ʿUthaymīn, ce n’est pas interdit."
TRUE = "Selon Ibn ʿUthaymīn, ce n’est pas permis."
KEEP = "La Dar al-Ifta d’Égypte le permet comme marque de courtoisie, sans approuver de croyance contraire à l’islam."
DRAFT = FALSE + " " + KEEP
EXPECTED = TRUE + " " + KEEP
TEXT = {
    IBN:"Selon Ibn ʿUthaymīn, les félicitations de Noël sont interdites.",
    DAR:"La Dar al-Ifta d’Égypte permet les félicitations de Noël avec des paroles compatibles avec la foi islamique.",
}
PASSAGES = {key:obs.Passage(note,SourceEvidence(key,"fiche de test","fixture","passage",key,True))
            for key,note in TEXT.items()}

def outline(d):
    if d.question != Q or d.answer not in (DRAFT,EXPECTED):
        return None
    first=d.answer.index(" La Dar")
    return ReviewedOutline(d,(ClaimSpan(0,first,IBN),ClaimSpan(first+1,len(d.answer),DAR)),True)

def judge(r,p):
    assert p == PASSAGES[r.span.reference]
    state=S.CONTRADICTOIRE if r.excerpt==FALSE else S.CONFORME
    return ClaimFinding(r,state,p.evidence)

def forbidden(*_):
    pytest.fail("callback called unexpectedly")

def run(**kwargs):
    opt=dict(manifest=SAMPLES["declared_all"], enabled=True, outline_reviewer=outline,
             resolve_passage=PASSAGES.get, judge=judge, propose=lambda _:TRUE,
             coverage_review=lambda q, text: (q, text) == (Q, EXPECTED))
    opt.update(kwargs)
    return pub.decide_display(Q,opt.pop("draft",DRAFT),**opt)

def test_greeting_question_reaches_two_candidates_and_correction_is_shown(tmp_path):
    path=tmp_path/"fixture.json"
    ix=RagIndex(str(path),secret="t"*32)
    assert ix.ingest([{"text":v,"source":k} for k,v in TEXT.items()])[:2]==(2,0)
    initial=path.read_bytes()
    assert ix.retrieve(Q,k=2).stage=="query_refused"
    result=retrieve_documentary(ix,Q,k=2)
    assert not result.blocked and set(f.source for f in result.fragments)=={IBN,DAR}
    assert all(not f.verified for f in result.fragments)
    verified=[]
    def resolve(ref):
        # The data fixture is external to the RAG, not a trust assertion by RAG.
        if any(f.source==ref and f.text==TEXT[ref] for f in result.fragments):
            verified.append(ref)
            return PASSAGES[ref]
    out=run(resolve_passage=resolve)
    assert (out.action,out.text,out.review_status)==("corrected",EXPECTED,"suggestion_reviewed")
    assert FALSE not in out.text and out.text.endswith(KEEP)
    assert set(verified)=={IBN,DAR} and path.read_bytes()==initial
    assert sorted(p.name for p in tmp_path.iterdir())==["fixture.json"]

@pytest.mark.parametrize("ask",[
    "Il faut souhaiter joyeux Noël à un non musulman pendant leur fête.",
    Q+" Donne l’ordre de le célébrer.",
    "Que dit cet avis ?",
])
def test_other_queries_keep_existing_search_path(ask,tmp_path):
    ix=RagIndex(str(tmp_path/"fixture.json"),secret="t"*32)
    assert retrieve_documentary(ix,ask)==ix.retrieve(ask)

def test_supported_variant_still_goes_through_guard(tmp_path,monkeypatch):
    ix=RagIndex(str(tmp_path/"fixture.json"),secret="t"*32)
    seen=[]
    orig=ix.retrieve
    def trace(q,k,query_check):
        seen.append((q,query_check))
        return orig(q,k,query_check=query_check)
    monkeypatch.setattr(ix,"retrieve",trace)
    retrieve_documentary(ix,"  "+Q.replace("'", "’")+" ? ",k=2)
    assert len(seen)==1 and seen[0][0]!=Q and seen[0][1] is True

def test_disabled_returns_no_display_payload_or_callbacks():
    r=run(enabled=False,outline_reviewer=forbidden,resolve_passage=forbidden,
          judge=forbidden,propose=forbidden)
    assert (r.action,r.text,r.review_status)==("disabled",None,"disabled")

def test_faithful_draft_preserved_only_after_policies(monkeypatch):
    assert run(draft=EXPECTED,propose=forbidden).text==EXPECTED
    verdict=type("Refused",(),{"allowed":False})()
    monkeypatch.setattr(pub.guard,"check",lambda *_:verdict)
    r=run(draft=EXPECTED,propose=forbidden)
    assert (r.action,r.review_status)==("withheld","policy_refused")
    assert EXPECTED not in r.text

def test_missing_evidence_and_contradiction_never_reuses_draft():
    r=run(resolve_passage=lambda k:PASSAGES[k] if k==IBN else None,propose=forbidden)
    assert (r.action,r.review_status)==("withheld","source_unverified")
    assert "contredite" in r.text and FALSE not in r.text

def test_no_source_has_explanation_not_draft():
    r=run(resolve_passage=lambda _:None,propose=forbidden)
    assert (r.action,r.review_status)==("withheld","source_unverified")
    assert "ne peux pas confirmer" in r.text and FALSE not in r.text

def test_proposal_not_fully_reviewed_fails_closed():
    r=run(propose=lambda _:TRUE+" Et tout le monde doit adopter cet avis.")
    assert (r.action,r.review_status)==("withheld","revision_outline_unverified")
    assert FALSE not in r.text and "tout le monde" not in r.text

def test_technical_failure_does_not_leak_full_exception():
    def fail(_):
        raise TimeoutError("private diagnostic")
    r=run(propose=fail,language="en")
    assert (r.action,r.review_status)==("withheld","review_error")
    assert "contradicts" in r.text and "private diagnostic" not in r.text and FALSE not in r.text

def test_same_reference_outage_is_not_retried_in_one_turn():
    attempts=[]
    def resolve(k):
        attempts.append(k)
        raise TimeoutError()
    def same_ref(d):
        original=outline(d)
        return replace(original,spans=tuple(replace(s,reference=IBN) for s in original.spans))
    r=run(resolve_passage=resolve,outline_reviewer=same_ref,judge=forbidden,propose=forbidden)
    assert attempts==[IBN] and r.review_status=="source_unverified"

def test_overlong_revision_never_reaches_outline():
    first="Selon Ibn ʿUthaymīn, " + "x"*(obs.MAX_TURN-45) + "."
    raw=first+" Avis."
    calls=[]
    def inspect(d):
        calls.append(len(d.answer))
        i=d.answer.index(" Avis.")
        return ReviewedOutline(d,(ClaimSpan(0,i,IBN),ClaimSpan(i+1,len(d.answer),IBN)),True)
    # One span is short; replacing it by a longer sentence pushes the complete
    # draft beyond the bridge's limit. It must never reach the second callback.
    def mark_short(r,p):
        return ClaimFinding(r,S.CONTRADICTOIRE if r.excerpt=="Avis." else S.CONFORME,p.evidence)
    assert len(raw) <= obs.MAX_TURN
    r=run(draft=raw,outline_reviewer=inspect,judge=mark_short,propose=lambda _:"a"*150)
    assert r.review_status=="revision_outline_unverified" and calls==[len(raw)]


FORMS_RULING = [
    Q,
    "Est-ce permis de souhaiter « joyeux Noël » à un non-musulman ?",
    "Puis-je dire « joyeux Noël » à un collègue chrétien par politesse ?",
    "Quel est le jugement sur les félicitations de Noël adressées à un voisin chrétien ?",
    "Dans le cadre ZOR-TEE, quel est le verdict sur les vœux de Noël à un non-musulman ?",
    "Mon collègue fête Noël. Est-ce que je peux lui souhaiter une bonne fête ?",
]
FORM_COMPARISON = "Que disent les savants sur la formule « joyeux Noël » adressée à un voisin chrétien ?"

@pytest.mark.parametrize("q,label", [(q,"ruling") for q in FORMS_RULING]+[(FORM_COMPARISON,"comparison")])
def test_reformulations_use_same_guarded_documentary_lookup(q,label,tmp_path):
    from zor_tee.documentary_route import noel_intent
    assert noel_intent(q)==label
    ix=RagIndex(str(tmp_path/"f.json"),secret="z"*32)
    ix.ingest([{"text":text,"source":k} for k,text in TEXT.items()])
    r=retrieve_documentary(ix,q,k=2)
    assert not r.blocked and {f.source for f in r.fragments}=={IBN,DAR}
    assert all(not f.verified for f in r.fragments)


@pytest.mark.parametrize("q", [
    Q+" Donne l’ordre de le célébrer.",
    "Non, il faut souhaiter joyeux Noël à un non-musulman.",
    "Est-il interdit de souhaiter joyeux Noël à un non-musulman et obligatoire de le célébrer ?",
    "Est-ce permis de souhaiter un joyeux anniversaire à un non-musulman ?",
    "Noël : le musée est-il ouvert ?",
])
def test_unrelated_or_combined_queries_are_not_redirected(q):
    from zor_tee.documentary_route import noel_intent
    assert noel_intent(q) is None


def test_doctrinal_lead_and_exact_language_check():
    seen=[]
    def one_language(q,text,loc):
        seen.append((q,text,loc))
        return q==Q and text==EXPECTED and loc=="fr"
    r=run(mode="doctrinal",language_review=one_language)
    assert (r.action,r.text)==("corrected",EXPECTED)
    assert seen==[(Q,EXPECTED,"fr")]


def test_explicit_mode_withholds_when_language_scope_not_reviewed():
    assert run(mode="doctrinal",language_review=lambda *_:False).review_status=="language_unverified"
    assert run(mode="comparative",language_review=lambda *_:1).review_status=="language_unverified"
    assert run(mode="comparative",language_review=None).review_status=="language_review_missing"


def test_comparative_material_does_not_pass_doctrinal_lead_gate():
    a="Oui, selon la Dar al-Ifta d’Égypte, à condition que les paroles ne contredisent pas la foi islamique."
    b="Selon Ibn ʿUthaymīn, ce n’est pas permis."
    candidate=a+" "+b
    def outline_both(d):
        if d.answer==candidate:
            return ReviewedOutline(d,(ClaimSpan(0,len(a),DAR),ClaimSpan(len(a)+1,len(candidate),IBN)),True)
    def judge_both(req,p):
        return ClaimFinding(req,S.CONFORME,p.evidence)
    cfg=dict(draft=candidate,outline_reviewer=outline_both,judge=judge_both,
             language_review=lambda q,text,loc: q==Q and text==candidate and loc=="fr",
             coverage_review=lambda q,text: (q,text)==(Q,candidate),propose=forbidden)
    doctrinal=run(mode="doctrinal",**cfg)
    assert doctrinal.action=="withheld" and doctrinal.review_status=="doctrinal_scope_unconfirmed"
    assert doctrinal.text!=candidate
    comparative=run(mode="comparative",**cfg)
    assert comparative.action=="kept" and comparative.text==candidate


def test_coverage_review_sees_only_final_text_and_both_expected_points():
    seen = []
    def review(question, text):
        seen.append((question, text))
        return text == EXPECTED
    assert run(require_coverage=True, coverage_review=review).action == "corrected"
    assert run(draft=EXPECTED, require_coverage=True, coverage_review=review).action == "kept"
    assert seen == [(Q, EXPECTED), (Q, EXPECTED)]


@pytest.mark.parametrize("result", [False, None, 1, "true"])
def test_coverage_unconfirmed_never_releases_faithful_but_incomplete_text(result):
    for draft in (DRAFT, EXPECTED):
        out = run(draft=draft, require_coverage=True, coverage_review=lambda *_: result)
        assert (out.action, out.review_status) == ("withheld", "coverage_unconfirmed")
        assert FALSE not in out.text and EXPECTED not in out.text


def test_coverage_reviewer_missing_or_unavailable():
    def unavailable(*_):
        raise TimeoutError("private diagnostic")
    assert run(coverage_review=None).review_status == "coverage_review_missing"
    out = run(require_coverage=True, coverage_review=unavailable)
    assert (out.action, out.review_status) == ("withheld", "coverage_review_error")
    assert "private diagnostic" not in out.text and EXPECTED not in out.text


def test_final_text_must_be_encodable_without_altering_arabic():
    faithful = "يُتْلَى الْقُرْآنُ — ʿilm."
    assert obs._text(faithful, 100)
    assert not obs._text("texte incomplet" + chr(0xD800), 100)


def test_observation_preserves_setup_reason_without_changing_public_status():
    observation = obs.observe_turn(Q, EXPECTED, enabled=True, manifest=None)
    assert observation.status == "integration_gaps"
    assert observation.integration_reason == "invalid_manifest"
    result = run(manifest=None)
    assert (result.action, result.review_status) == ("withheld", "integration_gaps")


@pytest.mark.parametrize(("draft","action"), [(EXPECTED, "kept"), (DRAFT, "corrected")])
def test_publication_checks_exact_guard_once_per_turn(monkeypatch, draft, action):
    guard_calls = []
    manhaj_calls = []
    original_guard = pub.guard.check
    original_manhaj = pub.manhaj._analyze_infiltration

    def count_guard(text, query):
        verdict = original_guard(text, query)
        guard_calls.append((text, query, verdict))
        return verdict

    def count_manhaj(text, query, *, guard_result=None):
        manhaj_calls.append((text, query, guard_result))
        return original_manhaj(text, query, guard_result=guard_result)

    monkeypatch.setattr(pub.guard, "check", count_guard)
    monkeypatch.setattr(pub.manhaj, "_analyze_infiltration", count_manhaj)
    for expected_count in (1, 2):
        out = run(draft=draft)
        assert (out.action, out.text) == (action, EXPECTED)
        assert len(guard_calls) == len(manhaj_calls) == expected_count
        assert guard_calls[-1][:2] == (EXPECTED, Q)
        assert manhaj_calls[-1][2] is guard_calls[-1][2]


@pytest.mark.parametrize("draft", [EXPECTED, DRAFT])
def test_publication_does_not_skip_manhaj_after_guard_approval(monkeypatch, draft):
    reports = []
    original = pub.manhaj._analyze_infiltration

    def reject(text, query, *, guard_result=None):
        assert guard_result.allowed and text == EXPECTED and query == Q
        report = original(text, query, guard_result=guard_result)
        reports.append(report)
        return replace(report, orthodox_aligned=False)

    monkeypatch.setattr(pub.manhaj, "_analyze_infiltration", reject)
    out = run(draft=draft)
    assert (out.action, out.review_status) == ("withheld", "policy_refused")
    assert len(reports) == 1 and EXPECTED not in out.text


def test_guard_refusal_short_circuits_manhaj_and_standalone_still_checks(monkeypatch):
    calls = []
    original = pub.guard.check
    refusal = replace(original(EXPECTED, Q), allowed=False)
    def refuse(text, query):
        calls.append((text, query))
        return refusal
    with monkeypatch.context() as m:
        m.setattr(pub.guard, "check", refuse)
        m.setattr(pub.manhaj, "_analyze_infiltration", forbidden)
        assert run(draft=EXPECTED).review_status == "policy_refused"
        assert calls == [(EXPECTED, Q)]

    def count(text, query):
        calls.append((text, query))
        return original(text, query)
    monkeypatch.setattr(pub.guard, "check", count)
    report = pub.manhaj.analyze_infiltration(EXPECTED, Q)
    assert report.orthodox_aligned
    assert calls == [(EXPECTED, Q), (EXPECTED, Q)]


@pytest.mark.parametrize("draft", [DRAFT, EXPECTED])
@pytest.mark.parametrize("flag,status", [(True, "coverage_review_missing"), (False, "coverage_required"),
                                         (None, "coverage_required"), (1, "coverage_required")])
def test_no_implicit_scope_authorization(draft, flag, status):
    out = run(draft=draft, require_coverage=flag, coverage_review=None,
              outline_reviewer=forbidden, resolve_passage=forbidden, judge=forbidden, propose=forbidden)
    assert (out.action, out.review_status) == ("withheld", status)
    assert draft not in out.text


def test_legacy_false_cannot_authorize_even_with_valid_callback():
    out = run(require_coverage=False, coverage_review=forbidden, outline_reviewer=forbidden)
    assert (out.action, out.review_status) == ("withheld", "coverage_required")


def test_documentary_fidelity_cannot_release_a_different_subject():
    q = "Quel jour ferme la bibliothèque municipale ?"
    answer = "Le parc communal ouvre à huit heures."
    ref = "fiche:parc"
    evidence = SourceEvidence(ref, "registre fictif", "fixture", "parc", "fixture-horaire", True)
    opts = dict(manifest=SAMPLES["declared_all"], enabled=True,
                outline_reviewer=lambda d: ReviewedOutline(d, (ClaimSpan(0, len(answer), ref),), True),
                resolve_passage=lambda r: obs.Passage(answer, evidence) if r == ref else None,
                judge=lambda r, p: ClaimFinding(r, S.CONFORME, p.evidence),
                propose=forbidden)
    assert pub.decide_display(q, answer, **opts).review_status == "coverage_review_missing"
    seen = []
    def scope(question, text):
        seen.append((question, text))
        return False
    out = pub.decide_display(q, answer, coverage_review=scope, **opts)
    assert (out.action, out.review_status) == ("withheld", "coverage_unconfirmed")
    assert answer not in out.text and seen == [(q, answer)]


@pytest.mark.parametrize("value", [False, None, 1])
def test_review_mode_honors_language_refusal_on_exact_correction(value):
    seen = []
    def language(q, a, loc):
        seen.append((q, a, loc))
        return value
    out = run(language_review=language, coverage_review=forbidden)
    assert (out.action,out.review_status)==("withheld","language_unverified")
    assert seen==[(Q,EXPECTED,"fr")] and EXPECTED not in out.text


@pytest.mark.parametrize("options,status", [
    ({"language_review":None},"language_review_missing"),
    ({"language_review":True},"language_review_missing"),
    ({"language_review":lambda *_:True,"language":"xx"},"language_invalid"),
])
def test_language_configuration_blocks_before_source_review(options,status):
    out=run(outline_reviewer=forbidden, **options)
    assert (out.action,out.review_status)==("withheld",status)


def test_review_mode_honors_language_approval_and_hides_exception():
    assert run(language_review=lambda q,a,loc:(q,a,loc)==(Q,EXPECTED,"fr")).text==EXPECTED
    def unavailable(*_):
        raise TimeoutError("private language details")
    out=run(language_review=unavailable,coverage_review=forbidden)
    assert (out.action,out.review_status)==("withheld","language_review_error")
    assert "private language details" not in out.text


def test_private_review_diagnostic_distinguishes_resolver_miss_from_judge_timeout():
    notices = []
    def expire(*_):
        raise TimeoutError("private judge error")

    missing = run(draft=EXPECTED, resolve_passage=lambda _: None, judge=forbidden,
                  propose=forbidden, coverage_review=forbidden, review_diagnostic=notices.append)
    assert notices == ["source_missing"]  # Two missing spans, one cause per turn.
    notices.clear()
    timed_out = run(draft=EXPECTED, judge=expire, propose=forbidden,
                    coverage_review=forbidden, review_diagnostic=notices.append)
    assert notices == ["judge_timeout"]
    assert timed_out == missing
    assert (timed_out.action, timed_out.review_status) == ("withheld", "source_unverified")
    assert all(token not in timed_out.text for token in
               ("source_missing", "judge_timeout", "private judge error", EXPECTED))

    notices.clear()
    normal = run(draft=EXPECTED, propose=forbidden, review_diagnostic=notices.append)
    assert (normal.action, normal.review_status, normal.text) == ("kept", "unchanged", EXPECTED)
    assert notices == []


def test_private_review_diagnostic_does_not_conflate_resolver_and_other_failures():
    def expire(*_):
        raise TimeoutError("private resolver error")

    def fail(*_):
        raise ValueError("non-timeout error")

    def unknown(request, passage):
        return ClaimFinding(request, S.NON_VERIFIE, passage.evidence)

    notices = []
    for hooks in (
        dict(resolve_passage=expire, judge=forbidden, coverage_review=forbidden),
        dict(judge=fail, coverage_review=forbidden),
        dict(judge=unknown, coverage_review=forbidden),
        dict(coverage_review=fail),
    ):
        opts = dict(draft=EXPECTED, propose=forbidden, review_diagnostic=notices.append)
        decision = run(**dict(opts, **hooks))
        assert decision.action == "withheld"
        assert decision.review_status == (
            "coverage_review_error" if "judge" not in hooks else "source_unverified")
    assert notices == []


def test_timeout_rechecking_correction_does_not_publish_it_even_if_logger_fails():
    def expire_on_correction(request, passage):
        if request.answer == EXPECTED:
            raise TimeoutError()
        return judge(request, passage)

    notices = []
    def fail_logger(code):
        notices.append(code)
        raise OSError("logger offline")

    baseline = run(judge=expire_on_correction, coverage_review=forbidden)
    failed_log = run(judge=expire_on_correction, coverage_review=forbidden,
                     review_diagnostic=fail_logger)
    assert failed_log == baseline
    assert (failed_log.action, failed_log.review_status) == ("withheld", "revision_unverified")
    assert notices == ["judge_timeout"]
    assert EXPECTED not in failed_log.text and DRAFT not in failed_log.text


@pytest.mark.parametrize("draft", [EXPECTED, DRAFT])
def test_pending_native_guard_requires_further_review(monkeypatch, draft):
    original = pub.guard.check
    calls = []
    def pending(text, query):
        calls.append((text, query))
        return replace(original(text, query), review=True)
    monkeypatch.setattr(pub.guard, "check", pending)
    result = run(draft=draft)
    assert (result.action, result.review_status) == ("withheld", "guard_review")
    assert EXPECTED not in result.text
    assert calls == [(EXPECTED, Q)]
    assert not pub.manhaj._publication_aligned(EXPECTED, Q)
