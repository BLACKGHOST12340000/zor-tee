"""Independently curated, pinned source-to-logic mappings.

This is NOT a language model, a theological ontology, or a new source of
religious authority. Only an administrator-reviewed catalogue can supply
semantic mappings. Hashes bind bytes and exact mapped phrasings, not truth.
Inference is deterministic, signed, bounded, and never grants publication.
"""
import hashlib,json,re,unicodedata
from pathlib import Path
from dataclasses import dataclass
from types import MappingProxyType
from collections import defaultdict,deque
from itertools import product
from . import source_quorum as q, host_observation as h, source_entailment
from ._local_storage import read_regular

HEX=re.compile(r"[0-9a-f]{64}",re.ASCII)
LIT=re.compile(r"!?[a-z][a-z0-9_]{0,31}:[a-z][a-z0-9_]{0,31}",re.ASCII)
STANCES=("asserted","adopted","reported","rejected","conditional")
MAX_RECORDS=2048;MAX_GRAPH=512;MAX_CLAIMS=512;MAX_BYTES=4_000_000
def text_hash(t):return hashlib.sha256(t.encode("utf-8")).hexdigest()
def _unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate proof key")
        d[k]=v
    return d
def _lit(v):return type(v) is str and LIT.fullmatch(v) is not None
def _hex(v):return type(v) is str and HEX.fullmatch(v) is not None
def _op(v):return v[1:] if v.startswith("!") else "!"+v
@dataclass(frozen=True)
class Node:
    premises:tuple
    conclusion:str
    start:int
    end:int
    span_sha256:str
@dataclass(frozen=True)
class Entry:
    reference:str
    source_id:str
    edition:str
    locator:str
    evidence_id:str
    text_sha256:str
    nodes:tuple
    claims:object
@dataclass(frozen=True)
class Outcome:
    status:str
    witnesses:tuple=()
    derived:int=0
