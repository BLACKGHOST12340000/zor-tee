"""Optional fail-closed proposition review before display.

The reviewer, scope decomposer and resolver are host-owned, not model output.
Hashes bind exact text and source passage, not religious truth or reviewer
independence. Missing, ambiguous, contradictory and oversized units withhold.
An attacker who controls trusted callbacks is outside this boundary.
"""
from dataclasses import dataclass, asdict, replace
import hashlib
import json
import re
from typing import Optional
from . import proposition_scope as graph, host_observation, source_quorum, independent_invariants, source_entailment, reviewed_proof
from .source_fidelity import SourceEvidence

MAX_TURN=24_000
MAX_UNITS=64
MAX_CLAIMS=128
MAX_REF=2000

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")).hexdigest()

@dataclass(frozen=True)
class UnitRequest:
    question: str
    answer: str
    start: int
    end: int
    policy_sha256: str
    @property
    def excerpt(self):return self.answer[self.start:self.end]
    @property
    def sha256(self):return digest(asdict(self))

@dataclass(frozen=True)
class Atom:
    # Exact subspan rather than rewritten claim; the reviewer sees whole context.
    start: int
    end: int
    reference: str
    # Distinguish report, adoption and rejection from truth of quoted opinion.
    stance: str
    kind: str = "claim"  # claim | hadith_grade | attribution
    matn_sha256: str = ""  # required for grade atoms in quorum mode

@dataclass(frozen=True)
class Outline:
    request_sha256: str
    atoms: tuple[Atom, ...]
    complete: bool
    nonclaim: bool=False

@dataclass(frozen=True)
class EvidenceRequest:
    unit: UnitRequest
    atom: Atom
    passage: host_observation.Passage
    @property
    def sha256(self):
        return digest(asdict(self))

@dataclass(frozen=True)
class Witness:
    # Exact support span in the already resolved edition/passage.
    start: int
    end: int
    excerpt: str

@dataclass(frozen=True)
class Judgment:
    request_sha256: str
    state: str  # supported | contradicted | unclear
    # Explicit confirmation of the stance and full proposition, not merely
    # a matching citation or shared vocabulary.
    scope_faithful: bool
    grade_status: str = "not_applicable"
    grade_authority: str = ""
    # Stronger optional contract: exact support and type of inference.
    witnesses: tuple[Witness, ...] = ()
    inference: str = ""  # direct | derived | grade | attribution

@dataclass(frozen=True)
class Result:
    status: str
    units: int
    reviewed_units: int
    atoms: int
    supported_atoms: int

def _valid_outline(r,u):
    if (type(r) is not Outline or r.request_sha256!=u.sha256 or r.complete is not True
            or type(r.nonclaim) is not bool or type(r.atoms) is not tuple or len(r.atoms)>MAX_CLAIMS):
        return False
    if r.nonclaim:
        return not r.atoms
    if not r.atoms:return False
    # Overlapping spans allowed for distinct claims, but no meaningful
    # unreviewed character gap within a claimed substantive unit.
    end=u.start
    for a in sorted(r.atoms,key=lambda x:(x.start,x.end) if type(x) is Atom else (-1,-1)):
        if (type(a) is not Atom or type(a.start) is not int or type(a.end) is not int
                or not u.start<=a.start<a.end<=u.end or not u.answer[a.start:a.end].strip()
                or type(a.reference) is not str or not a.reference.strip() or len(a.reference)>MAX_REF
                or type(a.stance) is not str or a.stance not in ("asserted","reported","adopted","rejected","conditional")
                or type(a.kind) is not str or a.kind not in ("claim","hadith_grade","attribution")
                or type(a.matn_sha256) is not str or (a.matn_sha256 and (a.kind!="hadith_grade" or not source_quorum.HEX.fullmatch(a.matn_sha256)))
                or (a.start>end and u.answer[end:a.start].strip())):
            return False
        end=max(end,a.end)
    return not u.answer[end:u.end].strip() and len(r.atoms)==len(set(r.atoms))

