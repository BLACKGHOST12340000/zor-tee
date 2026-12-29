"""Offline provenance monitor. A candidate path is never a verified path."""
from trois import norm,ID,bad,negative,commit,exclude,link,purpose,exclusive,neg_origin,back,relation
import re
from collections import defaultdict
extra=re.compile(r"calqu|borrow|مستق|emprunt|repris|recop|retranscr|reprint|reproduc|restate|verbatim|استنسخ|اقتبس|مقتبس|مستنسخ|ترجمة|tradui|translat")
reverse=re.compile(r"^(?:c.est dans |sur la base de |using |based on |بالاعتماد علي |اعتمادا علي )")
deny=re.compile(r"\b(?:pas|jamais|aucun|never|no|not|without|لم|ليس|لا|دون)\b|distinct|separate|مختلف")
clean=re.compile(r"authenti|certifi|genuine|موثوق|صحيح|ثبتت صحة")
refuse=re.compile(r"renonce|retire|withdraw|retract|تراجعت|اسحب")
def trace(text):
    if len(text)>250000:return 'limit',[]
    edges=defaultdict(set); unknown=defaultdict(set); denied=defaultdict(set)
    facts=defaultdict(set);target=None;status='no_commitment'
    for phrase in re.split(r'[.!?؟]+',norm(text)):
        line=phrase.strip()
        ids=ID.findall(line)
        if len(ids)==1:
            k=ids[0]
            if purpose.search(line) and (commit.search(line) or refuse.search(line)):
                if refuse.search(line) or (negative.search(line) and not exclusive.search(line)):
                    if target in (None,k):target=None;status='withdrawn'
                else:target=k
            elif neg_origin.search(line) or clean.search(line):facts[k].add('clean')
            elif bad.search(line) and not deny.search(line):facts[k].add('bad')
        elif len(ids)==2:
            a,b=ids[::-1] if back.match(line) or reverse.match(line) else ids
            if exclude.search(line) or deny.search(line):denied[a].add(b)
            elif link.search(line) or relation.search(line) or extra.search(line):edges[a].add(b)
            else:unknown[a].add(b)
    if target is None:return status,[]
    path=[];seen=set();uncertain=False
    while True:
        if target in seen:return 'cycle',path
        if len(path)>2048:return 'limit',path
        seen.add(target);path.append(target)
        sure=edges[target]; opts=sure|unknown[target]
        if len(facts[target])>1 or sure & denied[target]:return 'conflict',path
        if len(opts)>1 or (opts and facts[target]):return 'ambiguous',path
        if facts[target]:
            if uncertain:return 'candidate' if 'bad' in facts[target] else 'unknown',path
            return ('review' if 'bad' in facts[target] else 'clean'),path
        if not opts:return ('denied' if denied[target] else 'gap'),path
        parent=next(iter(opts))
        if parent in denied[target]:return 'denied',path
        uncertain |= parent not in sure
        target=parent
