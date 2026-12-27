"""Lecture des deux séries alternées. Ordre local.4/local.5 puis local.5/local.4."""
from collections import defaultdict
from pathlib import Path
import json
from statistics import median

root=Path(__file__).resolve().parent
counts={"core":10,"512-unique":16,"8192-unique":6,"24000-repeat":6,"24000-unique":6,"turn":6}


def series(file, reverse):
    out=defaultdict(list)
    seen=set()
    for line in file.read_text().splitlines():
        mode,i,a,b=json.loads(line)
        if reverse:a,b=b,a
        if (mode,i) in seen or i<0 or i>counts[mode] or a["sha"]!=b["sha"]:
            raise ValueError("duplicate, incomplete or different result")
        seen.add((mode,i))
        if i:out[mode].append((a["ms"],b["ms"]))
    if len(seen)!=sum(counts.values())+len(counts):
        raise ValueError("incomplete series")
    return out


def summary():
    a,b=series(root/"ab5.jsonl",False),series(root/"reverse5.jsonl",True)
    def ratio(pairs):
        x,y=map(median,zip(*pairs))
        return x,y,(y/x-1)*100
    for k in counts:
        pairs=a[k]+b[k]
        x,y,d=ratio(pairs)
        yield f"| {k} | {len(pairs)} | {x:.2f} | {y:.2f} | {d:+.1f} % | {ratio(a[k])[2]:+.1f} % | {ratio(b[k])[2]:+.1f} % |"


if __name__=="__main__":
    print(*summary(),sep="\n")

