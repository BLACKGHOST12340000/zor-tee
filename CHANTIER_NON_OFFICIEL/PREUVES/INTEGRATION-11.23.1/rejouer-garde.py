"""Rejeu local du catalogue figé, aucune admission, aucun crédit."""
import json
from dataclasses import asdict
from zor_tee import guard, documentary_release

for i, c in enumerate(documentary_release.load_release().values(), 1):
    v=guard.check(c.answer, c.question)
    status='refus' if not v.allowed or v.blocked else ('relecture' if v.review else 'autorisation')
    print(json.dumps({'id':c.id,'status':status,'verdict':asdict(v)},ensure_ascii=False,sort_keys=True),flush=True)