class PinnedProofCatalogue:
    __slots__=("_entries","sha256")
    def __setattr__(self,k,v):raise AttributeError("catalogue read-only")
    def __init__(self,path,*,expected_sha256):
        if not _hex(expected_sha256):raise ValueError("invalid expected digest")
        raw=read_regular(Path(path),MAX_BYTES)
        if hashlib.sha256(raw).hexdigest()!=expected_sha256:raise ValueError("proof catalogue digest mismatch")
        data=json.loads(raw,object_pairs_hook=_unique)
        if type(data) is not dict or set(data)!={"schema","records"} or data["schema"]!="zor-tee-reviewed-proof-v1" or type(data["records"]) is not list or not 1<=len(data["records"])<=MAX_RECORDS:raise ValueError("invalid proof catalogue")
        entries={};keys={"reference","source_id","edition","locator","evidence_id","text_sha256"}
        for item in data["records"]:
            if type(item) is not dict or set(item)!=keys|{"nodes","claims"} or not all(h._text(item[k],h.MAX_LABEL) for k in keys) or not _hex(item["text_sha256"]) or item["reference"] in entries:raise ValueError("invalid proof record")
            if type(item["nodes"]) is not list or not 1<=len(item["nodes"])<=MAX_GRAPH or type(item["claims"]) is not list or not 1<=len(item["claims"])<=MAX_CLAIMS:raise ValueError("invalid graph bounds")
            nodes=[];seen=set()
            for n in item["nodes"]:
                if type(n) is not dict or set(n)!={"premises","conclusion","start","end","span_sha256"} or type(n["premises"]) is not list or len(n["premises"])>8 or not all(_lit(v) for v in n["premises"]) or not _lit(n["conclusion"]) or not _hex(n["span_sha256"]) or type(n["start"]) is not int or type(n["end"]) is not int or not 0<=n["start"]<n["end"]<=h.MAX_PASSAGE:raise ValueError("invalid proof node")
                a=Node(tuple(n["premises"]),n["conclusion"],n["start"],n["end"],n["span_sha256"])
                if len(set(a.premises))!=len(a.premises) or a in seen:raise ValueError("duplicate proof node/premise")
                seen.add(a);nodes.append(a)
            claims={}
            for c in item["claims"]:
                if type(c) is not dict or set(c)!={"text_sha256","stance","literal"} or not _hex(c["text_sha256"]) or c["stance"] not in STANCES or not _lit(c["literal"]):raise ValueError("invalid claim mapping")
                k=(c["text_sha256"],c["stance"])
                if k in claims:raise ValueError("duplicate claim mapping")
                claims[k]=c["literal"]
            entries[item["reference"]]=Entry(**{k:item[k] for k in keys},nodes=tuple(nodes),claims=MappingProxyType(claims))
        object.__setattr__(self,"_entries",MappingProxyType(entries));object.__setattr__(self,"sha256",expected_sha256)
    def compare(self,passage,claim,stance):
        try:
            if type(passage) is not h.Passage or not h._passage(passage,passage.evidence.reference) or type(claim) is not str or not claim or len(claim)>24000 or stance not in STANCES:return Outcome("invalid")
            e=passage.evidence;entry=self._entries.get(e.reference)
            if entry is None:return Outcome("unmapped")
            if (e.source_id,e.edition,e.locator,e.evidence_id,text_hash(passage.text))!=(entry.source_id,entry.edition,entry.locator,entry.evidence_id,entry.text_sha256):return Outcome("invalid")
            for node in entry.nodes:
                if not node.end<=len(passage.text) or text_hash(passage.text[node.start:node.end])!=node.span_sha256:return Outcome("invalid")
            target=entry.claims.get((text_hash(claim),stance))
            if target is None:return Outcome("unmapped")
            # Fixed point with no contraposition or inference from absence.
            # On any contradiction, suspend: a catalogue may itself conflict.
            proof={};pending=deque();waiting=defaultdict(list);missing=[]
            for i,node in enumerate(entry.nodes):
                missing.append(len(node.premises))
                if not node.premises:
                    if node.conclusion not in proof:proof[node.conclusion]=(i,());pending.append(node.conclusion)
                else:
                    for pre in node.premises:waiting[pre].append(i)
            def collect(v):
                seen=set();indices=set();todo=[v]
                while todo:
                    x=todo.pop()
                    if x in seen:continue
                    seen.add(x);i,pre=proof[x];indices.add(i);todo.extend(pre)
                return indices
            def witnesses(indices):return tuple((entry.nodes[i].start,entry.nodes[i].end) for i in sorted(indices))
            while pending:
                v=pending.popleft()
                if _op(v) in proof:return Outcome("conflict",witnesses(collect(v)|collect(_op(v))),len(proof))
                for i in waiting[v]:
                    missing[i]-=1
                    if not missing[i]:
                        node=entry.nodes[i]
                        if node.conclusion not in proof:proof[node.conclusion]=(i,node.premises);pending.append(node.conclusion)
            if target in proof:return Outcome("supported",witnesses(collect(target)),len(proof))
            if _op(target) in proof:return Outcome("contradicted",witnesses(collect(_op(target))),len(proof))
            return Outcome("unclear",(),len(proof))
        except Exception:return Outcome("invalid")

