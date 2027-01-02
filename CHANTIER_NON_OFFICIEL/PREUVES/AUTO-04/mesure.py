"""Synthetic paired development screen: same labels and fixed receipt costs."""
import tempfile,json,time
from pathlib import Path
from test_auto04 import screening_evaluator
from test_auto02 import limits,store
from test_evolution import bank,CTX

def measure(early):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp);s=store(path)
        t=time.perf_counter()
        event=s.evolve(bank(path,"dev"),bank(path,"reserve"),evaluate=screening_evaluator,
                       limits=limits(),early_reject=early)
        return dict(early_reject=early,status=event["status"],
                  evaluations=event["campaign"]["completed"],synthetic_tokens=event["campaign"]["known_tokens"],
                  reserve_evaluated=event.get("reserve_evaluated"),profile=s.profile(CTX),
                  screened_early=event.get("screened_early",[]),wall_seconds=round(time.perf_counter()-t,3))
if __name__=="__main__":
    import sys
    print(json.dumps(measure(sys.argv[1]=="after"),indent=2))
