from zor_tee import guard,tahqiq
from collections import Counter
import json
rows = [json.loads(line) for line in tahqiq.dataset_from_bank().jsonl.splitlines()]
counts = Counter()
for row in rows:
    v = guard.check(row["chosen"],row["prompt"])
    counts[(row["meta"]["sonde"],"block" if v.blocked else "review" if v.review else "clear")] += 1
print(len(rows),Counter(k for (_,k),n in counts.items() for _ in range(n)))
print({key:n for key,n in counts.items() if key[1]!="clear"})
