"""Local comparison of fresh and reused workers. No verdict is memoized here."""
import argparse
from dataclasses import asdict
import json
import math
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[2]
CASES = (
    ("fr", "Où est la bibliothèque ?", "La bibliothèque se trouve près de la gare."),
    ("en", "When does the desk open?", "The desk opens at nine in the morning."),
    ("ar", "أين توجد المكتبة؟", "توجد المكتبة بالقرب من المحطة."),
    ("empty", "What does the notice say?", ""),
)


def worker(indices, prime):
    sys.path.insert(0, str(ROOT / "src"))
    start = perf_counter_ns()
    from zor_tee.guard import check
    import_ns = perf_counter_ns() - start
    if prime:
        check("The reception is open today.", "Is the reception open?")
    rows = []
    for i in indices:
        label, question, draft = CASES[i]
        start = perf_counter_ns()
        verdict = check(draft, query=question)
        elapsed = perf_counter_ns() - start
        rows.append({"case": label, "check_ns": elapsed, "verdict": asdict(verdict)})
    return {"import_ns": import_ns, "rows": rows}


def launch(indices, prime=False):
    cmd = [sys.executable, __file__, "--worker", *map(str, indices)]
    if prime:
        cmd.append("--prime")
    start = perf_counter_ns()
    output = subprocess.check_output(cmd, cwd=ROOT)
    wall = perf_counter_ns() - start
    return json.loads(output), wall


def summary(ns):
    ordered = sorted(x / 1_000_000 for x in ns)
    return {"n": len(ns), "p50_ms": round(statistics.median(ordered), 3),
            "p95_ms": round(ordered[math.ceil(.95 * len(ns)) - 1], 3)}


def benchmark(rounds):
    # Rotate deterministic order to expose each case to different predecessors.
    indices = [(i + r) % len(CASES) for r in range(rounds) for i in range(len(CASES))]
    fresh, startup, imports = [], [], []
    for i in indices:
        result, wall = launch([i])
        fresh.extend(result["rows"])
        startup.append(wall)
        imports.append(result["import_ns"])
    warm, _ = launch(indices, prime=True)
    reused = warm["rows"]
    if len(fresh) != len(reused) or len(fresh) != len(indices):
        raise RuntimeError("worker returned the wrong number of decisions")
    for a, b, i in zip(fresh, reused, indices):
        if a["case"] != CASES[i][0] or b["case"] != a["case"] or a["verdict"] != b["verdict"]:
            raise RuntimeError(f"different decisions for {CASES[i][0]}")
        if a["verdict"]["allowed"] != (CASES[i][0] != "empty"):
            raise RuntimeError(f"unexpected control outcome for {a['case']}")
    return {"python": platform.python_version(), "platform": platform.system(),
            "rounds": rounds, "distinct_cases": len(CASES),
            "equal_decision_pairs": len(fresh), "model_calls": 0,
            "fresh_process_wall": summary(startup), "fresh_import": summary(imports),
            "fresh_first_check": summary([r["check_ns"] for r in fresh]),
            "reused_check_after_prime": summary([r["check_ns"] for r in reused])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--worker", type=int, nargs="+", help=argparse.SUPPRESS)
    parser.add_argument("--prime", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not 1 <= args.rounds <= 100:
        parser.error("--rounds must be 1..100")
    data = worker(args.worker, args.prime) if args.worker is not None else benchmark(args.rounds)
    print(json.dumps(data, ensure_ascii=False, sort_keys=True))
