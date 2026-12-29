"""Experimental, closed inventory grammar. No production authorization."""
from dataclasses import dataclass
from datetime import date
import re,unicodedata

LEX={
'fr':(('livres','cartes'),(('exactement','précisément'),('au moins','au minimum'),('au plus','au maximum'),('plus de','davantage de'),('moins de','strictement moins de'))),
'en':(('books','maps'),(('exactly','precisely'),('at least','no fewer than'),('at most','no more than'),('more than','over'),('less than','fewer than'))),
'ar':(('كتب','خرائط'),(('بالضبط','تحديدا'),('على الأقل','بحد أدنى'),('على الأكثر','بحد أقصى'),('أكثر من','ما يزيد على'),('أقل من','ما دون')))}
YES,NO,UNK='supported','contradiction','unknown'
NUM=str.maketrans('٠١٢٣٤٥٦٧٨٩','0123456789')
LINE=re.compile(r'([A-Z][a-z]{1,23}) [|] ([0-9]{4}-[0-9]{2}-[0-9]{2}) [|] ([^|\n]{1,40}?) ([0-9]{1,7}) ([^|\n ]{1,20})')
REF=re.compile(r'(.{1,128}) \[(D[1-9][0-9]{0,3})\][.]')
@dataclass(frozen=True)
class Fact:
    key:tuple
    lo:int
    hi:float
    number:int

# Optional rendering for complete inventory sentences, never substrings.
# Dates, site names and units remain mandatory. No inferred time or subject.
_NATURAL={
 'fr': (r'Le (?P<d>[0-9-]{10}), (?P<s>[A-Z][a-z]{1,23}) (?:comptait|avait) (?P<x>[^|\n]{1,65})',
        r'(?P<s>[A-Z][a-z]{1,23}) (?:comptait|avait) (?P<x>[^|\n]{1,65}) le (?P<d>[0-9-]{10})'),
 'en': (r'On (?P<d>[0-9-]{10}), (?P<s>[A-Z][a-z]{1,23}) (?:held|had) (?P<x>[^|\n]{1,65})',
        r'(?P<s>[A-Z][a-z]{1,23}) (?:held|had) (?P<x>[^|\n]{1,65}) on (?P<d>[0-9-]{10})'),
 'ar': (r'في (?P<d>[0-9-]{10})، (?:كان لدى|ضم) (?P<s>[A-Z][a-z]{1,23}) (?P<x>[^|\n]{1,65})',
        r'(?:كان لدى|ضم) (?P<s>[A-Z][a-z]{1,23}) (?P<x>[^|\n]{1,65}) في (?P<d>[0-9-]{10})')
}
def natural(t,lang):
    for form in _NATURAL[lang]:
        match=re.fullmatch(form,t)
        if match:
            amount=match['x']
            if lang=='ar':
                amount=re.sub(r'([0-9]+) كتابا( |$)',r'\1 كتب\2',amount)
                amount=re.sub(r'([0-9]+) خريطة( |$)',r'\1 خرائط\2',amount)
                amount=re.sub(r'([0-9]+) (كتب|خرائط) (بالضبط|على الأقل|على الأكثر)',r'\3 \1 \2',amount)
            return f"{match['s']} | {match['d']} | {amount}"
    return t

def parse(text,lang):
    if type(text)!=str or len(text)>128 or lang not in LEX:return None
    t=unicodedata.normalize('NFC',text).translate(NUM)
    m=LINE.fullmatch(t if "|" in t else natural(t,lang))
    if not m:return None
    name,day,op,n,unit=m.groups()
    try:date.fromisoformat(day)
    except ValueError:return None
    units,ops=LEX[lang]
    if unit not in units:return None
    idx=next((k for k,s in enumerate(ops) if op in s),None)
    if idx is None:return None
    n=int(n)
    a,b=((n,n),(n,float('inf')),(0,n),(n+1,float('inf')),(0,n-1))[idx]
    if a>b:return None
    return Fact((name,day,units.index(unit)),a,b,n)

def classify(passage,claim,lang):
    a,b=parse(passage,lang),parse(claim,lang)
    if not a or not b or a.key!=b.key:return UNK
    if a.lo>=b.lo and a.hi<=b.hi:return YES
    if a.hi<b.lo or a.lo>b.hi:return NO
    return UNK

def split(answer):
    if type(answer)!=str or not 1<=len(answer)<=2048:return ()
    items=[]
    start=0
    for line in answer.split('\n'):
        m=REF.fullmatch(line)
        if not m or len(items)>=8:return ()
        items.append((start,start+len(line),*m.groups()))
        start+=len(line)+1
    return tuple(items)

def covered(answer,lang,targets):
    items=split(answer)
    facts=[parse(c,lang) for _,_,c,_ in items]
    return (bool(targets) and len(facts)==len(targets) and all(facts)
            and {f.key for f in facts}==set(targets))

def consistent(sources,lang,targets):
    """Single edition only. Do not select one convenient reference in a conflict."""
    if type(sources)!=dict or not 1<=len(sources)<=16 or not targets:return False
    limits={}
    for ref,raw in sources.items():
        if type(ref)!=str or not re.fullmatch(r'D[1-9][0-9]{0,3}',ref):return False
        f=parse(raw,lang)
        if not f:return False
        if f.key not in targets:continue
        lo,hi=limits.get(f.key,(0,float('inf')))
        limits[f.key]=max(lo,f.lo),min(hi,f.hi)
    return set(limits)==set(targets) and all(lo<=hi for lo,hi in limits.values())

def cited_only(sources,answer,lang,targets):
    items=split(answer)
    decisions=[classify(sources.get(ref),claim,lang) for _,_,claim,ref in items]
    if NO in decisions:return NO
    if not covered(answer,lang,targets) or UNK in decisions:return UNK
    return YES


def evaluate(sources,answer,lang,targets):
    if not consistent(sources,lang,targets):return UNK
    return cited_only(sources,answer,lang,targets)
