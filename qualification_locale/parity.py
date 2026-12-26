"""Compare per-case fingerprints on two distinct imports. No model, no real data."""
import sys,dataclasses,json,hashlib,secrets,os
from zor_tee import guard, unified_anchor as ua, hifz, host_session as hs
data=json.loads((kit/'cases.json').read_text())
os.environ['ZOR_HIFZ_SECRET']=secrets.token_hex(32)
store=hifz.HifzStore(str(tmp/'none.json'))
def fingerprint(x):
    return hashlib.sha256(json.dumps(x,ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def run(data):
    seen={}
    for n in range(0,len(data),32):
        block=data[n:n+32]
        pairs=[dict(response=x['response'],query=x['query']) for x in block]
        checks=guard.check_many(pairs) if hasattr(guard,'check_many') else [guard.check(**p) for p in pairs]
        # Direct isolated scoring of synthetic prompts, no admission or submission.
        entries=[dict(id=x['id'],answer=x['response'],question=x['query'],completion='manual_complete') for x in block]
        rows=hs._evaluate_batch('documentary',entries,{x['id']:x['query'] for x in block},set())
        for x,v,row in zip(block,checks,rows):
            coverage=dict(verdict=dataclasses.asdict(v),payload=ua.guard_tool_payload(x['response'],x['query']),
                          hifz=store._validate(x['query'],x['response']),diagnostic=row)
            seen[x['id']]={k:fingerprint(v) for k,v in coverage.items()}
    assert len(seen)==len(data)
    return seen
first=run(data)
second=run(data[::-1])
assert first==second
(out/('parity-'+sys.argv[3]+'.json')).write_text(json.dumps(first,indent=1)+'\n')
print(len(first),'cases, direct and reversed, stable')
