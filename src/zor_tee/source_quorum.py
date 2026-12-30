"""Bounded independent provenance check for the optional semantic quorum.

The pinned local Quran path compares exact original bytes and canonical
coordinates. It neither authenticates a translation nor interprets a verse.
For other documents, an administrator must pin a separately reviewed
catalogue or supply a trusted independent provenance verifier. A digest
proves identity to the pinned bytes, never religious truth or critic expertise.
"""
from dataclasses import asdict, dataclass, replace
from pathlib import Path
import hashlib
import json
import re
from types import MappingProxyType
from typing import Optional

from . import local_quran, host_observation
from ._local_storage import read_regular
from ._textnorm import normalize
from .source_fidelity import SourceEvidence

HEX=re.compile(r"[0-9a-f]{64}",re.ASCII)
QREF=re.compile(r"quran:([1-9][0-9]{0,2}):([1-9][0-9]{0,2})(?:-([1-9][0-9]{0,2}))?",re.ASCII)
MAX_RANGE=64
MAX_CATALOGUE=2_000_000

def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf-8")).hexdigest()

def text_digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

@dataclass(frozen=True)
class SourceRequest:
    passage: host_observation.Passage
    policy_sha256: str
    @property
    def sha256(self):return digest(asdict(self))

@dataclass(frozen=True)
class GradeBinding:
    # Explicit critic record, with separate Arabic matn and grading spans
    # in the verified passage. This is source identity, not a fresh isnad
    # authentication. It is valid for numberless records as well.
    matn_start: int
    matn_end: int
    grade_start: int
    grade_end: int
    matn_sha256: str
    critic: str
    degree: str   # authentic | good | weak | fabricated

@dataclass(frozen=True)
class Attestation:
    request_sha256: str
    status: str   # verified | mismatch | unavailable
    catalogue_sha256: str  # pinned, independently reviewed catalogue or snapshot id
    grade_binding: Optional[GradeBinding] = None

def valid_grade_binding(record,passage):
    if type(record) is not GradeBinding:return False
    m0,m1,g0,g1=record.matn_start,record.matn_end,record.grade_start,record.grade_end
    if (any(type(x) is not int for x in (m0,m1,g0,g1)) or not 0<=m0<m1<=len(passage.text)
            or not 0<=g0<g1<=len(passage.text) or not (m1<=g0 or g1<=m0)
            or type(record.matn_sha256) is not str or not HEX.fullmatch(record.matn_sha256)
            or text_digest(passage.text[m0:m1])!=record.matn_sha256
            or not host_observation._text(record.critic,256) or sum(c.isalnum() for c in record.critic)<3
            or record.degree not in ("authentic","good","weak","fabricated")):
        return False
    return True


def quran_passage(snapshot,reference):
    """Return exact verses, not a translation; range joined by a newline.
    The original licensed snapshot remains verbatim on disk.
    """
    if type(snapshot) is not local_quran.LocalQuran or type(reference) is not str or len(reference)>25:
        return None
    m=QREF.fullmatch(reference)
    if not m:return None
    chapter,first=map(int,m.groups()[:2])
    last=int(m[3]) if m[3] else first
    if (m[3] and last<=first) or last-first+1>MAX_RANGE:
        return None
    verses=[]
    for v in range(first,last+1):
        p=snapshot.get(f"quran:{chapter}:{v}")
        if p is None:return None
        verses.append(p.text)
    text="\n".join(verses)
    if not host_observation._text(text,host_observation.MAX_PASSAGE):return None
    locator=f"https://tanzil.net/#{chapter}:{first}"+(f"-{last}" if last!=first else "")
    e=SourceEvidence(reference,"https://tanzil.net/",local_quran.TANZIL_EDITION,locator,text_digest(text),True)
    return host_observation.Passage(text,e)

def quran_like(passage):
    # Bare coordinates and Quran aliases cannot route around the pinned path.
    # A separately catalogued translation must not claim to be the Arabic
    # Tanzil original.
    ref=normalize(passage.evidence.reference).strip()
    edition=normalize(passage.evidence.edition)
    return (bool(re.match(r"^(?:qur'?an|coran|القران|قران)\b",ref))
            or bool(re.fullmatch(r"[0-9]{1,3}:[0-9]{1,3}(?:-[0-9]{1,3})?",ref))
            or "tanzil uthmani" in edition
            or passage.evidence.source_id.rstrip("/")=="https://tanzil.net")

def verify_quran(snapshot,passage):
    if type(passage) is not host_observation.Passage:return False
    e=passage.evidence
    if type(e) is not SourceEvidence or not host_observation._passage(passage,e.reference):return False
    expected=quran_passage(snapshot,e.reference)
    return expected is not None and expected==passage

def _unique(pairs):
    obj={}
    for k,v in pairs:
        if k in obj:raise ValueError("duplicate catalogue field")
        obj[k]=v
    return obj

