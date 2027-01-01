"""Reproducible synthetic review-call comparison. Run from repository root."""
import json
from dataclasses import asdict
from zor_tee import mizan as m, host_publication as pub
from test_mizan03 import LANG_CASES, options, wrap_options, costs

rows = []
for language in LANG_CASES:
    for missing in (None, 0, 1, 2):
        q,a,rv=options(language,missing)
        values=[]
        for short in (False,True):
            budget=m.ReviewBudget(5000)
            wrapped,records=wrap_options(rv,budget)
            result=pub.decide_display(q,a,enabled=True,economize_review=short,**wrapped)
            assert budget.status=="ok"
            values.append(dict(action=result.action,status=result.review_status,
                               calls=len(records),tokens=costs(budget),
                               roles=[asdict(r) for r in budget.costs() if r.calls]))
        assert values[0]["action"]==values[1]["action"]==("kept" if missing is None else "withheld")
        rows.append(dict(language=language,missing=missing,expected=values[0]["action"],
                         exhaustive=values[0],short_circuit=values[1]))
def total(kind,key):
    return sum(r[kind][key] for r in rows)
report=dict(method="Synthetic fixture: 100 input + 10 output tokens per callback, not real inference",
            rows=rows,aggregate=dict(exhaustive_calls=total("exhaustive","calls"),
            short_circuit_calls=total("short_circuit","calls"),
            exhaustive_tokens=total("exhaustive","tokens"),
            short_circuit_tokens=total("short_circuit","tokens"),
            accepted=sum(r["expected"]=="kept" for r in rows),
            expected_abstentions=sum(r["expected"]=="withheld" for r in rows)))
print(json.dumps(report,ensure_ascii=False,indent=2))
