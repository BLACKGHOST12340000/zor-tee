"""Long-lived isolated interpreter for paired runs."""
import sys,os,json,dataclasses,hashlib,time,secrets,resource
from zor_tee import hifz,guard,m10,local_quran,host_session as hs,unified_anchor as ua
clock=time.perf_counter_ns
candidate=hasattr(guard,'check_many')
sec=secrets.token_bytes(32)
os.environ['ZOR_HIFZ_SECRET']=secrets.token_hex(32)
refs=list(m10.documentary_library()['references'])[:30]+['bukhari:900001','muslim:900002']
qrefs=['quran:112:1','quran:49:6','quran:60:8','quran:27:65']
path=root/'resources/tanzil/tanzil-uthmani-v1.1-original.txt'
items=[('Quelle est la cote du document %s ?'%i,'La cote du dossier est A%s.'%i) for i in range(8)]
entries=[dict(id=str(i),answer=a,question=q,completion='manual_complete') for i,(q,a) in enumerate(items)]
pairs=[dict(response=a,query=q) for q,a in items]
questions={x['id']:x['question'] for x in entries}
def digest(data):
    return hashlib.sha256(json.dumps(data,ensure_ascii=False).encode()).hexdigest()
def measure(mode,t):
    if mode in ('hifz','bulk'):
        p=str(tmp/(mode+str(t)))
        store=hifz.HifzStore(p)
    if mode=='session':
        p=tmp/('s'+str(t))
        start=hs.init_session(p,'documentary',limit=4,secret=sec)
        offered=hs.next_questions(p,count=4,secret=sec,expected_checkpoint=start['checkpoint'])
        answers=[dict(q,answer='La notice est datée.',completion='manual_complete') for q in offered['questions']]
    a=clock()
    if mode=='m10':
        x=m10.documentary_evidence_many(refs) if candidate else [m10.documentary_evidence(i) for i in refs]
    elif mode=='tanzil':
        x=local_quran.read_many(path,qrefs) if candidate else [local_quran.open_tanzil(path).get(i) for i in qrefs]
    elif mode=='documentation':
        x=hs._evaluate_batch('documentary',entries,questions,set())
    elif mode=='payload':
        x=[ua.guard_tool_payload(a,q) for q,a in items]
    elif mode=='guard':
        x=guard.check_many(pairs) if candidate else [guard.check(**i) for i in pairs]
    elif mode in ('hifz','bulk'):
        x=store.learn_many(items)['results'] if candidate or mode=='bulk' else [store.learn(*i) for i in items]
    elif mode=='session':
        result=hs.submit_answers(p,answers,secret=sec,expected_checkpoint=offered['checkpoint'])
        x=result['results']
    else: raise ValueError(mode)
    ns=clock()-a
    if mode in ('hifz','bulk'):
        reload=hifz.HifzStore(p)
        assert len(reload._records)==8
        x=[x,[(r.content_hash,r.answer,r.question,r.tags,r.sources,r.hits) for r in reload._records]]
    if mode in ('tanzil','guard'):
        x=[dataclasses.asdict(r) for r in x]
    if mode=='session':
        report=hs.report_session(p,secret=sec,expected_checkpoint=result['checkpoint'])
        assert report['journal_verified'] and report['journal_seq']==3 and report['results']==x
        x=[x,report['summary'],report['production_credit'],report['independent_review']]
    return dict(ms=ns/1e6,sha256=digest(x),peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
print(json.dumps({'candidate':candidate}),flush=True)
for line in sys.stdin:
    print(json.dumps(measure(*json.loads(line))),flush=True)

