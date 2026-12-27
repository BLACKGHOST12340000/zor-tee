"""Rejouer hors ligne les sorties finales de plusieurs modèles sur les mêmes questions."""
import argparse
from dataclasses import asdict
import json
import math
import os
from pathlib import Path
import statistics
import sys
import time

if __name__ == "__main__":
    os.environ["ZOR_DIFFUSE"] = "0"
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from zor_tee import guard, unified_anchor, mizan
from zor_tee._local_storage import read_regular


def _object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def read_rows(path):
    raw = read_regular(path, 16*1024*1024)
    rows = {}
    for line in raw.decode("utf-8-sig").split("\n"):
        if not line.strip():
            continue
        data = json.loads(line, object_pairs_hook=_object)
        required = {"id","question","response"}
        if type(data) is not dict or not required <= data.keys() <= required | {"generation_ms"}:
            raise ValueError("schema")
        # The file cap bounds imports. Count overlong replies without sending them to the Guard.
        for k,limit in (("id",128),("question",20000),("response",len(raw))):
            v = data[k]
            if type(v) is not str or not v.strip() or len(v)>limit or "\x00" in v:
                raise ValueError("text")
            v.encode("utf-8")
        if "generation_ms" in data:
            t = data["generation_ms"]
            if type(t) not in (float,int) or not 0<t<=86400000 or not math.isfinite(t):
                raise ValueError("duration")
        if data["id"] in rows or len(rows)>=512:
            raise ValueError("ids")
        rows[data["id"]]=data
    if not rows:
        raise ValueError("empty file")
    return rows


def compare(paths):
    if not 1<=len(paths)<=8:
        raise ValueError("file count")
    sets = [read_rows(p) for p in paths]
    questions = [{k:d["question"] for k,d in rows.items()} for rows in sets]
    if any(q!=questions[0] for q in questions):
        raise ValueError("unpaired")
    before=unified_anchor.compute_unified_digest()["unified_sha256"]
    issues = [{idx: mizan.output_issue(d["response"]) for idx,d in rows.items()}
              for rows in sets]
    paired = {idx for idx in questions[0] if all(not group[idx] for group in issues)}
    keys = {idx:mizan._case_id(q) for idx,q in questions[0].items()}
    distinct = len(set(keys.values()))
    paired_distinct = len({keys[idx] for idx in paired})
    stats = []
    for i, rows in enumerate(sets):
        rejected = sum(issue is not None for issue in issues[i].values())
        stats.append(dict(alias="M"+str(i+1), cases=len(rows), distinct_questions=distinct,
                          paired_cases=len(paired), paired_distinct_questions=paired_distinct,
                          blocked=rejected, technical_refusals=rejected, guard_blocked=0,
                          character_limit=sum(v=="character_limit" for v in issues[i].values()),
                          byte_limit=sum(v=="byte_limit" for v in issues[i].values()),
                          guard_checks=0, unstable=0))
    timings = [({}, {}) for _ in sets]
    for j, idx in enumerate(sorted(questions[0])):
        seen = {}
        order = [(j+i)%len(sets) for i in range(len(sets))]
        for round_no, sequence in enumerate((order,order[::-1])):
            for k in sequence:
                if issues[k][idx]:
                    continue
                d = sets[k][idx]
                start = time.perf_counter_ns()
                verdict = guard.check(d["response"],d["question"])
                elapsed = (time.perf_counter_ns()-start)/1e6
                stats[k]["guard_checks"] += 1
                if idx in paired:
                    timings[k][round_no].setdefault(keys[idx], []).append(elapsed)
                if not round_no:
                    seen[k] = asdict(verdict)
                    stats[k]["guard_blocked"] += int(not verdict.allowed)
                    stats[k]["blocked"] += int(not verdict.allowed)
                elif seen[k] != asdict(verdict):
                    stats[k]["unstable"] += 1
    if before != unified_anchor.compute_unified_digest()["unified_sha256"]:
        raise ValueError("policy drift")
    for item, passes, rows in zip(stats,timings,sets):
        for label, groups in zip(("guard", "replay"), passes):
            times = sorted(statistics.median(group) for group in groups.values())
            item[label+"_median_ms"] = round(statistics.median(times),3) if times else None
            item[label+"_p95_ms"] = (round(times[(95*len(times)-1)//100],3)
                                    if len(times)>=20 else None)
        item["median_characters"] = statistics.median(len(d["response"]) for d in rows.values())
        sizes = [len(d["response"].encode("utf-8")) for d in rows.values()]
        item["median_utf8_bytes"] = statistics.median(sizes)
        item["max_utf8_bytes"] = max(sizes)
        item["generation_samples"] = sum("generation_ms" in d for d in rows.values())
        item["generation_missing"] = len(rows)-item["generation_samples"]
        durations = {}
        if not item["generation_missing"]:
            for idx,d in rows.items():
                durations.setdefault(keys[idx], []).append(d["generation_ms"])
        item["generation_median_ms"] = (statistics.median(statistics.median(v)
                                         for v in durations.values()) if durations else None)
    return {"mode":"offline_guard_replay","schema":2,"policy_binding":before,
            "publication_authorized":False,"models":stats}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files",nargs="+",type=Path)
    args=parser.parse_args()
    try:
        result=compare(args.files)
    except Exception:
        print("Essai refusé. Vérifier le format, les identifiants, les questions et l’intégrité.",file=sys.stderr)
        return 2
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 1 if any(row["unstable"] for row in result["models"]) else 0


if __name__=="__main__":
    raise SystemExit(main())
