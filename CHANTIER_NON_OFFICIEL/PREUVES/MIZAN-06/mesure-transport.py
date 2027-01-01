"""Synthetic attempts, not real engine billing/limit qualification."""
import json
from dataclasses import asdict,replace
from zor_tee import mizan as m
from test_mizan06 import adapter,row,physical

def evaluate(name,states,limit=1000,fault=None,pre_dispatch=False):
    b=m.ReviewBudget(limit,require_attempt_receipts=True)
    h,tickets=adapter(b,states,fault=fault)
    if pre_dispatch:
        original=h.observe
        def observe(rid):
            return replace(original(rid),dispatches=0,input_tokens=0,output_tokens=0)
        h=replace(h,observe=observe)
    try:
        h(); outcome="returned"
    except m.Refusal as exc:
        outcome=str(exc)
    return dict(case=name,outcome=outcome,ledger=b.status,invoked=len(tickets),
                cost=asdict(row(b)),attempts=asdict(physical(b)))

if __name__=="__main__":
    print(json.dumps(dict(synthetic=True,cases=[
        evaluate("retry_then_success",["retryable","succeeded"]),
        evaluate("retry_budget_exhausted",["retryable","succeeded"],limit=150),
        evaluate("cancelled_after_dispatch",["cancelled"]),
        evaluate("cancelled_before_dispatch",["cancelled"],pre_dispatch=True),
        evaluate("missing_readback",["retryable"],fault="missing"),
        evaluate("reported_hidden_retry",["retryable"],fault="hidden_retry"),
        evaluate("limit_mismatch",["retryable"],fault="output_limit"),
    ]),ensure_ascii=False,indent=2))
