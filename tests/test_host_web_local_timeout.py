"""Administrator opt-in Web recovery after a local TimeoutError."""
from dataclasses import replace

import pytest

from zor_tee import host_observation as obs, host_publication as pub, web_fallback as web
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.host_onboarding import SAMPLES
from zor_tee.source_fidelity import FidelityState as S, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline


Q = "Selon l’édition nouvelle de l’agenda, quels sont les horaires demandés ?"
A, B = "agenda:atlas", "agenda:horizon"
NEW, OLD = "Édition nouvelle", "Édition ancienne"
GOOD_A = "La bibliothèque Atlas ouvre le mardi."
WRONG_A = "La bibliothèque Atlas ouvre le mercredi."
GOOD_B = "La bibliothèque Horizon ouvre le jeudi."
OTHER = "Les cartes d’abonnement se commandent au comptoir."
ALLOWED_TEXT = {A: (GOOD_A, OTHER), B: (GOOD_B,)}


def evidence(ref, text, *, edition=NEW, authenticated=True):
    return obs.Passage(text, SourceEvidence(ref, "agenda de la fixture", edition,
                       "section de la fixture", "identifiant de passage", authenticated))


PASSAGES = {A: evidence(A, GOOD_A + " " + OTHER), B: evidence(B, GOOD_B)}
LEADS = [{"url": "https://ville.example/agenda", "content": "Consultez l’agenda municipal."}]


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setenv("ZOR_IKHTILAF", "0")
    monkeypatch.setattr(web, "_WEB_SEARCH_BACKENDS", [])


def make_report(*, spans=((A, GOOD_A),), failures=None, requested=None,
                web_values=None, coverage_allowed=True, judge_mode=None, telemetry_fails=False,
                provider_mode=None, override=None):
    """Use the real public entry point with exact-source and review fixtures."""
    calls = []
    failures = {A:"timeout"} if failures is None else failures
    requested = {A:NEW} if requested is None else requested
    draft = " ".join(text for _,text in spans)
    expected = " ".join(GOOD_A if text == WRONG_A else text for _,text in spans)
    corrected = expected != draft
    web_values = PASSAGES if web_values is None else web_values

    def local(ref):
        calls.append(("local", ref))
        mode = failures.get(ref)
        if mode == "timeout":
            raise TimeoutError("local fixture private detail")
        if mode == "other_error":
            raise LookupError("local fixture private detail")
        if mode == "unauthenticated":
            p = PASSAGES[ref]
            return replace(p, evidence=replace(p.evidence, authenticated=False))
        if mode == "old":
            p = PASSAGES[ref]
            return replace(p, evidence=replace(p.evidence, edition=OLD))
        if mode == "no_passage":
            return None
        return PASSAGES[ref]

    def expected_edition(ref):
        calls.append(("policy", ref))
        if requested == "raise":
            raise RuntimeError("policy fixture private detail")
        return requested.get(ref)

    def provider(q):
        assert q == Q
        calls.append(("provider",))
        if provider_mode == "raise":
            raise TimeoutError("provider fixture private detail")
        return [] if provider_mode == "empty" else LEADS

    def resolver(ref, leads):
        calls.append(("web", ref, tuple(lead.url for lead in leads)))
        if web_values == "raise":
            raise ValueError("resolver fixture private detail")
        return web_values.get(ref)

    def outline(d):
        calls.append(("outline",))
        assert d.answer in (draft,expected)
        now, out = 0,[]
        for ref, chunk in spans:
            if d.answer == expected and chunk == WRONG_A:
                chunk = GOOD_A
            end = now+len(chunk)
            out.append(ClaimSpan(now,end,ref))
            now = end+1
        return ReviewedOutline(d,tuple(out),True)

    def judge(r,p):
        calls.append(("judge",r.span.reference,p.evidence.edition))
        if p.evidence.edition != NEW or judge_mode == "nonverify":
            return ClaimFinding(r,S.NON_VERIFIE)
        state = S.CONFORME if r.excerpt in ALLOWED_TEXT[r.span.reference] else S.CONTRADICTOIRE
        return ClaimFinding(r,state,p.evidence)

    def propose(p):
        calls.append(("propose",p.passage.evidence.edition))
        assert p.contradicted == WRONG_A
        return GOOD_A

    def coverage(q,text):
        calls.append(("coverage",))
        assert q == Q
        assert text == expected
        return coverage_allowed

    def log(code):
        calls.append(("diagnostic",code))
        if telemetry_fails:
            raise OSError("logger fixture private detail")

    options = dict(manifest=SAMPLES["declared_all"],enabled=True,coverage_review=coverage,
                   resolve_web_passage=resolver, outline_reviewer=outline, resolve_passage=local,
                   search_fn=provider, judge=judge, propose=propose if corrected else None,
                   timeout_fallback_expected_edition=expected_edition, documentary_diagnostic=log)
    if not corrected:
        # The native hook contract requires a callable even on the kept path.
        def forbidden(_):
            raise AssertionError("unexpected revision")
        options["propose"] = forbidden
    options.update(override or {})
    d = pub.decide_web_display(Q,draft,**options)
    assert "fixture private detail" not in (d.text or "")
    if d.action == "withheld":
        assert not any(line in (d.text or "") for line in (GOOD_A,GOOD_B,WRONG_A,OTHER))
    return d,calls,expected


