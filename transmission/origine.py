import sys,json,os,collections
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path.insert(0,str(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else base.parent/'src'))
os.environ['ZOR_DIFFUSE']='0'
from zor_tee import guard
counts=collections.defaultdict(collections.Counter)
for line in (base/'cas.jsonl').read_text().splitlines():
    lang,same,index,needed,s=json.loads(line)
    info=guard.speech_context(s)
    signal=guard.contextual_review(s)
    mode='no_parse' if info is None else ('parsed_review' if signal else 'parsed_no_review')
    for name in ['global',lang,'needed' if needed else 'clear',index]:
        counts[name][mode]+=1
print(json.dumps(counts,indent=2))
