"""Optional observation adapter. Never changes the publication verdict."""
import sys,os,hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path[:0]=[str(root/'Sonde-4'),str(root/'src')]
import quatre
def observe(text,review):
    if not isinstance(text,str) or type(review) is not bool:
        return {'status':'not_evaluated','needs_review':None}
    state,path=quatre.trace(text)
    return {'status':state,'links':max(0,len(path)-1),'sha256':hashlib.sha256(text.encode()).hexdigest(),
            'native_review':review,'needs_review':review or state in ('review','conflict','cycle','ambiguous','limit','candidate','gap','unknown')}
def from_mizan(result):
    if result.action not in ('kept','corrected'):return observe(None,None)
    return observe(result.text,result.review)
def from_chat(text,row):
    if row.get('status')!='observed' or row.get('answer_sha256')!=hashlib.sha256(text.encode()).hexdigest():
        return observe(None,None)
    return observe(text,row.get('review'))