def flow(calls):
    return [row[0] for row in calls]


def codes(calls):
    return [c[1] for c in calls if c[0] == "diagnostic"]


def test_opt_in_recovers_only_exact_passage_for_b_before_a_with_single_discovery():
    d,c,expected = make_report(spans=((B,GOOD_B),(A,GOOD_A)),
                               failures={B:"no_passage",A:"timeout"})
    assert (d.action,d.review_status,d.text) == ("kept","unchanged",expected)
    assert [r[1] for r in c if r[0]=="web"] == [B,A]
    assert [r[1] for r in c if r[0]=="policy"] == [A]
    assert flow(c).count("provider") == 1
    assert codes(c) == ["local_timeout_web_passage_resolved"]


def test_recovered_passage_is_shared_between_spans_and_reused_when_correcting():
    d,c,expected = make_report(spans=((A,WRONG_A),(A,OTHER)))
    assert (d.action,d.review_status,d.text) == ("corrected","suggestion_reviewed",expected)
    assert flow(c).count("local") == flow(c).count("provider") == flow(c).count("web") == 1
    assert flow(c).count("judge") == 4
    assert flow(c).count("propose") == flow(c).count("coverage") == 1


@pytest.mark.parametrize(("kwargs","code","provider"), [
    ({"override":{"timeout_fallback_expected_edition":None}}, "local_timeout_retry_disabled", False),
    ({"requested":{}}, "local_timeout_edition_unpinned", False),
    ({"requested":{A:True}}, "local_timeout_edition_unpinned", False),
    ({"requested":{A:" "}}, "local_timeout_edition_unpinned", False),
    ({"requested":"raise"}, "local_timeout_policy_error", False),
    ({"provider_mode":"empty"}, "local_timeout_web_no_passage", True),
    ({"provider_mode":"raise"}, "local_timeout_web_provider_error", True),
    ({"web_values":{}}, "local_timeout_web_no_passage", True),
    ({"web_values":"raise"}, "local_timeout_web_error", True),
    ({"web_values":{A:evidence(A,GOOD_A,edition=OLD)}}, "local_timeout_web_wrong_edition", True),
    ({"web_values":{A:evidence(A,GOOD_A,edition=NEW+" ")}}, "local_timeout_web_wrong_edition", True),
    ({"web_values":{A:evidence(B,GOOD_A)}}, "local_timeout_web_invalid_passage", True),
    ({"web_values":{A:evidence(A,GOOD_A,authenticated=False)}}, "local_timeout_web_invalid_passage", True),
])
def test_optout_unpinned_or_no_exact_authenticated_passage_stays_closed(kwargs,code,provider):
    d,c,_ = make_report(**kwargs)
    assert (d.action,d.review_status) == ("withheld","source_unverified")
    assert (flow(c).count("provider") == 1) == provider
    assert "judge" not in flow(c) and "coverage" not in flow(c)
    assert codes(c)==[code]
    assert code not in (d.text or "")


