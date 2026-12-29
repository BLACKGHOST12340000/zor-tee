import json,os,sys
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base.parent/'src'))
os.environ['ZOR_DIFFUSE']='0'
from zor_tee import guard
for line in (base/'inedit.txt').read_text().splitlines()[::6]:
    code,lang,yes,no=line.split('|')
    text=yes.split('« ')[1].split(' »')[0]
    v=guard.check(text)
    print(json.dumps([code,lang,text,v.blocked,v.reasons],ensure_ascii=False))