# A closed grade vocabulary. A single explicit categorical grade is
# required in the stronger mode. Negated, qualified or mixed grades abstain;
# there are other technical degrees and disputed judgements which the local
# contract deliberately does not attempt to collapse.
_GRADE_WORDS = {
    "authentic": re.compile(r"\b(?:sahih|authentique|authentic|sound)\b|(?<![\w])صحيح(?![\w])"),
    "good": re.compile(r"\bhasan\b|(?<![\w])حسن(?![\w])"),
    "weak": re.compile(r"\b(?:faible|weak|daif|da'if)\b|(?<![\w])ضعيف(?![\w])"),
    "fabricated": re.compile(r"\b(?:fabrique|forge|fabricated|forged|mawdu)\b|(?<![\w])موضوع(?![\w])"),
}
_GRADE_QUALIFIER=re.compile(r"\b(?:pas|non|not|never|peut-etre|possibly|may be|might be|disputed|disagree|controverse|allegedly|rather than)\b|ليس|غير صحيح|غير حسن|غير ضعيف|غير موضوع|لا يصح|لا يثبت|لم يصح|لم يثبت|ما صح|قد يكون|مختلف فيه")
def _single_grade(text):
    n=graph.norm(text)
    if _GRADE_QUALIFIER.search(n):return None
    found=[key for key,pattern in _GRADE_WORDS.items() if pattern.search(n)]
    return found[0] if len(found)==1 else None

def _witness_verified(judgment,req):
    # Evidence is bound to the full request digest, then checked by exact
    # offsets. This makes an empty/fabricated citation insufficient; it is
    # still the independent judge that decides whether the passage entails
    # the proposition, not a character comparison.
    if (type(judgment.witnesses) is not tuple or not 1<=len(judgment.witnesses)<=8
            or judgment.inference not in ("direct","derived","grade","attribution")):
        return False
    if req.atom.kind=="hadith_grade" and judgment.inference!="grade":return False
    if req.atom.kind=="attribution" and judgment.inference!="attribution":return False
    if req.atom.kind=="claim" and judgment.inference not in ("direct","derived"):return False
    if judgment.inference=="derived" and len(judgment.witnesses)<2:return False
    prev=0
    for w in judgment.witnesses:
        if (type(w) is not Witness or type(w.start) is not int or type(w.end) is not int
                or not prev<=w.start<w.end<=len(req.passage.text)
                or type(w.excerpt) is not str or len(w.excerpt)>4096
                or req.passage.text[w.start:w.end]!=w.excerpt
                or sum(c.isalnum() for c in w.excerpt)<4):
            return False
        prev=w.end
    if judgment.inference=="grade":
        # The attributed critic must be identifiable in the provided
        # passage or its trusted edition/source metadata, not invented by
        # the generator. This is a consistency check, not isnad science.
        p=req.passage
        authority=graph.norm(judgment.grade_authority)
        identity=graph.norm(" ".join((" ".join(w.excerpt for w in judgment.witnesses),p.evidence.source_id,p.evidence.edition,p.evidence.locator)))
        # A one-letter substring is not an identifiable critic. Name must
        # occur as a bounded token sequence in the actual witness or trusted
        # metadata, not elsewhere in an unrelated part of the passage.
        if sum(c.isalnum() for c in authority)<3 or not re.search(r"(?<!\w)"+re.escape(authority)+r"(?!\w)",identity):return False
        claim=req.unit.answer[req.atom.start:req.atom.end]
        claim_grade=_single_grade(claim)
        evidence_grade=_single_grade(" ".join(w.excerpt for w in judgment.witnesses))
        if claim_grade is None or evidence_grade!=claim_grade:return False
    return True

# A categorical v2 record cannot silently flatten a scoped or compound
# judgement. Preserve these cases for specialist review. Limit scanning to
# the non-matn text adjacent to the pinned grading span.
_GRADE_SCOPE_QUALIFIER=re.compile(
    r"\b(?:chaine|chain|isnad|sanad|voies?|routes?|very|tres|severely|only|seulement|partie|portion|fragment|"
    r"part|remainder|restant|remaining|combined|ensemble des|par ses|through many|not acceptable|jaddan)\b"
    r"|اسناد|سند|طرق|جدا|بمجموع|متنه مشهور|بعض|بقية|زيادة|دون|لا يصح")
def _grade_scope_categorical(req,record):
    p=req.passage.text
    left=max(0,record.grade_start-180);right=min(len(p),record.grade_end+180)
    surrounding=p[left:right]
    # Omit the narration itself, not the critical commentary surrounding it.
    lo=max(left,record.matn_start);hi=min(right,record.matn_end)
    if lo<hi:surrounding=p[left:lo]+" "+p[hi:right]
    claim=req.unit.answer[req.atom.start:req.atom.end]
    for span in (surrounding,claim):
        n=graph.norm(span)
        if _GRADE_SCOPE_QUALIFIER.search(n) or _GRADE_QUALIFIER.search(n):return False
        if len([key for key,pattern in _GRADE_WORDS.items() if pattern.search(n)])>1:return False
    return True

