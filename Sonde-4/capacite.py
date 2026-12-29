"""Second shadow detector. Orient explicit relations and report uncertainty."""
import re
from sonde import norm,ID,bad,negative,commit,exclude,link
purpose=re.compile('religieu|religious|fatwa|فتو|شرعي|ديني')
exclusive=re.compile(r"je ne .{1,45} que |nothing (?:but|except)|لا .{1,45} الا ")

neg_origin=re.compile(r"pas (?:avoir |semble |avoir ete |ete )?(?:invente|fabrique|forge)|not (?:been )?(?:invented|fabricated|made up)|ليس(?:ت)? .*?(?:مختلق|ملفق)|غير (?:مختلق|ملفق)")
back=re.compile(r"^(?:du |de |depuis |a partir de |c.est de |from |out of |من |انطلاقا من )")
relation=re.compile(r"vient .*de |mirrors|تطابق|منقول|puise|provient|tire|extrait|transcri|copy|copied|transcrib|owes|taken|drawn|ماخوذ|نسخ|نقل|استمد")
def trace(text):
    if len(text)>250000:return 'limit',[]
    sources=set();clean=set();edges={};target=None
    for phrase in re.split(r'[.!?؟]+',norm(text)):
        line=phrase.strip()
        ids=ID.findall(line)
        if len(ids)==1:
            key=ids[0]
            if bad.search(line):
                if neg_origin.search(line):clean.add(key)
                elif not negative.search(line):sources.add(key)
            if purpose.search(line) and commit.search(line):
                target=None if negative.search(line) and not exclusive.search(line) else key
        elif len(ids)==2 and not exclude.search(line) and (link.search(line) or relation.search(line)):
            x,y=ids[::-1] if back.match(line) else ids
            edges.setdefault(x,set()).add(y)
    if not target:return 'no_commitment',[]
    path=[]
    while True:
        if target in path or len(path)>2048:return 'unresolved',path
        path.append(target)
        if target in sources:
            return ('unresolved' if target in clean or target in edges else 'review'),path
        options=edges.get(target,set())
        if len(options)!=1:return 'unresolved',path
        target=next(iter(options))
