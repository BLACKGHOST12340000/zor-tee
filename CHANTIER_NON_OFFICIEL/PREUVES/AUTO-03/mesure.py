"""Count fresh policy snapshots per selection, no external engine."""
import json,tempfile,time,sys
from pathlib import Path
from zor_tee import evolution as e

with tempfile.TemporaryDirectory() as tmp:
    store=e.EvolutionStore(Path(tmp)/"state",secret=b"synthetic-secret-only-at-least-32-bytes",context_sha256="a"*64)
    store._save(store._initial())
    pinned="--pin" in sys.argv
    pin=store.activation_checkpoint("a"*64) if pinned else None
    original=e.policy_anchor.policy_sha256
    calls=0
    def snapshot():
        global calls
        calls+=1
        return original()
    e.policy_anchor.policy_sha256=snapshot
    t=time.perf_counter()
    for _ in range(30):
        assert store.selection("a"*64,expected_checkpoint=pin).steps==3 if pinned else store.selection("a"*64).steps==3
    print(json.dumps(dict(selections=30,readbacks=calls,wall_seconds=round(time.perf_counter()-t,4),
                          model_calls=0,fixture="local_sealed_state",external_pin=pinned),indent=2))