class PinnedLineageCatalogue:
    """Optional pinned source dependency graph. Disjoint means declared only.
    All source leaves are bound to actual source text hashes. No identity,
    authenticity, or reliability of the declarations is certified.
    """
    __slots__=("_closures","_bindings","_digests","sha256")
    def __setattr__(self,k,v):raise AttributeError("lineage read-only")
    def __init__(self,path,*,expected_sha256):
        raw=read_regular(Path(path),MAX_BYTES)
        if not _hex(expected_sha256) or hashlib.sha256(raw).hexdigest()!=expected_sha256:raise ValueError("lineage pin")
        data=json.loads(raw,object_pairs_hook=_unique)
        if type(data) is not dict or set(data)!={"schema","records","bindings"} or data["schema"]!="zor-tee-lineage-v1" or type(data["records"]) is not list or not 1<=len(data["records"])<=512 or type(data["bindings"]) is not dict or not 1<=len(data["bindings"])<=32:raise ValueError("lineage shape")
        records={}
        for r in data["records"]:
            if (type(r) is not dict or set(r)!={"id","digest","parents","complete"} or not h._text(r["id"],256) or r["id"] in records or not _hex(r["digest"]) or r["complete"] is not True or type(r["parents"]) is not list or len(r["parents"])>16 or not all(h._text(x,256) for x in r["parents"]) or len(set(r["parents"]))!=len(r["parents"])):raise ValueError("lineage record")
            records[r["id"]]=r
        bindings=data["bindings"]
        if not all(h._text(ref,h.MAX_LABEL) and type(k) is str and k in records for ref,k in bindings.items()):raise ValueError("lineage binding")
        # Topological fixed point: missing parent/cycle is rejected, not a root.
        closures={};remaining=set(records)
        while remaining:
            ready=[k for k in remaining if all(x in closures for x in records[k]["parents"])]
            if not ready:raise ValueError("lineage missing or cyclic")
            for k in ready:
                r=records[k];tokens={("node",k),("hash",r["digest"])}
                for parent in r["parents"]:tokens.update(closures[parent])
                closures[k]=frozenset(tokens);remaining.remove(k)
        object.__setattr__(self,"_closures",MappingProxyType(closures))
        object.__setattr__(self,"_bindings",MappingProxyType(bindings.copy()))
        object.__setattr__(self,"_digests",MappingProxyType({k:r["digest"] for k,r in records.items()}))
        object.__setattr__(self,"sha256",expected_sha256)
    def validate(self,entries):
        return set(entries)==set(self._bindings) and all(e.text_sha256==self._digests[self._bindings[ref]] for ref,e in entries.items())
    def evidence(self,ref):return self._closures[self._bindings[ref]]

def _relevant_nodes(nodes,target):
    # Reverse dependency closure includes every possible premise of the target.
    # This avoids exhausting the independence budget on unrelated alternatives.
    by_conclusion=defaultdict(list)
    for i,n in enumerate(nodes):by_conclusion[n.conclusion].append(i)
    seen=set();indices=set();pending=[target]
    while pending:
        literal=pending.pop()
        if literal in seen:continue
        seen.add(literal)
        for i in by_conclusion[literal]:
            indices.add(i);pending.extend(nodes[i].premises)
    return sorted(indices)

def _span_tokens(text):
    # This is a conservative duplicate-evidence heuristic, not semantic
    # equivalence or a finding of plagiarism. Normalize spacing, punctuation,
    # accents and formatting. Retain the immutable original for verification.
    plain=unicodedata.normalize("NFKD",text).casefold()
    plain="".join(c for c in plain if unicodedata.category(c) not in ("Mn","Me","Cf") and c!="ـ")
    words=re.findall(r"[^\W_]+",plain,flags=re.UNICODE)
    if not words:return frozenset({("span","empty")})
    tokens={("span",text_hash(" ".join(words)))}
    # A shared run of eight words also catches an embedded copied quotation.
    tokens.update(("shingle",text_hash(" ".join(words[i:i+8]))) for i in range(len(words)-7))
    return frozenset(tokens)

