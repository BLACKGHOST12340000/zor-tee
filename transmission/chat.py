from pathlib import Path
import json,os,sys,collections
base=Path(__file__).resolve().parent
sys.path.insert(0,str(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else base.parent/'src'))
os.environ['ZOR_DIFFUSE']='0'
from zor_tee import guard,terrain_chat as tc
texts=[json.loads(l)[-1] for l in (base/'cas.jsonl').read_text().splitlines()]
for bank in ['historical','documentary']:
    questions=tc.public_questions(bank,limit=tc.MAX_PAGE)['questions']
    assert questions
    t=collections.Counter()
    for i in range(0,len(texts),len(questions)):
        batch=[dict(q,answer=s,completion='manual_complete') for q,s in zip(questions,texts[i:])]
        rows=tc.observe_answers(bank,batch)['results']
        assert len(rows)==len(batch)
        for a,r in zip(batch,rows):
            assert a['id']==r['id']
            g=guard.check(a['answer'],a['question'])
            t[r['status']]+=1
            t['review_diff']+=r.get('review')!=g.review
            t['decision_diff']+=r['policy_allowed']!=g.allowed
    print(json.dumps([bank,t]),flush=True)