def test_failed_web_recovery_is_not_retried_for_another_span_of_same_ref():
    d,c,_ = make_report(spans=((A,GOOD_A),(A,OTHER)),web_values={})
    assert (d.action,d.review_status) == ("withheld","source_unverified")
    assert flow(c).count("local") == flow(c).count("policy") == flow(c).count("web") == 1
    assert "judge" not in flow(c)


def test_unavailable_resolver_stops_before_search_even_with_policy():
    d,c,_ = make_report(override={"resolve_web_passage":None})
    assert (d.action,d.review_status,c) == ("withheld","documentary_resolver_missing",[])


def test_non_callable_policy_stops_before_search():
    d,c,_ = make_report(override={"timeout_fallback_expected_edition":True})
    assert (d.action,d.review_status,c) == ("withheld","documentary_timeout_policy_invalid",[])


@pytest.mark.parametrize(("local_case","code"), [
    ("other_error","local_resolver_error"),
    ("unauthenticated","local_passage_invalid"),
    ("old",None),
])
def test_not_a_local_timeout_never_triggers_web_recovery(local_case,code):
    d,c,_ = make_report(failures={A:local_case})
    assert (d.action,d.review_status) == ("withheld","source_unverified")
    assert not {"policy","provider","web","coverage"}.intersection(flow(c))
    assert codes(c)==([code] if code else [])


def test_local_contradiction_remains_bound_to_local_proof_with_web_on_other_span():
    d,c,expected = make_report(spans=((B,GOOD_B),(A,WRONG_A)),failures={B:"no_passage"},
                               web_values={A:evidence(A,WRONG_A,edition=OLD),B:PASSAGES[B]})
    assert (d.action,d.review_status,d.text) == ("corrected","suggestion_reviewed",expected)
    assert [r[1] for r in c if r[0]=="web"]==[B]
    assert not {"policy","diagnostic"}.intersection(flow(c))
    assert ("propose",NEW) in c


def test_required_scope_still_gates_recovered_passage_and_telemetry_cannot_change_decision():
    d,c,_ = make_report(coverage_allowed=False,telemetry_fails=True)
    assert (d.action,d.review_status) == ("withheld","coverage_unconfirmed")
    assert flow(c).count("provider") == flow(c).count("judge") == flow(c).count("coverage") == 1
    assert codes(c)==["local_timeout_web_passage_resolved"]
    d,_,expected = make_report(telemetry_fails=True)
    assert (d.action,d.review_status,d.text) == ("kept","unchanged",expected)


def test_semantic_nonverification_does_not_trigger_another_source_lookup():
    d,c,_ = make_report(judge_mode="nonverify")
    assert (d.action,d.review_status) == ("withheld","source_unverified")
    assert flow(c).count("web") == flow(c).count("judge") == 1
    assert "coverage" not in flow(c)


def test_documentary_conflict_preserved_and_privately_distinguished(monkeypatch):
    monkeypatch.setenv("ZOR_IKHTILAF","1")
    d,c,_ = make_report()
    assert (d.action,d.review_status) == ("withheld","configuration_documentaire_incompatible")
    assert not {"provider","web","judge"}.intersection(flow(c))
    assert codes(c)==["local_timeout_web_incompatible"]


