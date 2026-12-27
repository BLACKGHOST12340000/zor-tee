"""Préparer une étude locale à partir de mesures de référence. Aucun appel réseau."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from zor_tee import mizan as m


def prepare_study(raw, samples, *, train=60, reserve=30, repeats=3):
    """Use only completed reference turns, keep every non-output setting intact."""
    engine, grid = m.decode_plan(raw)
    base = grid[0]
    anchor = m.binding(engine)
    reference = m._digest(m.asdict(base))
    m._need(type(samples) is list and 1 <= len(samples) <= 4096, "samples")
    for row in samples:
        m._need(type(row) is dict and set(row) == {
            "binding", "profile", "input", "output", "finish", "action"
        } and row["binding"] == anchor and row["profile"] == reference,
                "sample_identity")
        m._need(row["finish"] == "stop" and row["action"] == "kept",
                "incomplete_reference")
        m._need(m._int(row["input"], 1, engine.context - engine.reserve - base.output)
                and m._int(row["output"], 1, base.output), "sample_tokens")
    prompt = max(r["input"] for r in samples)
    longest = max(r["output"] for r in samples)
    room = engine.context - engine.reserve - prompt
    # Retain only the closest tested lower/upper bounds on this one axis.
    pool = {p.output for p in grid if p == m.replace(base, output=p.output)
            and longest <= p.output <= room}
    lower = max((n for n in pool if n < base.output), default=None)
    upper = min((n for n in pool if n > base.output), default=None)
    targets = [x for x in (lower, upper) if x is not None]
    m._need(targets, "no_compatible_alternative")
    plan = json.loads(raw)
    plan["axes"] = {"output": targets}
    _, profiles = m.decode_plan(m._json(plan))
    cost = m.plan_cost(engine, profiles, train, reserve, repeats=repeats,
                       max_prompt_tokens=prompt)
    m._need(cost["balanced"] and cost["within_limit"], "study_size")
    m._need(m.binding(engine) == anchor, "stale_plan")
    return dict(plan=plan, cost=cost, binding=anchor, profile=reference,
                samples=len(samples), max_input=prompt, max_output=longest,
                train=train, reserve=reserve, repeats=repeats, activated=False)


def unique(pairs):
    obj = dict(pairs)
    m._need(len(obj) == len(pairs), "duplicate_key")
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config")
    parser.add_argument("samples", nargs="?")
    parser.add_argument("--train", type=int, default=60)
    parser.add_argument("--reserve", type=int, default=30)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--plan-only", action="store_true")
    args = parser.parse_args()
    try:
        raw = m.disk.read_regular(args.config, 65536)
        if args.samples:
            rows = json.loads(m.disk.read_regular(args.samples, 2**21).decode("utf8"),
                              object_pairs_hook=unique)
            report = prepare_study(raw, rows, train=args.train,
                                   reserve=args.reserve, repeats=args.repeats)
            if args.plan_only:
                report = report["plan"]
        else:
            m._need(not args.plan_only, "samples_required")
            engine, grid = m.decode_plan(raw)
            report = dict(binding=m.binding(engine), profile=m._digest(m.asdict(grid[0])),
                          model=engine.model, role=m.tafakkur.MODEL_PROFILES[engine.family].system_slot,
                          activated=False)
        print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))
    except Exception as exc:
        print(json.dumps(dict(refused=str(exc) if type(exc) is m.Refusal else "invalid_input")),
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
