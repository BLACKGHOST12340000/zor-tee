"""Exercise native local I/O only on disposable synthetic state."""
import os,sys,secrets,stat,json
from unittest.mock import patch
from zor_tee import rag,hifz,antiamnesia
key=secrets.token_hex(32)
os.environ["ZOR_HIFZ_SECRET"]=key
def create(k,p):
    if k=='rag':return rag.RagIndex(str(p),secret=key)
    if k=='memory':return antiamnesia.MemoryStore(str(p),secret=key)
    return hifz.HifzStore(str(p))
def count(k,store):
    return len(store._frags if k=='rag' else store._records)
def add(k,store,n):
    text=f"La notice portant la cote D{n} figure au catalogue des ouvrages de la bibliothèque."
    if k=='rag':
        result=store.ingest([dict(text=text,source=f'local:{n}')])
        return result[0]==1
    if k=='memory':return store.capture(text,source='test:local',verified=True).accepted
    return store.learn_many([(f'Quel est le titre de la notice D{n} ?',text)])['stored']==1
def error_once(fd):
    if stat.S_ISDIR(os.fstat(fd).st_mode):
        raise OSError("simulated directory sync error")
    return real_sync(fd)
real_sync=os.fsync
outcomes={}
for j in range(2):
 for mode in ('normal','directory_error','directory_link'):
  for k in ('rag','memory','hifz'):
    base=tmp/f'{k}_{mode}_{j}'
    base.mkdir()
    link=base/'link'
    folder=base/'folder'
    folder.mkdir()
    link.symlink_to(folder,target_is_directory=True)
    p=(link if mode=='directory_link' else folder)/'data.json'
    try:
        store=create(k,p)
    except ValueError as exc:
        assert mode=='directory_link' and not p.exists()
        tag=mode+'_'+k
        row=dict(first=type(exc).__name__,exists=False)
        if j:assert row==outcomes[tag],tag
        outcomes[tag]=row
        continue
    try:
        with patch.object(os,'fsync',error_once if mode=='directory_error' else real_sync):
            first=add(k,store,1)
    except Exception as e:
        first=type(e).__name__+': '+str(e)[:100]
    row=dict(first=first,ram=count(k,store),disk=count(k,create(k,p)),exists=p.exists())
    if mode!='directory_link':
        try:row['second']=add(k,store,2)
        except Exception as e:row['second']=type(e).__name__
        row['after']=count(k,create(k,p))
        if mode=='directory_error':
            fresh=create(k,p)
            row['reopen_third']=add(k,fresh,3)
            row['end']=count(k,create(k,p))
    tag=mode+'_'+k
    if j:assert row==outcomes[tag],tag
    outcomes[tag]=row
print(json.dumps(outcomes,indent=1))