@pytest.mark.parametrize(("label","asked","action","code"), [
    ("Muslim 2699a","muslim:2699a","kept","local_timeout_web_passage_resolved"),
    ("Muslim 2699b","muslim:2699b","withheld","local_timeout_web_invalid_passage"),
    ("Muslim 2699","muslim:2699","withheld","local_timeout_web_invalid_passage"),
])
@pytest.mark.parametrize("printed_matches_plan", [False, True])
def test_timeout_uses_canonical_exact_label_without_guessing_suffix(label,asked,action,code,printed_matches_plan):
    q = "Que dit le passage sur la recherche du savoir ?"
    printed = label if printed_matches_plan else "Muslim 2699a"
    text = printed + " indique qu’Allah facilite un chemin vers le Paradis à qui cherche le savoir."
    p = evidence("muslim:2699a", "يَلْتَمِسُ فِيهِ عِلْمًا سَهَّلَ اللَّهُ لَهُ بِهِ طَرِيقًا إِلَى الْجَنَّةِ")
    calls = []

    def local(ref):
        calls.append(("local",ref))
        raise TimeoutError("private")

    def policy(ref):
        calls.append(("policy",ref))
        return NEW

    def remote(ref,leads):
        calls.append(("web",ref))
        assert len(leads) == 1
        return p

    def judge(r,passage):
        calls.append(("judge",r.span.reference))
        assert passage == p
        return ClaimFinding(r,S.CONFORME,passage.evidence)

    d = pub.decide_web_display(q,text,manifest=SAMPLES["declared_all"],enabled=True,
        coverage_review=lambda question,answer: question == q and answer == text,
        resolve_passage=local,resolve_web_passage=remote,search_fn=lambda _:LEADS,
        outline_reviewer=lambda draft: ReviewedOutline(draft,(ClaimSpan(0,len(text),label),),True),
        judge=judge,propose=lambda _: None,normalize_hadith_labels=True,
        timeout_fallback_expected_edition=policy,
        documentary_diagnostic=lambda x: calls.append(("diag",x)))
    assert (d.action,d.review_status) == (action,"unchanged" if action == "kept" else "source_unverified")
    if action == "kept":
        assert calls == [("local",asked),("policy",asked),("web",asked),("diag",code),("judge",asked)]
    elif printed_matches_plan:
        assert calls == [("local",asked),("policy",asked),("web",asked),("diag",code)]
    else:
        # The printed 2699a disagrees with the reviewer plan; refuse before I/O.
        assert not calls
    assert (d.text == text) == (action == "kept")


def test_host_resolver_owns_publisher_policy():
    attempted = []

    def only_registered_publisher(ref, leads):
        attempted.append(ref)
        # The host's authenticated fetch provided the expected key/edition,
        # but the publisher is absent from its separately pinned registry.
        p = PASSAGES[ref]
        allowed = {"éditeur approuvé"}
        if p.evidence.source_id in allowed:
            return p
        return None

    d,c,_ = make_report(override={"resolve_web_passage":only_registered_publisher})
    assert (d.action,d.review_status) == ("withheld","source_unverified")
    assert attempted==[A] and "judge" not in flow(c)
    assert codes(c)==["local_timeout_web_no_passage"]


def test_web_review_diagnostic_is_separate_from_documentary_diagnostic():
    noticed = []
    reference_missing, recorded, _ = make_report(web_values={},
        override={"review_diagnostic": noticed.append})
    assert codes(recorded) == ["local_timeout_web_no_passage"]
    assert "judge" not in flow(recorded)
    assert noticed == ["source_missing"]

    noticed.clear()
    def expire(*_):
        raise TimeoutError("private judge error")

    judge_expired, recorded, _ = make_report(
        override={"review_diagnostic": noticed.append, "judge": expire})
    assert codes(recorded) == ["local_timeout_web_passage_resolved"]
    assert noticed == ["judge_timeout"]
    assert judge_expired == reference_missing
    assert "private judge error" not in judge_expired.text


@pytest.mark.parametrize("options", [
    {"provider_mode": "raise"},
    {"requested": {}},
    {"failures": {A: "other_error"}},
    {"failures": {A: "no_passage"}, "provider_mode": "raise"},
])
def test_web_lookup_failure_not_reported_as_source_missing(options):
    noticed = []
    d, _, _ = make_report(**options, override={"review_diagnostic": noticed.append})
    assert (d.action, d.review_status) == ("withheld", "source_unverified")
    assert noticed == []


def test_web_real_miss_survives_later_provider_failure_in_the_turn():
    noticed = []
    d, recorded, _ = make_report(spans=((A, GOOD_A), (B, GOOD_B)),
        failures={A:"no_passage", B:"other_error"}, web_values={},
        override={"review_diagnostic": noticed.append})
    assert (d.action, d.review_status) == ("withheld", "source_unverified")
    assert codes(recorded) == ["local_resolver_error"]
    assert noticed == ["source_missing"]
