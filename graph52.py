from itertools import product
from zor_tee.source_entailment import compare_sources
edges=list(product(range(3),repeat=2))
count=0
for mask in range(512):
    active=[edge for i,edge in enumerate(edges) if mask & (1<<i)]
    for extra in [False,True]:
        docs=["File r0 is approved.","File r0 is not approved."]
        if extra:
            docs.append("File r1 is approved.")
        docs.extend(f"If r{a} is approved, then r{b} is approved." for a,b in active)
        # Only simple paths to r2 from r0 or r1 matter in this three-node graph.
        clean=extra and (1,2) in active
        disputed=(0,2) in active or ((0,1) in active and (1,2) in active)
        expected="supported" if clean else "conflict" if disputed else "unclear"
        for bundle in [docs,docs[::-1]]:
            assert compare_sources(bundle,"File r2 is approved.").state==expected, bundle
            count+=1
print(count, "graph checks OK")
