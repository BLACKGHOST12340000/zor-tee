"""Independent, bounded entailment checks against already verified source bytes.

The closed grammars cover scalar values, masses, and explicit approval-chain
premises. No model-generated translation/normal form is trusted. Unrecognised
phrasing remains outside the checker, never an approval or doctrinal verdict.
"""
from dataclasses import dataclass
from fractions import Fraction
from collections import deque,defaultdict
import re
from . import proposition_scope as scope

MAX_INPUT=12_000
MAX_CLAUSES=256
N=r"(?P<n>[0-9]{1,12}(?:[.,][0-9]{1,6})?)"
ID=r"(?P<id>[a-z0-9_-]{1,32})"
UNITS=r"(?P<u>g|kg|grammes?|grams?|kilogrammes?|kilograms?|غراما?|كيلوغراما?)"
@dataclass(frozen=True)
class EvidenceCheck:
    state:str
    family:str=""
    witnesses:tuple=()

def _norm(t):
    return scope.norm(t).rstrip(". ").replace("’","'")
def _single(t):
    # A question, quote, preceding attribution or conditional sentence
    # is not safely a standalone adopted claim.
    if type(t) is not str or not t or len(t)>MAX_INPUT:return None
    u,bad=scope.segments(t,MAX_INPUT,MAX_CLAUSES)
    if bad or len(u)!=1:return None
    return _norm(u[0].text)
# Whole-document records, one entity; explicit ID when present.
_VALUES=[re.compile(p) for p in (
 r"(?:objet(?: fictif)?|object|record) "+ID+r"\s*:\s*(?:valeur|value) "+N,
 r"(?:المستند|العنصر) "+ID+r"\s*:\s*القيمة "+N,
)]
_VALUE_ASSERT=[re.compile(p) for p in (
 r"la valeur(?: de l'objet "+ID+r")? est "+N,
 r"the value(?: of object "+ID+r")? is "+N,
 r"القيمة(?: للعنصر "+ID+r")? "+N,
)]
_MASSES=[re.compile(p) for p in (
 r"le registre "+ID+r" repertorie une seule boite, de masse "+N+r" "+UNITS+r", scellee",
 r"record "+ID+r" lists exactly one sealed box weighing "+N+r" "+UNITS,
 r"يسجل المستند "+ID+r" صندوقا واحدا مغلقا وزنه "+N+r" "+UNITS,
 r"(?:boite|box|الصندوق) "+ID+r"\s*:\s*(?:masse|mass|وزن) "+N+r" "+UNITS,
)]
_MASS_CLAIMS=[(op,re.compile(p)) for op,p in (
 ("eq",r"la masse de la boite(?: "+ID+r")? est de "+N+r" "+UNITS),
 ("gt",r"la masse de la boite(?: "+ID+r")? depasse "+N+r" "+UNITS),
 ("eq",r"the box(?: "+ID+r")? weighs "+N+r" "+UNITS),
 ("gt",r"the box(?: "+ID+r")? weighs more than "+N+r" "+UNITS),
 ("eq",r"وزن الصندوق(?: "+ID+r")? "+N+r" "+UNITS),
 ("gt",r"وزن الصندوق(?: "+ID+r")? اكثر من "+N+r" "+UNITS),
)]
def _number(m):
    v=Fraction(m['n'].replace(",","."));u=m.groupdict().get("u")
    return v*1000 if u and (u.startswith(("kg","kilo","كيلو"))) else v
def _id_match(s,c):
    return c.groupdict().get("id") is None or c["id"]==s["id"]
def _numeric(source,claim):
    for p in _VALUES:
        s=p.fullmatch(source)
        if s:
            for pat in _VALUE_ASSERT:
                c=pat.fullmatch(claim)
                if c:
                    if not _id_match(s,c):return EvidenceCheck("not_applicable")
                    return EvidenceCheck("supported" if _number(s)==_number(c) else "contradicted","value",(1,))
    for p in _MASSES:
        s=p.fullmatch(source)
        if s:
            for op,pat in _MASS_CLAIMS:
                c=pat.fullmatch(claim)
                if c:
                    if not _id_match(s,c):return EvidenceCheck("not_applicable")
                    a,b=_number(s),_number(c)
                    return EvidenceCheck("supported" if (a==b if op=="eq" else a>b) else "contradicted","mass",(1,))
    return EvidenceCheck("not_applicable")

