"""Local Ollama summary. One complete, non-streamed chat response per line."""
import argparse
import json
import math
import os
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT/"src"))
    os.environ["ZOR_DIFFUSE"] = "0"
from zor_tee.mizan import ollama_rates
from zor_tee._local_storage import regular_fd


def unique(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("duplicate")
    return values


def analyse(stream):
    rows = []
    rejected = 0
    overlaps = 0
    model = None
    consumed = 0
    while True:
        raw = stream.readline(1048577)
        if not raw:
            break
        consumed += len(raw)
        if consumed > 128*1024*1024 or len(raw)>1048576 or len(rows)+rejected >= 10000:
            raise ValueError("limit")
        try:
            item = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
            rates = ollama_rates(item)
            identity = item["model"]
            if type(identity) is not str or not identity.strip() or len(identity)>256:
                raise ValueError("model")
        except (TypeError, ValueError, KeyError, RecursionError):
            rejected += 1
            continue
        if model is None:
            model = identity
        if identity != model:
            raise ValueError("mixed_models")
        if (item.get("prompt_eval_duration") or 0) + item["eval_duration"] > item["total_duration"]:
            overlaps += 1
        rows.append((rates,item["eval_count"],item["eval_duration"]))
    if not rows:
        raise ValueError("no_data")
    times = sorted(x["server_ms"] for x,_,_ in rows)
    n = len(times)
    q = max(1,n//4)
    first = statistics.median(r["eval_tps"] for r,_,_ in rows[:q])
    last = statistics.median(r["eval_tps"] for r,_,_ in rows[-q:])
    return dict(valid=n, excluded=rejected, phase_sum_above_total=overlaps, server_median_ms=statistics.median(times),
                server_p95_ms=times[math.ceil(.95*n)-1] if n>=20 else None,
                server_p99_ms=times[math.ceil(.99*n)-1] if n>=100 else None,
                aggregate_decode_tps=sum(c for _,c,_ in rows)*1e9/sum(d for _,_,d in rows),
                median_decode_tps=statistics.median(r["eval_tps"] for r,_,_ in rows),
                last_vs_first_quarter_tps_percent=100*(last/first-1) if n>=20 else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file",type=Path)
    args=parser.parse_args()
    try:
        with os.fdopen(regular_fd(args.file, os.O_RDONLY), "rb") as stream:
            if os.fstat(stream.fileno()).st_size > 128*1024*1024:
                raise ValueError("invalid_file")
            summary=analyse(stream)
    except (OSError, ValueError):
        print("Fichier refusé. Vérifier les limites, le modèle commun et les compteurs.")
        return 2
    print(json.dumps(summary, indent=2))
    return 1 if summary["excluded"] else 0


if __name__=="__main__":
    raise SystemExit(main())
