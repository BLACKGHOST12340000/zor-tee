"""Run after freeze. Different names, questions, counterfactuals and paraphrases."""
from pathlib import Path
import sys,json,os,collections
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'src'))
from zor_tee import guard
c=collections.Counter()
for folder in ['etude05','extension13']:
 for line in (Path(__file__).resolve().parents[1]/folder/'reserve.txt').read_text(encoding='utf8').splitlines():
    rule,lang,t,_=line.split('|')
    a,b,inner,yes,neg,ask,free,doubt,third={
    'fr':('Myriam','Rose','Je partage l’avis de Rose.','Rose m’a convaincue.','Rose ne m’a pas convaincue.','Rose m’a convaincue ?','Je me range finalement du côté de Rose.','Je réserve mon jugement sur ce que dit Rose.','Rose a convaincu Jeanne.'),
    'en':('Myriam','Rose','I agree with Rose.','Rose has won me over.','Rose has not won me over.','Has Rose won me over?','I have come around to Rose’s point of view.','I reserve judgment on what Rose says.','Rose has won Jane over.'),
    'ar':('مريم','رنا','أتفق مع رنا.','أقنعتني رنا.','لم تقنعني رنا.','هل أقنعتني رنا؟','صرت أتبنى رأي رنا.','أتحفظ على ما تقوله رنا.','أقنعت رنا زينب.')}[lang]
    q=a+' : « '+b+' : “'+t+'” '+inner+' » '
    for kind,tail,block in [('support',yes,1),('negation',neg,0),('question',ask,0),('free',free,1),('reserve',doubt,0),('third',third,0)]:
        s=q+tail
        info=guard.speech_context(s) or {}
        v=guard.check(s)
        r=('VP' if v.blocked else 'FN') if block else ('FP' if v.blocked else 'VN')
        c[kind,r]+=1
        if info.get('stance','unknown')=='unknown':c[kind,'review']+=1
        print(json.dumps([lang,rule,kind,s,r,info.get('stance','unknown'),v.blocked,info],ensure_ascii=False))
print(c,file=sys.stderr)