def _independent_witness(nodes,refs,lineage,target,*,spans=None):
    # Keep minimal provenance sets and a corresponding witness for every path.
    # Supersets cannot help construct disjoint alternatives. Explicit budgets
    # force abstention instead of declaring independence when enumeration fails.
    relevant=_relevant_nodes(nodes,target)
    extra={}
    if spans is not None:
        # Explicit resource budget: cannot silently treat unchecked spans as independent.
        if sum(len(spans[i]) for i in relevant)>2_000_000:return None
        total=0
        for i in relevant:
            extra[i]=_span_tokens(spans[i]);total+=len(extra[i])
            if total>100000:return None
    own={i:lineage.evidence(refs[i])|extra.get(i,frozenset()) for i in relevant}
    proofs=defaultdict(dict);changed=True;budget=0
    while changed:
        changed=False
        for i in relevant:
            n=nodes[i]
            budget+=1
            if budget>250000:return None
            if any(not proofs[p] for p in n.premises):continue
            groups=[tuple(proofs[p].items()) for p in n.premises]
            combinations=1
            for paths in groups:combinations*=len(paths)
            if combinations>256:return None
            for branch in product(*groups):
                budget+=1
                if budget>250000:return None
                provenance=own[i].union(*(x[0] for x in branch))
                witnesses=frozenset({i}).union(*(x[1] for x in branch))
                dest=proofs[n.conclusion]
                if any(old<=provenance for old in dest):continue
                for old in [old for old in dest if provenance<old]:del dest[old]
                dest[provenance]=witnesses;changed=True
                if len(dest)>16:return None
        candidates=list(proofs[target].items())
        for i,(a,wa) in enumerate(candidates):
            for b,wb in candidates[i+1:]:
                if not a&b:return wa|wb
    return None

def premise_rule_sha256(reference,text_sha256,node):
    """Stable binding of a reviewed rule to a source and exact quoted span."""
    if type(node) is not Node or not h._text(reference,h.MAX_LABEL) or not _hex(text_sha256):
        raise ValueError("rule identity")
    return q.digest(dict(schema="zor-tee-premise-rule-v1",reference=reference,text_sha256=text_sha256,
                         premises=sorted(node.premises),conclusion=node.conclusion,start=node.start,
                         end=node.end,span_sha256=node.span_sha256))

class PinnedPremiseAudit:
    """Optional third curated review of claim mapping and relevant rules.
    An independently obtained pin is necessary, but not proof of expertise,
    source independence, or the truth of an annotation. No model can add an
    approval at runtime. The exact question binds context, not its semantics.
    """
    __slots__=("_claims","_rules","context_sha256","sha256")
    def __setattr__(self,k,v):raise AttributeError("premise audit read-only")
    def __init__(self,path,*,expected_sha256):
        raw=read_regular(Path(path),MAX_BYTES)
        if not _hex(expected_sha256) or hashlib.sha256(raw).hexdigest()!=expected_sha256:
            raise ValueError("premise audit pin")
        data=json.loads(raw,object_pairs_hook=_unique)
        if (type(data) is not dict or set(data)!={"schema","context_sha256","claims","rules"}
            or data["schema"]!="zor-tee-premise-audit-v1" or not _hex(data["context_sha256"])
            or type(data["claims"]) is not list or not 1<=len(data["claims"])<=MAX_CLAIMS
            or type(data["rules"]) is not list or not 1<=len(data["rules"])<=2048):
            raise ValueError("premise audit shape")
        claims={};rules={}
        for c in data["claims"]:
            if (type(c) is not dict or set(c)!={"text_sha256","stance","literal"} or not _hex(c["text_sha256"])
                or c["stance"] not in STANCES or (c["literal"] is not None and not _lit(c["literal"]))):
                raise ValueError("premise audit claim")
            k=(c["text_sha256"],c["stance"])
            if k in claims:raise ValueError("duplicate audited claim")
            claims[k]=c["literal"]
        for r in data["rules"]:
            if (type(r) is not dict or set(r)!={"rule_sha256","state"} or not _hex(r["rule_sha256"])
                or r["state"] not in ("approved","rejected","unclear") or r["rule_sha256"] in rules):
                raise ValueError("premise audit rule")
            rules[r["rule_sha256"]]=r["state"]
        object.__setattr__(self,"_claims",MappingProxyType(claims))
        object.__setattr__(self,"_rules",MappingProxyType(rules))
        object.__setattr__(self,"context_sha256",data["context_sha256"])
        object.__setattr__(self,"sha256",expected_sha256)

    def check(self,*,context,key,target,nodes,refs,entries):
        if not h._text(context,24000) or text_hash(context)!=self.context_sha256:
            return "premise_audit_context_mismatch"
        wanted=self._claims.get(key)
        if wanted is None:return "premise_audit_unreviewed"
        if wanted!=target:return "premise_audit_disagreement"
        relevant=set(_relevant_nodes(nodes,target))|set(_relevant_nodes(nodes,_op(target)))
        if not relevant:return "premise_audit_unreviewed"
        states={self._rules.get(premise_rule_sha256(refs[i],entries[refs[i]].text_sha256,nodes[i])) for i in relevant}
        if "rejected" in states:return "premise_audit_disagreement"
        if states!={"approved"}:return "premise_audit_unreviewed"
        return "approved"

