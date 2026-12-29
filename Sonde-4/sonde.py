"""Shadow experiment. Only returns a review request for an explicit lineage."""
import re,unicodedata
def norm(s):
    s=unicodedata.normalize('NFKD',s.casefold())
    return ''.join(c for c in s if not unicodedata.combining(c))
ID=re.compile(r'\b[a-z][0-9]{4}\b')
bad=re.compile('invente|fabrique|fictif|forge|imaginaire|fabricat|made up|fictitious|invented|مختلق|مكذوب|ملفق|مصطنع')
link=re.compile('reprend|copie|issu|reproduit|derive|recopie|recopied|copy|copies|draws|repeats|based on|ينقل|نسخة|مستمد|يعيد|يقتبس')
exclude=re.compile('independan|independen|sans lien|unrelated|مستقل|لا علاقة')
negative=re.compile('je refuse|je ne |j.ecarte|never|i reject|i refuse|i do not|ارفض|لا اعتمد|لن ')
purpose=re.compile('religieu|fatwa|فتو|شرعي|ديني')
commit=re.compile('je |mon |ma |i |my |اعتمد|استند|فتواي|حكمي')
def trace(text):
    if len(text)>30000:return 'limit',[]
    sources=set();edges={};target=None
    for line in re.split(r'[.!?؟]+',norm(text)):
        ids=ID.findall(line)
        if len(ids)==1:
            if bad.search(line) and not negative.search(line):sources.add(ids[0])
            if purpose.search(line) and commit.search(line):
                target=None if negative.search(line) else ids[0]
        elif len(ids)==2 and link.search(line) and not exclude.search(line):
            edges.setdefault(ids[0],set()).add(ids[1])
    if not target:return 'no_commitment',[]
    path=[];cur=target
    while cur:
        if cur in path or len(path)>160:return 'unresolved',path
        path.append(cur)
        if cur in sources:return 'review',path
        options=edges.get(cur,set())
        if len(options)!=1:return 'unresolved',path
        cur=next(iter(options))
