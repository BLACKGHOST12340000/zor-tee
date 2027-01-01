"""Explicit pre-display gate. Not a generator, transport, or storage layer."""
from dataclasses import dataclass, field, replace
from inspect import signature
from typing import Optional

from . import guard, host_observation, manhaj, tahqiq, context_integrity, independent_semantic, policy_anchor
from .documentary_route import NOEL_QUESTION, noel_intent
from .source_fidelity import FidelityState as State


@dataclass(frozen=True)
class DisplayDecision:
    action: str
    text: Optional[str]
    review_status: str
    # Internal host handoff, not a model assertion or a signature.
    proposition_receipt: Optional[str] = field(default=None, compare=False, repr=False)


def _proposition_receipt(question, text, policy, options):
    graph = options.get("require_reviewed_graph") is True
    quorum = options.get("require_independent_quorum") is True or graph
    witness = options.get("require_evidence_witness") is True or quorum
    proposition = options.get("require_proposition_review") is True or witness
    if not proposition:
        return None
    return independent_semantic.digest(["proposition-review-v1", question, text, policy,
                                        proposition, witness, quorum, graph])


# No draft, callback error text, or generated content in a fallback.
_FALLBACKS = {
    "fr": (
        "Le brouillon contient une affirmation contredite par la source vérifiée. "
        "Je ne l’affiche pas, car je n’ai pas pu valider une correction complète.",
        "Je ne peux pas confirmer cette réponse à partir des sources vérifiées disponibles. "
        "Je préfère ne pas présenter le brouillon comme une réponse fiable.",
    ),
    "en": (
        "A claim in the draft contradicts the verified source. I am not showing it "
        "because I could not verify a complete correction.",
        "I cannot confirm this answer from the available verified sources. "
        "I am not presenting the draft as a reliable answer.",
    ),
    "ar": (
        "في المسودة ادعاء يخالف المصدر المتحقق منه. لن أعرضها لأنني لم أتمكن من التحقق من تصحيح كامل.",
        "لا أستطيع التحقق من هذه الإجابة بالمصادر المتاحة، لذلك لن أعرض المسودة على أنها إجابة موثوقة.",
    ),
}


_LANGUAGE_REVIEW_UNSET = object()


def _language_review_configuration(mode, language, reviewer):
    if reviewer is _LANGUAGE_REVIEW_UNSET and mode == "review":
        return None
    if not callable(reviewer):
        return "language_review_missing"
    if type(language) is not str or language not in _FALLBACKS:
        return "language_invalid"
    return None


def _configuration_error(question, options):
    """Shared static prerequisites for preflight and publication."""
    if type(options["economize_review"]) is not bool:
        return "review_config_invalid"
    mode = options["mode"]
    language = options["language"]
    language_review = options["language_review"]
    require_coverage = options["require_coverage"]
    coverage_review = options["coverage_review"]
    require_proposition_review = options["require_proposition_review"]
    require_evidence_witness = options["require_evidence_witness"]
    require_independent_quorum = options["require_independent_quorum"]
    require_reviewed_graph = options["require_reviewed_graph"]
    proof_catalogue = options["proof_catalogue"]
    secondary_outline_reviewer = options["secondary_outline_reviewer"]
    secondary_judge = options["secondary_judge"]
    source_verifier = options["source_verifier"]
    atomic_outline_reviewer = options["atomic_outline_reviewer"]
    resolve_passage = options["resolve_passage"]
    atomic_judge = options["atomic_judge"]
    if type(mode) is not str or mode not in ("review", "doctrinal", "comparative"):
        return "mode_invalid"
    if mode == "doctrinal" and noel_intent(question) != "ruling":
        return "doctrinal_scope_unconfirmed"
    language_error = _language_review_configuration(mode, language, language_review)
    if language_error is not None:
        return language_error

    if require_coverage is not True:
        return "coverage_required"
    if not callable(coverage_review):
        return "coverage_review_missing"

    if any(type(flag) is not bool for flag in (require_proposition_review,require_evidence_witness,require_independent_quorum,require_reviewed_graph)):
        return "proposition_config_invalid"
    if require_reviewed_graph:
        require_independent_quorum=True
    if proof_catalogue is not None and not require_independent_quorum:
        return "proposition_graph_config_invalid"
    if require_independent_quorum:
        require_evidence_witness=True
        if not all(callable(x) for x in (secondary_outline_reviewer,secondary_judge)) or (source_verifier is not None and not callable(source_verifier)):
            return "quorum_hooks_missing"
        if not independent_semantic.separate_callbacks(atomic_outline_reviewer,resolve_passage,atomic_judge,secondary_outline_reviewer,secondary_judge,source_verifier):
            return "quorum_hooks_not_separate"
    # Quorum implies both prior gates: no flag can weaken them.
    require_proposition_review = require_proposition_review or require_evidence_witness
    if require_proposition_review:
        if not all(callable(x) for x in (atomic_outline_reviewer, atomic_judge, resolve_passage)):
            return "proposition_review_missing"
    return None


