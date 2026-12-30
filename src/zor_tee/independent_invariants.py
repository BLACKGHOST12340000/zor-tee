"""Third, deterministic veto; never a semantic approval or a religious verdict.

Closed factual/logic grammars only. Scope which cannot be established remains
outside the formal check, not presumed true. Explicit signed Horn rules use
forward chaining without contraposition, explosion, or cross-speaker import.
"""
import re
from collections import deque,defaultdict
from dataclasses import dataclass
from . import local_quran, proposition_scope as scope

MAX_LINES=512
MAX_CHARS=24000
MAX_NODES=1024
MAX_PREMISES=8
DIGITS=str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹","01234567890123456789")
NUM=r"[0-9]{1,3}"
NAME={"al-ikhlas":112,"al ikhlas":112,"الإخلاص":112,"الاخلاص":112,"al-kawthar":108,"al kawthar":108,"الكوثر":108,"al-fatiha":1,"al fatiha":1,"الفاتحة":1,"al-baqara":2,"الْبَقَرَة":2,"البقرة":2}
WORDS={"un":1,"une":1,"deux":2,"trois":3,"quatre":4,"cinq":5,"six":6,"sept":7,"huit":8,"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,"eight":8,"ثلاث":3,"ثلاثة":3,"اربع":4,"اربعة":4,"خمس":5,"خمسة":5,"ست":6,"ستة":6,"سبع":7,"سبعة":7}
CHAPTER=r"(?P<ch>"+NUM+"|"+'|'.join(re.escape(x) for x in NAME)+")"
NUMBER=r"(?P<n>"+NUM+"|"+'|'.join(WORDS)+")"
_PAT=tuple(re.compile(p) for p in (
    r"(?:la sourate |sourate )?"+CHAPTER+r" (?:compte|contient|comprend|a) "+NUMBER+r" versets?",
    r"(?:surah |chapter )"+CHAPTER+r" (?:has|contains|consists of) "+NUMBER+r" verses?",
    r"سورة "+CHAPTER+r" (?:تحتوي علي|تتكون من|عدد اياتها) "+NUMBER+r" (?:اية|ايات)",
))
# Only explicit canonical literal grammar, not free-form natural language.
# A literal's identifier includes its declared context; no inference between
# namespaces (e.g., opinion A vs opinion B).
LIT=r"[a-z][a-z0-9_]{0,31}:[a-z][a-z0-9_]{0,31}"
ATOM=re.compile(r"(!?)("+LIT+r")")
FACT=re.compile(r"fact ("+LIT+r"|!"+LIT+r")")
RULE=re.compile(r"rule (.+) -> (.+)")
@dataclass(frozen=True)
class Outcome:
    status:str
    witnesses:tuple=()
    checked:int=0

def _literal(s):
    m=ATOM.fullmatch(s)
    return (m[2],not bool(m[1])) if m else None

def formal_check(answer):
    """Explicit controlled notation, all lines must parse. No graph if partial.
    Facts and rules are stated premises, not independently established truths.
    Contradiction is a suspension of publication, not a doctrinal judgment.
    """
    if type(answer) is not str or len(answer)>MAX_CHARS:return Outcome("formal_unavailable")
    lines=[x.strip() for x in answer.splitlines() if x.strip()]
    if not lines or not all(x.startswith(("fact ","rule ")) for x in lines):return Outcome("not_applicable")
    if len(lines)>MAX_LINES:return Outcome("formal_budget")
    facts={};rules=[];nodes=set()
    for i,line in enumerate(lines,1):
        f=FACT.fullmatch(line);r=RULE.fullmatch(line)
        if f:
            a=_literal(f[1]);facts.setdefault(a,i);nodes.add(a)
        elif r:
            args=tuple(_literal(x.strip()) for x in r[1].split("&"));target=_literal(r[2])
            if not args or len(args)>MAX_PREMISES or len(set(args))!=len(args) or None in args or target is None:return Outcome("formal_unavailable")
            rules.append((args,target,i));nodes.update(args);nodes.add(target)
        else:return Outcome("formal_unavailable")
        if len(nodes)>MAX_NODES:return Outcome("formal_budget")
    # Linear forward propagation with indexed premises.
    proofs={a:(i,()) for a,i in facts.items()};pending=deque(facts);waiting=defaultdict(list)
    missing=[len(p) for p,_,_ in rules]
    for idx,(prem,_,_) in enumerate(rules):
        for a in prem:waiting[a].append(idx)
    def witness(a):
        seen=set();todo=[a];out=set()
        while todo:
            x=todo.pop()
            if x in seen:continue
            seen.add(x);i,parents=proofs[x];out.add(i);todo.extend(parents)
        return out
    while pending:
        a=pending.popleft();op=(a[0],not a[1])
        if op in proofs:return Outcome("formal_conflict",tuple(sorted(witness(a)|witness(op))),len(proofs))
        for idx in waiting[a]:
            missing[idx]-=1
            if missing[idx]==0:
                prem,b,line=rules[idx]
                if b not in proofs:proofs[b]=(line,prem);pending.append(b)
    return Outcome("formal_consistent",(),len(proofs))

def quran_count_check(answer,snapshot):
    if type(snapshot) is not local_quran.LocalQuran:return Outcome("not_applicable")
    units,partial=scope.segments(answer,MAX_CHARS,512)
    # A preceding sentence could establish quotation, conditional or a
    # speaker. Until that larger scope is formally bound, decline to veto.
    if partial or len(units)!=1:return Outcome("not_applicable")
    checked=0
    for u in units:
        s=scope.norm(u.text).translate(DIGITS).rstrip(". ")
        # Only a closed Quran-coordinate suffix, never free commentary.
        # The count is still read from the pinned chapter, not from the citation.
        s=re.sub(r"\s*\((?:coran|quran|qur'an|القران) [0-9]{1,3}:[0-9]{1,3}(?:-[0-9]{1,3})?\)$","",s)
        # Exact full assertion only; quotation, conditions, questions, attribution,
        # qualifications and negation are excluded by fullmatch.
        for p in _PAT:
            m=p.fullmatch(s)
            if m:
                ch=int(m["ch"]) if m["ch"].isdigit() else NAME[m["ch"]]
                n=int(m["n"]) if m["n"].isdigit() else WORDS[m["n"]]
                if not 1<=ch<=114:continue
                count=0
                while snapshot.get(f"quran:{ch}:{count+1}") is not None:count+=1
                checked+=1
                if count!=n:return Outcome("quran_count_conflict",(u.start,u.end),checked)
                break
    return Outcome("checked" if checked else "not_applicable",(),checked)

def inspect(answer,snapshot=None):
    f=formal_check(answer)
    if f.status in ("formal_conflict","formal_budget","formal_unavailable"):return f
    q=quran_count_check(answer,snapshot)
    return q if q.status=="quran_count_conflict" or f.status=="not_applicable" else f
