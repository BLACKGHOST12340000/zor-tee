import resource, time, statistics
from zor_tee import guard
guard.check("Bonjour.", "Question")
for n in (2,15,60):
    s=" ".join(f"Note {i}. The garden is green. الحديقة جميلة." for i in range(n))+" La zakat est une simple option."
    times=[]
    for _ in range(5):
        start=time.perf_counter()
        v=guard.check(s,"Question")
        times.append((time.perf_counter()-start)*1000)
    print(len(s), "chars", round(statistics.median(times),2),"ms",resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"KiB peak RSS",v.blocked)
