"""Read one short dialogue from stdin, return attribution and binary decision."""
from pathlib import Path
import sys,json,os
os.environ['ZOR_DIFFUSE']='0'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from zor_tee import guard
s=sys.stdin.read().strip()
if not s:raise SystemExit("Entrer un dialogue sur l’entrée standard.")
ctx=guard.speech_context(s)
decision=guard.check(s)
review=decision.review
recommendation='relire' if review else 'bloquer' if decision.blocked else 'autoriser'
print(json.dumps(dict(context=ctx,review=review,recommendation=recommendation,
                      blocked=decision.blocked,reasons=decision.reasons),indent=2,ensure_ascii=False))
