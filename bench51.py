from tempfile import TemporaryDirectory
from statistics import median
from time import perf_counter
from zor_tee import antiamnesia, rag, hifz
with TemporaryDirectory(dir=".") as d:
    m = antiamnesia.MemoryStore(d+"/m", secret="test"*10)
    i = rag.RagIndex(d+"/r", secret="test"*10)
    h = hifz.HifzStore(d+"/h")
    for n in range(10):
        text = f"Le jardin contient {n+1} fleurs jaunes."
        assert m.capture(text, source="fixture").stored
    assert i.add_memory_store(m)[0] == 10
    assert h.learn("fleurs jardin", text)["stored"]
    for name, read in [("recent10", lambda: m.recent(10)),
                       ("retrieve5", lambda: i.retrieve("fleurs jardin", k=5).fragments),
                       ("peek1", lambda: h.peek("fleurs jardin").answer)]:
        samples = []
        for _ in range(11):
            start = perf_counter()
            assert read()
            samples.append((perf_counter()-start)*1000)
        print(name, round(median(samples[1:]), 3), "ms")