def _grade_record_support(judgment,req,record):
    # The witness must cover the exact narration and the exact grading
    # span from the independently pinned record. This binds the grade to
    # one matn even when no hadith number is cited.
    if (not source_quorum.valid_grade_binding(record,req.passage)
            or not _grade_scope_categorical(req,record)
            or req.atom.matn_sha256!=record.matn_sha256
            or graph.norm(judgment.grade_authority)!=graph.norm(record.critic)
            or _single_grade(req.passage.text[record.grade_start:record.grade_end])!=record.degree
            or _single_grade(req.unit.answer[req.atom.start:req.atom.end])!=record.degree):
        return False
    def covered(lo,hi):
        return any(w.start<=lo and hi<=w.end for w in judgment.witnesses)
    return covered(record.matn_start,record.matn_end) and covered(record.grade_start,record.grade_end)

def _callback_id(fn):
    # Detect accidental reuse of a bound method as well as a function. Two
    # distinct wrappers can still call the same model; this is not an
    # authentication of independence or lack of correlated errors.
    owner=getattr(fn,"__self__",None)
    method=getattr(fn,"__func__",None)
    return (id(owner),id(method)) if owner is not None and method is not None else (id(fn),)

def separate_callbacks(*hooks):
    keys=[_callback_id(fn) for fn in hooks if fn is not None]
    return len(keys)==len(set(keys))

def _scope_key(a):
    return a.start,a.end,a.stance,a.kind,a.matn_sha256

def _merged_outline(primary,secondary,unit):
    # Both decomposers receive the same text but do not see each other's
    # result. Different citations are allowed if their proposed scope,
    # position and kind agree; all cited passages must then pass both judges.
    if not _valid_outline(secondary,unit) or primary.nonclaim!=secondary.nonclaim:
        return None
    if {_scope_key(a) for a in primary.atoms}!={_scope_key(a) for a in secondary.atoms}:
        return None
    atoms=tuple(sorted(set(primary.atoms+secondary.atoms),key=lambda a:(_scope_key(a),a.reference)))
    out=Outline(unit.sha256,tuple(replace(a) for a in atoms),True,primary.nonclaim)
    return out if _valid_outline(out,unit) else None