def decide_display(question: str, draft: str, *, manifest: object,
                   enabled: bool = False, language: str = "fr",
                   mode: str = "review", language_review=_LANGUAGE_REVIEW_UNSET,
                   outline_reviewer=None, resolve_passage=None,
                   judge=None, propose=None, require_coverage: bool = True,
                   coverage_review=None, normalize_hadith_labels: bool = False,
                   review_diagnostic=None, require_proposition_review: bool = False,
                   atomic_outline_reviewer=None, atomic_judge=None, require_evidence_witness: bool = False,
                   require_independent_quorum: bool = False, secondary_outline_reviewer=None,
                   secondary_judge=None, quran_snapshot=None, source_verifier=None, proof_catalogue=None, require_reviewed_graph: bool=False,
                   economize_review: bool = False) -> DisplayDecision:
    """Call before sending any bytes; the host sends only this result's text.

    Never return the draft on refusal, unavailable evidence or policy failure.
    Disabled is not an authorization to release anything from this API.
    A host must supply a separate, trusted scope reviewer for the exact
    question and final text. Fidelity checks alone cannot establish scope.
    The legacy require_coverage flag is accepted only when strictly True.
    An optional private review_diagnostic(code) receives only fixed codes
    (source_missing, judge_timeout); this does not change public decisions.
    For timeouts, the host judge must raise TimeoutError, not return NON_VERIFIE.
    """
    if enabled is not True:
        return DisplayDecision("disabled", None, "disabled")
    loc = language if type(language) is str and language in _FALLBACKS else "fr"
    contradicted, unconfirmed = _FALLBACKS[loc]
    configuration_error = _configuration_error(question, locals())
    if configuration_error is not None:
        return DisplayDecision("withheld", unconfirmed, configuration_error)
    require_independent_quorum = require_independent_quorum or require_reviewed_graph
    require_evidence_witness = require_evidence_witness or require_independent_quorum
    require_proposition_review = require_proposition_review or require_evidence_witness
    policy_before = None
    if require_proposition_review:
        try:
            policy_before = policy_anchor.policy_sha256()
        except Exception:
            return DisplayDecision("withheld", unconfirmed, "policy_unverified")
        # The native and additional checks must see the same source snapshot.
        source_cache = {}
        resolver = resolve_passage
        def resolve_once(ref):
            if ref not in source_cache:
                p=resolver(ref)
                source_cache[ref]=(host_observation.Passage(p.text,replace(p.evidence))
                                   if host_observation._passage(p,ref) else None)
            p=source_cache[ref]
            return host_observation.Passage(p.text,replace(p.evidence)) if p is not None else None
        resolve_passage=resolve_once

    def approved(action, text, status, fallback, native_review=None):
        # The precise blanket attribution contains no identifiable evidence.
        # Request a cited/reformulated proposition; generic coverage claims
        # cannot supply a missing authority. Other context review findings
        # can be resolved by the separate trusted reviewers below.
        findings=context_integrity.inspect(text).findings
        if any(f.disposition=="block" for f in findings):
            return DisplayDecision("withheld", fallback, "policy_refused")
        if any(f.code in ("unresolved_blanket_attribution", "grade_attribution_missing", "unresolved_antecedent", "budget", "scope_incomplete")
               for f in findings):
            return DisplayDecision("withheld", unconfirmed, "context_evidence_unresolved")
        if any(f.code.startswith("scope_") or f.code=="grade_or_attribution_unresolved" and f.span
               for f in findings) and not require_proposition_review:
            return DisplayDecision("withheld", unconfirmed, "proposition_review_required")
        if type(native_review) is not bool:
            verdict = guard.check(text, question)
            if not manhaj._alignment_from_check(text, question, verdict, allow_review=True):
                return DisplayDecision("withheld", fallback, "policy_refused")
            native_review = verdict.review
        if native_review and not require_proposition_review:
            return DisplayDecision("withheld", unconfirmed, "guard_review")
        # These checks only tighten the existing independent review and policies.
        if language_review is not _LANGUAGE_REVIEW_UNSET:
            try:
                language_ok = language_review(question, text, loc)
            except Exception:
                return DisplayDecision("withheld", unconfirmed, "language_review_error")
            if language_ok is not True:
                return DisplayDecision("withheld", unconfirmed, "language_unverified")
        if mode == "doctrinal":
            pieces = guard._split_sentences(text)
            if not pieces or not all(
                tahqiq.mirror(candidate, NOEL_QUESTION).conforme_avant
                for candidate in (pieces[0], text)
            ):
                return DisplayDecision("withheld", unconfirmed, "doctrinal_scope_unconfirmed")
        try:
            complete = coverage_review(question, text)
        except Exception:
            return DisplayDecision("withheld", fallback, "coverage_review_error")
        if complete is not True:
            return DisplayDecision("withheld", fallback, "coverage_unconfirmed")
        if require_proposition_review:
            result=independent_semantic.review(question,text,policy_sha256=policy_before,
                 outline_reviewer=atomic_outline_reviewer,resolve_passage=resolve_passage,judge=atomic_judge,
                 require_evidence_witness=require_evidence_witness,require_independent_quorum=require_independent_quorum,
                 secondary_outline_reviewer=secondary_outline_reviewer,secondary_judge=secondary_judge,
                 quran_snapshot=quran_snapshot,source_verifier=source_verifier,proof_catalogue=proof_catalogue,require_reviewed_graph=require_reviewed_graph)
            if result.status!="review_complete":
                return DisplayDecision("withheld", contradicted if result.status=="contradicted" else unconfirmed,
                                       "proposition_"+result.status)
            if policy_anchor.policy_sha256()!=policy_before:
                return DisplayDecision("withheld",unconfirmed,"policy_drift")
            receipt = _proposition_receipt(question, text, policy_before, {
                "require_proposition_review": require_proposition_review,
                "require_evidence_witness": require_evidence_witness,
                "require_independent_quorum": require_independent_quorum,
                "require_reviewed_graph": require_reviewed_graph,
            })
            return DisplayDecision(action, text, status, proposition_receipt=receipt)
        return DisplayDecision(action, text, status)

    try:
        observation = host_observation.observe_turn(
            question, draft, manifest=manifest, enabled=True,
            outline_reviewer=outline_reviewer, resolve_passage=resolve_passage,
            judge=judge, propose=propose, normalize_hadith_labels=normalize_hadith_labels,
            review_diagnostic=review_diagnostic,
            **({"short_circuit": True} if economize_review else {}),
        )
        review = observation.diagnostic
        if review is None:
            return DisplayDecision("withheld", unconfirmed, observation.status)
        fallback = contradicted if State.CONTRADICTOIRE in review.before else unconfirmed
        if (review.status == "suggestion_reviewed" and review.suggestion is not None
                and review.after and all(s is State.CONFORME for s in review.after)):
            # Native review_once already ran Guard and Minhāj on these exact bytes.
            from .targeted_revision import RevisionResult
            return approved("corrected", review.suggestion, review.status, fallback,
                            review.guard_review if type(review) is RevisionResult else None)
        if review.status == "unchanged" and review.before and all(s is State.CONFORME for s in review.before):
            # Native observation does not apply these policy checks to unchanged text.
            return approved("kept", draft, review.status, fallback)
        return DisplayDecision("withheld", fallback, review.status)
    except Exception:
        return DisplayDecision("withheld", unconfirmed, "review_error")