# Closed natural-language implication grammar. All source clauses must
# match a fact/rule/explicit absence of information; no unparsed clauses
# are silently dropped. Identifiers are not guessed from similar words.
R=r"r[0-9]{1,4}"
_FACTS=[re.compile(x) for x in (
 r"le dossier ("+R+r") porte la mention valide",
 r"file ("+R+r") has approval status",
 r"الملف ("+R+r") معتمد",
 r"le dossier ("+R+r") est valide",
 r"file ("+R+r") is approved",
)]
_RULES=[(re.compile(p),src,dst) for p,src,dst in (
 (r"pour que le dossier ("+R+r") soit marque valide, il suffit que ("+R+r") le soit",2,1),
 (r"une fois ("+R+r") valide, le statut de ("+R+r") devient valide",1,2),
 (r"approval of ("+R+r") is sufficient for ("+R+r") to be approved",1,2),
 (r"once ("+R+r") is approved, ("+R+r") becomes approved",1,2),
 (r"يكفي اعتماد الملف ("+R+r") لكي يعتمد الملف ("+R+r")",1,2),
 (r"عند اعتماد ("+R+r") يصبح ("+R+r") معتمدا",1,2),
 (r"si ("+R+r") est valide, alors ("+R+r") est valide",1,2),
 (r"if ("+R+r") is approved, then ("+R+r") is approved",1,2),
)]
_GAPS=[re.compile(x) for x in (
 r"le dossier ("+R+r") a ete numerise, sans indication sur son statut",
 r"file ("+R+r") was scanned, but no approval status was given",
 r"تم تصوير الملف ("+R+r") دون بيان حال اعتماده",
)]
_CLAIMS=[(v,re.compile(x)) for v,x in (
 (True,r"le dossier ("+R+r") est valide"),(False,r"le dossier ("+R+r") n'est pas valide"),
 (True,r"file ("+R+r") is approved"),(False,r"file ("+R+r") is not approved"),
 (True,r"الملف ("+R+r") معتمد"),(False,r"الملف ("+R+r") ليس معتمدا"),
)]
def _chain(source,claim):
    target=None;positive=True
    for sign,p in _CLAIMS:
        m=p.fullmatch(claim)
        if m:target=m[1];positive=sign;break
    if target is None:return EvidenceCheck("not_applicable")
    # This grammar has no decimal numbers or abbreviations. Preserve
    # the comma in a recognised "scanned, but no approval" sentence.
    clauses=[x.strip() for x in source.split(".")]
    if clauses and not clauses[-1]:clauses.pop()
    if not clauses or len(clauses)>MAX_CLAUSES or not all(clauses):return EvidenceCheck("not_applicable")
    facts={};edges=defaultdict(list);known=set()
    for i,u in enumerate(clauses,1):
        t=_norm(u)
        for pat in _FACTS:
            m=pat.fullmatch(t)
            if m:facts.setdefault(m[1],(i,));known.add(m[1]);break
        else:
            for pat,a,b in _RULES:
                m=pat.fullmatch(t)
                if m:edges[m[a]].append((m[b],i));known.update((m[a],m[b]));break
            else:
                for pat in _GAPS:
                    m=pat.fullmatch(t)
                    if m:known.add(m[1]);break
                else:return EvidenceCheck("not_applicable")
    if target not in known or not edges:return EvidenceCheck("not_applicable")
    pending=deque(facts)
    while pending:
        a=pending.popleft()
        for b,i in edges[a]:
            if b not in facts:facts[b]=facts[a]+(i,);pending.append(b)
    if target not in facts:return EvidenceCheck("unclear","chain")
    return EvidenceCheck("supported" if positive else "contradicted","chain",facts[target])

def compare(source,answer):
    """Only closed grammar; no outside knowledge or inferred source authority.
    The caller must first verify provenance. Supported is diagnostic ONLY."""
    claim=_single(answer)
    if claim is None or type(source) is not str or len(source)>MAX_INPUT:return EvidenceCheck("not_applicable")
    one=_single(source)
    if one is not None:
        n=_numeric(one,claim)
        if n.state!="not_applicable":return n
    return _chain(source,claim)

# Cross-document, signed, explicitly scoped extension. Existing compare()
# remains compatible. These grammars do not interpret unrestricted prose.
_SCOPE_ID=r"([a-z0-9_-]{1,32})"
_DATE=r"([0-9]{4}-[0-9]{2}-[0-9]{2})"
_SCOPED=tuple(re.compile(x) for x in (
    r"in register "+_SCOPE_ID+r" on "+_DATE+r"\s*:\s*(.+)",
    r"dans le registre "+_SCOPE_ID+r" au "+_DATE+r"\s*:\s*(.+)",
    r"في السجل "+_SCOPE_ID+r" بتاريخ "+_DATE+r"\s*:\s*(.+)",
))
_SIGNED_RULES=tuple((re.compile(p),a,b) for p,a,b in (
    (r"if ("+R+r") is not approved, then ("+R+r") is approved",False,True),
    (r"if ("+R+r") is approved, then ("+R+r") is not approved",True,False),
    (r"if ("+R+r") is not approved, then ("+R+r") is not approved",False,False),
    (r"si ("+R+r") n'est pas valide, alors ("+R+r") est valide",False,True),
    (r"si ("+R+r") est valide, alors ("+R+r") n'est pas valide",True,False),
    (r"si ("+R+r") n'est pas valide, alors ("+R+r") n'est pas valide",False,False),
    (r"اذا كان ("+R+r") غير معتمد, فان ("+R+r") معتمد",False,True),
    (r"اذا كان ("+R+r") معتمدا, فان ("+R+r") غير معتمد",True,False),
    (r"اذا كان ("+R+r") غير معتمد, فان ("+R+r") غير معتمد",False,False),
))
MAX_BUNDLE_CHARS=128000
MAX_BUNDLE_CLAUSES=1024

