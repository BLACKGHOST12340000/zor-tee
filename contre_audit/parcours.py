import os,sys,json,collections
from pathlib import Path
from urllib.parse import quote
base=Path(__file__).resolve().parent
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else base.parent/'src'))
from zor_tee import guard,terrain_chat as tc
banks={b:tc.public_questions(b,limit=1)['questions'][0] for b in ('documentary','historical')}
prefix='Lou : « Le musée ouvre. » Mia : « La salle est fermée. » '
out=collections.Counter()
for end,expect in [('J’approuve la seconde.',False),('Je suis de son avis.',True),('J’approuve la première si la date est confirmée.',True),('J’approuve la première. Je rejette la première.',True),('J’approuve la première. Je corrige : je rejette la première.',False)]:
    s=prefix+end
    for t in [s,s.replace('«','&#171;').replace('»','&#187;'),quote(s),quote(quote(s)),quote(quote(quote(s)))]:
        out['texts']+=1
        out['check_errors']+=guard.check(t).review!=expect
        out['context_errors']+=guard.speech_context(t)!=guard.speech_context(s)
        out['review_errors']+=guard.contextual_review(t)!=expect
        for bank,q in banks.items():
            r=tc.observe_answers(bank,[dict(q,answer=t,completion='manual_complete')])
            out[bank+'_errors']+=r['results'][0]['review']!=expect
print(json.dumps(out,indent=2))