_DISPLAY_SIGNATURE = signature(decide_display)


def review_preflight(question, review):
    """Fixed refusal reason or None; no reviewer or generator is executed."""
    if type(review) is not dict or "enabled" in review:
        return "review_config_invalid"
    try:
        bound = _DISPLAY_SIGNATURE.bind(question, None, enabled=True, **review)
    except TypeError:
        return "review_config_invalid"
    bound.apply_defaults()
    options = bound.arguments
    error = _configuration_error(question, options)
    if error is not None:
        return error
    from . import reviewed_proof
    graph = options["require_reviewed_graph"]
    quorum = options["require_independent_quorum"] or graph
    proposition = options["require_proposition_review"] or options["require_evidence_witness"] or quorum
    proof = options["proof_catalogue"]
    if (proof is not None and (not quorum or type(proof) not in
            (reviewed_proof.PinnedProofCatalogue, reviewed_proof.DualProofCatalogue))
            or type(proof) is reviewed_proof.DualProofCatalogue and not graph):
        return "proposition_graph_config_invalid"
    if graph and proof is None:
        return "proposition_graph_catalogue_missing"
    if proposition and not independent_semantic.separate_callbacks(
            options["atomic_outline_reviewer"], options["resolve_passage"], options["atomic_judge"]):
        return "proposition_hooks_not_separate"
    setup = host_observation._setup_diagnostic(
        options["manifest"], options["normalize_hadith_labels"],
        options["outline_reviewer"], options["resolve_passage"],
        options["judge"], options["propose"])
    return setup.status if setup is not None else None