class PinnedCatalogue:
    """Exact independently curated non-Quran text hashes (not grades).
    The expected digest MUST be provided by a trusted administrator, not
    computed from an unreviewed catalogue at the request boundary.
    """
    __slots__=("_records","sha256")
    def __init__(self,path,*,expected_sha256):
        if type(expected_sha256) is not str or not HEX.fullmatch(expected_sha256):
            raise ValueError("invalid expected catalogue digest")
        raw=read_regular(Path(path),MAX_CATALOGUE)
        actual=hashlib.sha256(raw).hexdigest()
        if actual!=expected_sha256:raise ValueError("catalogue digest mismatch")
        data=json.loads(raw,object_pairs_hook=_unique)
        if type(data) is not dict or set(data)!={"schema","records"} or data["schema"] not in ("zor-tee-provenance-v1","zor-tee-provenance-v2") or type(data["records"]) is not list or not 1<=len(data["records"])<=4096:
            raise ValueError("invalid catalogue")
        entries={}
        keys={"reference","source_id","edition","locator","text_sha256","evidence_id"}
        for x in data["records"]:
            if (type(x) is not dict or set(x) not in (keys,keys|{"grade"}) or not all(host_observation._text(x[k],host_observation.MAX_LABEL) for k in keys)
                    or not HEX.fullmatch(x["text_sha256"]) or x["reference"] in entries):
                raise ValueError("invalid or duplicate catalogue record")
            binding=None
            if "grade" in x:
                g=x["grade"]
                if (data["schema"]!="zor-tee-provenance-v2" or type(g) is not dict
                        or set(g)!={"matn_start","matn_end","grade_start","grade_end","matn_sha256","critic","degree"}):
                    raise ValueError("invalid grade record")
                binding=GradeBinding(**g)
                # Verify ranges/counts again against actual passage on use.
                if any(type(v) is not int for v in (binding.matn_start,binding.matn_end,binding.grade_start,binding.grade_end)):
                    raise ValueError("invalid grade offsets")
            entries[x["reference"]]=(MappingProxyType({k:x[k] for k in keys}),binding)
        object.__setattr__(self,"_records",MappingProxyType(entries))
        object.__setattr__(self,"sha256",actual)
    def __setattr__(self,k,v):raise AttributeError("catalogue is immutable")
    def __call__(self,req):
        if type(req) is not SourceRequest or not host_observation._passage(req.passage,req.passage.evidence.reference):
            raise ValueError("invalid source request")
        p=req.passage;e=p.evidence
        entry=self._records.get(e.reference)
        if entry is None or quran_like(p):
            return Attestation(req.sha256,"unavailable",self.sha256)
        r,binding=entry
        observed={"reference":e.reference,"source_id":e.source_id,"edition":e.edition,"locator":e.locator,
                  "text_sha256":text_digest(p.text),"evidence_id":e.evidence_id}
        if r!=observed or (binding is not None and not valid_grade_binding(binding,p)):
            return Attestation(req.sha256,"mismatch",self.sha256)
        return Attestation(req.sha256,"verified",self.sha256,replace(binding) if binding else None)

def attest_with_grade(passage,policy_sha256,*,quran_snapshot=None,source_verifier=None):
    """Return a fixed provenance status; caller retains its original copy."""
    if (type(passage) is not host_observation.Passage or type(passage.evidence) is not SourceEvidence
            or not host_observation._passage(passage,passage.evidence.reference)):return "source_unverified",None
    if quran_like(passage):
        if type(quran_snapshot) is not local_quran.LocalQuran:return "quran_snapshot_missing",None
        return ("verified" if verify_quran(quran_snapshot,passage) else "quran_source_mismatch"),None
    if not callable(source_verifier):return "source_verifier_missing",None
    req=SourceRequest(host_observation.Passage(passage.text,replace(passage.evidence)),policy_sha256)
    binding=req.sha256
    try:value=source_verifier(req)
    except Exception:return "provenance_review_error",None
    if (type(value) is not Attestation or value.request_sha256!=binding
            or value.status not in ("verified","mismatch","unavailable")
            or type(value.catalogue_sha256) is not str or not HEX.fullmatch(value.catalogue_sha256)):
        return "provenance_binding_unverified",None
    if value.status!="verified":return "provenance_"+value.status,None
    grade=value.grade_binding
    if grade is not None and not valid_grade_binding(grade,passage):
        return "grade_provenance_mismatch",None
    return "verified",replace(grade) if grade else None

def attest(passage,policy_sha256,*,quran_snapshot=None,source_verifier=None):
    """Status-only API for callers not reviewing a grade atom."""
    return attest_with_grade(passage,policy_sha256,quran_snapshot=quran_snapshot,source_verifier=source_verifier)[0]