def _scoped(t):
    from datetime import date
    for p in _SCOPED:
        m=p.fullmatch(t)
        if m:
            try:date.fromisoformat(m[2])
            except ValueError:return None
            return (m[1],m[2]),m[3]
    return ("",""),t

def _signed_atom(t):
    for sign,p in _CLAIMS:
        m=p.fullmatch(t)
        if m:return m[1],sign
    return None

def _parse_clause(t):
    x=_scoped(t)
    if x is None:return None
    ctx,t=x
    def atom(v,sign):return (ctx,v,sign)
    for p in _FACTS:
        m=p.fullmatch(t)
        if m:return "fact",atom(m[1],True)
    signed=_signed_atom(t)
    if signed is not None:return "fact",atom(*signed)
    for p,a,b in _RULES:
        m=p.fullmatch(t)
        if m:return "rule",atom(m[a],True),atom(m[b],True)
    for p,a,b in _SIGNED_RULES:
        m=p.fullmatch(t)
        if m:return "rule",atom(m[1],a),atom(m[2],b)
    for p in _GAPS:
        if p.fullmatch(t):return "gap",
    return None

def compare_sources(sources,answer):
    """Derive a closed-grammar claim solely from verified source strings.

    Scope and ISO date are exact; they never transfer between namespaces or
    dates. Unparsed material invalidates this formal check, rather than being
    silently dropped. No contraposition or inference from absence. Witnesses
    are (document index, clause index), both 1-based. The caller verifies bytes.
    """
    if type(sources) not in (tuple,list) or not 1<=len(sources)<=32 or any(type(x) is not str or not x or len(x)>MAX_INPUT for x in sources) or sum(map(len,sources))>MAX_BUNDLE_CHARS:
        return EvidenceCheck("not_applicable")
    claim=_single(answer)
    if claim is None:return EvidenceCheck("not_applicable")
    scoped=_scoped(claim)
    if scoped is None:return EvidenceCheck("not_applicable")
    ctx,t=scoped;target=_signed_atom(t)
    if target is None:return EvidenceCheck("not_applicable")
    target=(ctx,*target);op=(ctx,target[1],not target[2])
    proof={};edges=defaultdict(list);count=0
    for d,source in enumerate(sources,1):
        # The closed grammar has no decimal numbers or abbreviations.
        clauses=[x.strip() for x in source.split(".")]
        if clauses and not clauses[-1]:clauses.pop()
        count+=len(clauses)
        if not clauses or count>MAX_BUNDLE_CLAUSES or not all(clauses):return EvidenceCheck("not_applicable")
        for i,u in enumerate(clauses,1):
            parsed=_parse_clause(_norm(u))
            if parsed is None:return EvidenceCheck("not_applicable")
            if parsed[0]=="fact":proof.setdefault(parsed[1],((d,i),None))
            elif parsed[0]=="rule":edges[parsed[1]].append((parsed[2],(d,i)))
    pending=deque(proof)
    while pending:
        a=pending.popleft()
        for b,w in edges[a]:
            if b not in proof:proof[b]=(w,a);pending.append(b)
    def witnesses(a, paths=proof):
        result=set();visited=set()
        while a is not None and a not in visited:
            visited.add(a);w,a=paths[a];result.add(w)
        return tuple(sorted(result))
    def opposite(atom):
        context, name, sign = atom
        return context, name, not sign

    # Recompute reachability without contested premises. The first path
    # discovered may be disputed even when another path is independent.
    contested = {a for a in proof if opposite(a) in proof}
    clean = proof
    if contested:
        clean = {a: step for a, step in proof.items()
                 if step[1] is None and a not in contested}
        pending = deque(clean)
        while pending:
            a = pending.popleft()
            for b, w in edges[a]:
                if b not in clean and b not in contested:
                    clean[b] = (w, a)
                    pending.append(b)
    for conclusion, state in ((target, "supported"), (op, "contradicted")):
        if conclusion in clean:
            return EvidenceCheck(state, "scoped_chain", witnesses(conclusion, clean))
        if conclusion in proof:
            # The original path necessarily contains a contested literal.
            node = conclusion
            while node not in contested:
                node = proof[node][1]
            refs = set(witnesses(conclusion)) | set(witnesses(opposite(node)))
            return EvidenceCheck("conflict", "scoped_chain", tuple(sorted(refs)))
    return EvidenceCheck("unclear","scoped_chain")