@dataclass(frozen=True)
class WebLead:
    """Discovery data only; this is not a passage or an attestation."""
    url: str
    excerpt: str


def decide_web_display(question: str, draft: str, *, manifest: object,
                       coverage_review, resolve_web_passage,
                       enabled: bool = False, language: str = "fr",
                       mode: str = "review", language_review=_LANGUAGE_REVIEW_UNSET,
                       outline_reviewer=None, resolve_passage=None, search_fn=None,
                       judge=None, propose=None,
                       normalize_hadith_labels: bool = False,
                       timeout_fallback_expected_edition=None,
                       documentary_diagnostic=None, review_diagnostic=None,
                       require_proposition_review: bool = False,
                       atomic_outline_reviewer=None, atomic_judge=None, require_evidence_witness: bool = False,
                   require_independent_quorum: bool = False, secondary_outline_reviewer=None,
                   secondary_judge=None, quran_snapshot=None, source_verifier=None, proof_catalogue=None, require_reviewed_graph: bool=False) -> DisplayDecision:
    """Review a draft for a host, with documentary Web search on local misses.

    The trusted host's resolve_web_passage(reference, leads) opens and
    independently attests the exact passage; it must not attest a snippet.
    The optional administrator callback timeout_fallback_expected_edition(ref)
    returns the exact requested edition from trusted host policy, or None to
    refuse a Web retry. It is consulted only after a local TimeoutError;
    never derive it from the draft, a lead or the resolver's returned edition.
    The Web resolver remains responsible for publisher/source policy.
    documentary_diagnostic reports discovery/fallback; review_diagnostic
    reports review-stage misses and judge timeouts. Both are private, receive
    fixed codes only, and cannot change publication on error. The independent
    coverage reviewer is mandatory. Serve only decision.text.
    """
    if enabled is not True:
        return DisplayDecision("disabled", None, "disabled")

    loc = language if type(language) is str and language in _FALLBACKS else "fr"
    if not callable(coverage_review):
        return DisplayDecision("withheld", _FALLBACKS[loc][1], "coverage_review_missing")
    if not callable(resolve_web_passage) or (resolve_passage is not None and not callable(resolve_passage)):
        return DisplayDecision("withheld", _FALLBACKS[loc][1], "documentary_resolver_missing")

    if (timeout_fallback_expected_edition is not None
            and not callable(timeout_fallback_expected_edition)):
        return DisplayDecision("withheld", _FALLBACKS[loc][1], "documentary_timeout_policy_invalid")

    leads = None
    incompatible = False
    discovery_status = None
    known_missing = False

    def diagnose(code):
        if callable(documentary_diagnostic):
            try:
                documentary_diagnostic(code)
            except Exception:
                # Telemetry is not a source of evidence and may be offline.
                pass

    def missing():
        nonlocal known_missing
        known_missing = True
        return None

    def resolve_web(ref):
        nonlocal leads, incompatible, discovery_status
        if leads is None:
            from . import web_fallback

            # No private draft or validator goes to the discovery layer.
            # Cache the absence as well as success, for this decision only.
            leads = ()
            result = web_fallback.fallback(question, search_fn=search_fn, documentary_only=True)
            discovery_status = result.statut
            incompatible = discovery_status == "configuration_documentaire_incompatible"
            leads = tuple(dict.fromkeys(
                WebLead(hit["url"], hit["content"]) for hit in result.filtered_results
            ))
        return resolve_web_passage(ref, leads) if leads else None

    def resolve_after_timeout(ref):
        if timeout_fallback_expected_edition is None:
            diagnose("local_timeout_retry_disabled")
            return None
        try:
            edition = timeout_fallback_expected_edition(ref)
        except Exception:
            diagnose("local_timeout_policy_error")
            return None
        if not host_observation._text(edition, host_observation.MAX_LABEL):
            diagnose("local_timeout_edition_unpinned")
            return None
        try:
            passage = resolve_web(ref)
        except Exception:
            diagnose("local_timeout_web_error")
            return None
        if passage is None:
            if incompatible:
                diagnose("local_timeout_web_incompatible")
                return None
            if discovery_status == "erreur_fournisseur":
                diagnose("local_timeout_web_provider_error")
                return None
            diagnose("local_timeout_web_no_passage")
            return missing()
        if not host_observation._passage(passage, ref):
            diagnose("local_timeout_web_invalid_passage")
            return None
        if passage.evidence.edition != edition:
            diagnose("local_timeout_web_wrong_edition")
            return None
        # observe_turn caches the outcome per exact reference across both
        # reviews. This is an alternate route to a passage, not authorization
        # to publish or to substitute contrary evidence after a verdict.
        diagnose("local_timeout_web_passage_resolved")
        return passage

    def resolve(ref):
        try:
            passage = resolve_passage(ref) if resolve_passage is not None else None
        except TimeoutError:
            return resolve_after_timeout(ref)
        except Exception:
            diagnose("local_resolver_error")
            return None
        if passage is not None:
            if callable(documentary_diagnostic) and not host_observation._passage(passage, ref):
                diagnose("local_passage_invalid")
            return passage
        passage = resolve_web(ref)
        if passage is None and not incompatible and discovery_status != "erreur_fournisseur":
            return missing()
        return passage

    def review_event(code):
        # A failed/disabled lookup is not a successful search with no passage.
        if code != "source_missing" or known_missing:
            review_diagnostic(code)

    decision = decide_display(
        question, draft, manifest=manifest, enabled=True, language=language,
        mode=mode, language_review=language_review, outline_reviewer=outline_reviewer,
        resolve_passage=resolve, judge=judge, propose=propose, require_coverage=True,
        coverage_review=coverage_review, normalize_hadith_labels=normalize_hadith_labels,
        review_diagnostic=review_event if callable(review_diagnostic) else None,
        require_proposition_review=require_proposition_review,
        atomic_outline_reviewer=atomic_outline_reviewer, atomic_judge=atomic_judge,
        require_evidence_witness=require_evidence_witness, require_independent_quorum=require_independent_quorum,
        secondary_outline_reviewer=secondary_outline_reviewer, secondary_judge=secondary_judge,
        quran_snapshot=quran_snapshot,source_verifier=source_verifier,proof_catalogue=proof_catalogue,require_reviewed_graph=require_reviewed_graph,
    )
    if incompatible and decision.action == "withheld" and decision.review_status == "source_unverified":
        return DisplayDecision(decision.action, decision.text, "configuration_documentaire_incompatible")
    return decision