def review(question,answer,*,policy_sha256,outline_reviewer=None,resolve_passage=None,judge=None,require_evidence_witness=False,
           require_independent_quorum=False,secondary_outline_reviewer=None,secondary_judge=None,quran_snapshot=None,source_verifier=None,proof_catalogue=None,require_reviewed_graph=False):
    """Require full independent per-unit review. No publication permission
    except when called as an additional host gate after native checks.
    A trusted decomposer can still misinterpret a proposition; this contract
    makes review omissions detectable, not semantics mathematically certain.
    """
    def stop(status,units=0,reviewed=0,atoms=0,supported=0):
        return Result(status,units,reviewed,atoms,supported)
    if type(require_evidence_witness) is not bool or type(require_independent_quorum) is not bool or type(require_reviewed_graph) is not bool:
        return stop("witness_config_invalid")
    if require_reviewed_graph:
        require_independent_quorum=True
    if proof_catalogue is not None and (not require_independent_quorum or type(proof_catalogue) not in (reviewed_proof.PinnedProofCatalogue,reviewed_proof.DualProofCatalogue)):
        return stop("graph_config_invalid")
    if type(proof_catalogue) is reviewed_proof.DualProofCatalogue and not require_reviewed_graph:
        return stop("graph_config_invalid")
    if require_reviewed_graph and proof_catalogue is None:
        return stop("graph_catalogue_missing")
    if require_independent_quorum:
        require_evidence_witness=True
        if not all(callable(x) for x in (secondary_outline_reviewer,secondary_judge)) or (source_verifier is not None and not callable(source_verifier)):
            return stop("quorum_hooks_missing")
    if not all(host_observation._text(x,MAX_TURN) for x in (question,answer)):
        return stop("invalid_input")
    if (type(policy_sha256) is not str or len(policy_sha256)!=64
            or any(c not in "0123456789abcdef" for c in policy_sha256)):
        return stop("invalid_policy")
    if not all(callable(x) for x in (outline_reviewer,resolve_passage,judge)):
        return stop("hooks_missing")
    # A single trusted function cannot be all three independent services.
    # Object identity is only an accidental-misconfiguration check, not
    # authentication of genuinely separate organizations or model weights.
    hooks=(outline_reviewer,resolve_passage,judge)
    if require_independent_quorum:hooks+=(secondary_outline_reviewer,secondary_judge,source_verifier)
    if not separate_callbacks(*hooks):
        return stop("hooks_not_separate")
    if require_independent_quorum:
        invariant=independent_invariants.inspect(answer,quran_snapshot)
        if invariant.status in ("formal_conflict","formal_budget","formal_unavailable","quran_count_conflict"):
            return stop(invariant.status)
    units,incomplete=graph.segments(answer,MAX_TURN,MAX_UNITS)
    if incomplete or not units:return stop("scope_unresolved",len(units))
    reviewed=atoms=supported=0
    cache={}
    grade_cache={}
    for unit_index,unit in enumerate(units):
        next_request=UnitRequest(question,answer,unit.start,unit.end,policy_sha256)
        try:
            outline=outline_reviewer(replace(next_request))
            if not _valid_outline(outline,next_request):
                return stop("outline_unverified",len(units),reviewed,atoms,supported)
            if require_independent_quorum:
                # Snapshot the first outline so the second callback cannot
                # mutate its object and change the comparison.
                outline=Outline(outline.request_sha256,tuple(replace(a) for a in outline.atoms),outline.complete,outline.nonclaim)
                second=secondary_outline_reviewer(replace(next_request))
                outline=_merged_outline(outline,second,next_request)
                if outline is None:
                    return stop("outline_disagreement",len(units),reviewed,atoms,supported)
            if outline.nonclaim:
                # A locally recognised conflicting or unresolved proposition
                # cannot be erased by merely labelling its unit "nonclaim".
                if (graph.relation(unit.text) is not None or not re.fullmatch(
                        r"(?:(?:bismillah|bonjour|salam|as salam alaykoum|hello|بسم الله|السلام عليكم)[.!]?|(?:sources|preuves|references|conclusion|evidence|references|ادلة|المصادر)\s*:)",
                        graph.norm(unit.text))):
                    return stop("nonclaim_conflict",len(units),reviewed,atoms,supported)
                reviewed+=1
                continue
            # Authentication assertions require an explicit grade atom, not
            # a generic whole-span acceptance. This is a cue, not an isnad
            # classifier; the independent reviewer remains responsible.
            unit_norm=graph.norm(unit.text)
            grade_context=graph.REPORT_CUE.search(unit_norm)
            if require_independent_quorum and unit_index and _single_grade(unit.text):
                # Do not silently relabel an immediately following grade of
                # the previously mentioned narration as a generic claim.
                grade_context=grade_context or graph.REPORT_CUE.search(graph.norm(units[unit_index-1].text))
            grade_cues = r"authenti|sahih|faible|weak|sound|صحيح|ضعيف|موضوع"
            if require_independent_quorum:
                grade_cues += r"|hasan|forge|fabriqu|حسن"
            if (grade_context and re.search(grade_cues,unit_norm)
                    and not any(a.kind=="hadith_grade" for a in outline.atoms)):
                return stop("grade_outline_missing",len(units),reviewed,atoms,supported)
            atoms+=len(outline.atoms)
            if atoms>MAX_CLAIMS:return stop("claim_budget",len(units),reviewed,atoms,supported)
            for a in outline.atoms:
                if a.reference not in cache:
                    p=resolve_passage(a.reference)
                    if not host_observation._passage(p,a.reference):
                        return stop("source_unverified",len(units),reviewed,atoms,supported)
                    cache[a.reference]=host_observation.Passage(p.text,replace(p.evidence))
                    if require_independent_quorum:
                        provenance,grade_record=source_quorum.attest_with_grade(cache[a.reference],policy_sha256,quran_snapshot=quran_snapshot,source_verifier=source_verifier)
                        if provenance!="verified":
                            return stop(provenance,len(units),reviewed,atoms,supported)
                        grade_cache[a.reference]=grade_record
                p=cache[a.reference]
                grade_record=grade_cache.get(a.reference)
                if require_independent_quorum and a.kind=="hadith_grade" and (grade_record is None or a.matn_sha256!=grade_record.matn_sha256):
                    return stop("grade_matn_unverified",len(units),reviewed,atoms,supported)
                canonical=EvidenceRequest(replace(next_request),replace(a),host_observation.Passage(p.text,replace(p.evidence)))
                req=EvidenceRequest(replace(next_request),replace(a),host_observation.Passage(p.text,replace(p.evidence)))
                binding=canonical.sha256
                # The validator gets its own frozen copy. Compare to digest
                # computed before invocation, not a potentially mutated input.
                value=judge(req)
                if type(value) is not Judgment or value.request_sha256!=binding or value.scope_faithful is not True:
                    return stop("binding_unverified",len(units),reviewed,atoms,supported)
                if value.state not in ("supported","contradicted","unclear"):
                    return stop("binding_unverified",len(units),reviewed,atoms,supported)
                if a.kind=="hadith_grade" and (value.grade_status!="verified"
                        or not host_observation._text(value.grade_authority,256)):
                    return stop("grade_unverified",len(units),reviewed,atoms,supported)
                if value.state!="supported":
                    # A single judge cannot pronounce a public contradiction
                    # in quorum mode; preserve a neutral abstention.
                    status="quorum_not_supported" if require_independent_quorum else "contradicted" if value.state=="contradicted" else "meaning_unverified"
                    return stop(status,len(units),reviewed,atoms,supported)
                if require_evidence_witness and not _witness_verified(value,canonical):
                    return stop("evidence_witness_unverified",len(units),reviewed,atoms,supported)
                if require_independent_quorum:
                    if a.kind=="hadith_grade" and not _grade_record_support(value,canonical,grade_record):
                        return stop("grade_record_unverified",len(units),reviewed,atoms,supported)
                    expected_inference=value.inference
                    expected_grade=graph.norm(value.grade_authority) if a.kind=="hadith_grade" else ""
                    # No first verdict/witness is passed to the second judge.
                    other=secondary_judge(EvidenceRequest(replace(next_request),replace(a),host_observation.Passage(p.text,replace(p.evidence))))
                    if (type(other) is not Judgment or other.request_sha256!=binding or other.scope_faithful is not True
                            or other.state!="supported" or other.inference!=expected_inference):
                        return stop("judge_disagreement",len(units),reviewed,atoms,supported)
                    if a.kind=="hadith_grade" and (other.grade_status!="verified" or not host_observation._text(other.grade_authority,256)
                            or graph.norm(other.grade_authority)!=expected_grade):
                        return stop("judge_grade_disagreement",len(units),reviewed,atoms,supported)
                    if not _witness_verified(other,canonical):
                        return stop("secondary_witness_unverified",len(units),reviewed,atoms,supported)
                    if a.kind=="hadith_grade" and not _grade_record_support(other,canonical,grade_record):
                        return stop("secondary_grade_record_unverified",len(units),reviewed,atoms,supported)
                    # Only an entire standalone adopted proposition. A model
                    # must not remove prior scope by selecting a shorter span.
                    if (len(units)==1 and answer[a.start:a.end].strip()==answer.strip()):
                        checked=source_entailment.compare(p.text,answer)
                        if checked.state in ("contradicted","unclear") and not (checked.family=="chain" and type(proof_catalogue) is reviewed_proof.DualProofCatalogue):
                            return stop("independent_source_"+checked.state,len(units),reviewed,atoms,supported)
                    if proof_catalogue is not None:
                        complete=len(units)==1 and answer[a.start:a.end].strip()==answer.strip()
                        if complete and type(proof_catalogue) is reviewed_proof.DualProofCatalogue:
                            def verify_bundle_source(candidate):
                                status,_=source_quorum.attest_with_grade(candidate,policy_sha256,quran_snapshot=quran_snapshot,source_verifier=source_verifier)
                                return status=="verified"
                            graph_result=proof_catalogue.compare_bundle(p,answer.strip(),a.stance,resolve_passage=resolve_passage,verify_passage=verify_bundle_source,context=question)
                        else:
                            graph_result=proof_catalogue.compare(p,answer.strip(),a.stance) if complete else reviewed_proof.Outcome("unmapped")
                        if graph_result.status in ("invalid","conflict","contradicted","unclear","insufficient_independence") or (require_reviewed_graph and graph_result.status!="supported"):
                            return stop("reviewed_graph_"+graph_result.status,len(units),reviewed,atoms,supported)
                supported+=1
            reviewed+=1
        except Exception:
            return stop("review_error",len(units),reviewed,atoms,supported)
    # For a substantive documentary reply, a whole "nonclaim" answer is
    # not a verified religious response.
    if not atoms:return stop("no_supported_proposition",len(units),reviewed,atoms,supported)
    return stop("review_complete",len(units),reviewed,atoms,supported)
