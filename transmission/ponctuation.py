"""Sensitivity to ASCII quotation. One case per unique underlying text."""
from pathlib import Path
import sys,json,collections,os
base=Path(__file__).resolve().parent
sys.path.insert(0,str(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else base.parent/'src'))
os.environ['ZOR_DIFFUSE']='0'
from zor_tee import guard,unified_anchor
tot=collections.defaultdict(collections.Counter)
for line in (base/'cas.jsonl').read_text().splitlines():
    lang,same,i,expected,s=json.loads(line)
    if '«' not in s:continue
    for mode,text in [('french',s),('curved',s.replace('«','“').replace('»','”')),('ascii',s.replace('«','"').replace('»','"'))]:
        v=guard.check(text)
        t=tot[mode]
        t[('VP' if v.review else 'FN') if expected else ('FP' if v.review else 'VN')]+=1
        t['diff']+=v.review!=unified_anchor.guard_tool_payload(text)['review']
        t['no_parse']+=guard.speech_context(text) is None
print(json.dumps(tot,indent=2))