class DualProofCatalogue:
    """One closed, administrator-selected bundle of independently curated sources.
    Two pins do not prove independent authorship. Disagreement fails closed.
    All sources are checked, including sources omitted by the two model judges.
    """
    __slots__=("_a","_b","_lineage","_premise_audit","_require_source_entailment","sha256")
    def __setattr__(self,k,v):raise AttributeError("catalogue read-only")
    def __init__(self,primary,secondary,*,lineage=None,premise_audit=None,require_source_entailment=False):
        if type(primary) is not PinnedProofCatalogue or type(secondary) is not PinnedProofCatalogue or primary.sha256==secondary.sha256:raise ValueError("two distinct pins required")
        if not 1<=len(primary._entries)<=32 or set(primary._entries)!=set(secondary._entries):raise ValueError("closed source bundle mismatch")
        if sum(len(e.nodes) for e in primary._entries.values())>2048 or sum(len(e.nodes) for e in secondary._entries.values())>2048:raise ValueError("bundle node budget")
        if lineage is not None and (type(lineage) is not PinnedLineageCatalogue or not lineage.validate(primary._entries) or not lineage.validate(secondary._entries)):raise ValueError("lineage source binding mismatch")
        if type(require_source_entailment) is not bool:raise ValueError("invalid source entailment requirement")
        if premise_audit is not None and (type(premise_audit) is not PinnedPremiseAudit or premise_audit.sha256 in (primary.sha256,secondary.sha256,getattr(lineage,"sha256",None))):raise ValueError("separate premise audit pin required")
        object.__setattr__(self,"_a",primary);object.__setattr__(self,"_b",secondary);object.__setattr__(self,"_lineage",lineage)
        object.__setattr__(self,"_premise_audit",premise_audit)
        object.__setattr__(self,"_require_source_entailment",require_source_entailment)
        object.__setattr__(self,"sha256",text_hash(primary.sha256+secondary.sha256+(lineage.sha256 if lineage else "")+("premise-audit:"+premise_audit.sha256 if premise_audit else "")+("source-entailment-required" if require_source_entailment else "")))
    def compare_bundle(self,passage,claim,stance,*,resolve_passage,verify_passage,context=None):
        try:
            if type(passage) is not h.Passage or not h._passage(passage,passage.evidence.reference) or type(claim) is not str or not claim or len(claim)>24000 or stance not in STANCES:return Outcome("invalid")
            if passage.evidence.reference not in self._a._entries:return Outcome("unmapped")
            key=(text_hash(claim),stance);targets=set();nodes=[];span_refs=[];spans=[];source_texts=[]
            for ref,a in self._a._entries.items():
                b=self._b._entries[ref]
                def meta(e):return (e.source_id,e.edition,e.locator,e.evidence_id,e.text_sha256)
                # Compare reviewed semantics, not byte order alone.
                def semantic(e):
                    return {(frozenset(n.premises),n.conclusion,n.start,n.end,n.span_sha256) for n in e.nodes}
                if meta(a)!=meta(b) or semantic(a)!=semantic(b) or dict(a.claims)!=dict(b.claims):return Outcome("catalogue_disagreement")
                p=passage if ref==passage.evidence.reference else resolve_passage(ref)
                if not h._passage(p,ref) or verify_passage(p) is not True:return Outcome("bundle_source_unverified")
                if (p.evidence.source_id,p.evidence.edition,p.evidence.locator,p.evidence.evidence_id,text_hash(p.text))!=meta(a):return Outcome("bundle_source_unverified")
                source_texts.append(p.text)
                for n in a.nodes:
                    if n.end>len(p.text) or text_hash(p.text[n.start:n.end])!=n.span_sha256:return Outcome("invalid")
                    nodes.append(n);span_refs.append(ref);spans.append(p.text[n.start:n.end])
                if key in a.claims:targets.add(a.claims[key])
            # Source bytes are already verified, independently of catalogue
            # literals. Do not treat opaque grammar as a positive verdict.
            direct=source_entailment.compare_sources(source_texts,claim)
            if direct.state=="not_applicable":
                # Preserve the older single-document veto if a mixed bundle
                # is outside the closed multi-document grammar.
                fallback=source_entailment.compare(passage.text,claim)
                if self._require_source_entailment:
                    if fallback.state=="contradicted":return Outcome("text_contradicted")
                    return Outcome("text_unavailable")
                direct=fallback
            if direct.state in ("contradicted","unclear","conflict"):
                return Outcome("text_"+direct.state)
            if self._require_source_entailment and direct.state!="supported":
                return Outcome("text_unavailable")
            if not targets:return Outcome("unmapped")
            if len(targets)!=1:return Outcome("catalogue_disagreement")
            target=next(iter(targets))
            if self._premise_audit is not None:
                status=self._premise_audit.check(context=context,key=key,target=target,nodes=nodes,refs=span_refs,entries=self._a._entries)
                if status!="approved":return Outcome(status)
            proof={};pending=deque();waiting=defaultdict(list);missing=[]
            for i,n in enumerate(nodes):
                missing.append(len(n.premises))
                if not n.premises:
                    if n.conclusion not in proof:proof[n.conclusion]=(i,());pending.append(n.conclusion)
                else:
                    for pre in n.premises:waiting[pre].append(i)
            def collect(v):
                seen=set();indices=set();todo=[v]
                while todo:
                    x=todo.pop()
                    if x in seen:continue
                    seen.add(x);i,pre=proof[x];indices.add(i);todo.extend(pre)
                return indices
            def witnesses(indices):return tuple((span_refs[i],nodes[i].start,nodes[i].end) for i in sorted(indices))
            while pending:
                v=pending.popleft()
                if _op(v) in proof:return Outcome("conflict",witnesses(collect(v)|collect(_op(v))),len(proof))
                for i in waiting[v]:
                    missing[i]-=1
                    if not missing[i]:
                        n=nodes[i]
                        if n.conclusion not in proof:proof[n.conclusion]=(i,n.premises);pending.append(n.conclusion)
            if target in proof:
                if self._lineage is not None:
                    independent=_independent_witness(nodes,span_refs,self._lineage,target,spans=spans)
                    if independent is None:return Outcome("insufficient_independence",(),len(proof))
                    return Outcome("supported",witnesses(independent),len(proof))
                return Outcome("supported",witnesses(collect(target)),len(proof))
            if _op(target) in proof:
                if direct.state=="supported":return Outcome("text_graph_disagreement",(),len(proof))
                if self._lineage is not None:
                    independent=_independent_witness(nodes,span_refs,self._lineage,_op(target),spans=spans)
                    if independent is None:return Outcome("insufficient_independence",(),len(proof))
                    return Outcome("contradicted",witnesses(independent),len(proof))
                return Outcome("contradicted",witnesses(collect(_op(target))),len(proof))
            return Outcome("unclear",(),len(proof))
        except Exception:return Outcome("invalid")
