"""Synthetic accounting only. No network or real tokenizer."""
import json
from dataclasses import asdict
from zor_tee import mizan as m
from test_mizan07 import transport, respond, E, A, F
from test_mizan06 import strict_review

def run(name, states, *, fault=None, no_dispatch=False, cap=5000, shared=False):
    b=m.ReviewBudget(cap, require_attempt_receipts=True)
    g,calls=transport(b, states, fault=fault, no_dispatch=no_dispatch)
    records=[]
    if shared:
        rv,records=strict_review(b,retry_role="outline_reviewer")
        r=m.respond(E,A,F.Q,count_tokens=lambda *_:1000,generate=g,review=rv,enabled=True,
                    generation_budget=b,review_budget=b)
    else:
        r=respond(g,b)
    return dict(name=name,status=r.status,action=r.action,physical_invocations=len(calls)+len(records),
                costs=[asdict(x) for x in b.costs() if x.calls],
                attempts=[asdict(x) for x in b.attempt_costs() if x.attempts])

if __name__=="__main__":
    print(json.dumps([
        run("retry_then_success",["retryable","succeeded"]),
        run("shared_retry_generation_review",["retryable","succeeded"],shared=True),
        run("cancel_before_dispatch",["cancelled"],no_dispatch=True),
        run("cancel_after_dispatch",["cancelled"]),
        run("reported_extra_dispatch",["succeeded"],fault="hidden"),
        run("no_receipt",["succeeded"],fault="missing"),
        run("wrong_context",["succeeded"],fault="context"),
        run("budget_retry_denied",["retryable","succeeded"],cap=1512),
    ],indent=2))
