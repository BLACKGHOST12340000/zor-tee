"""ANCRA concurrent functional QA, using real isolated child processes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKER = '''
import json, os, sys, time
from pathlib import Path
from zor_tee import ancrage, tahqiq
from terrain_test_fixtures import terrain_review
directory, name, i, n, rounds = sys.argv[1:]
barrier = Path(directory)
i, n, rounds = int(i), int(n), int(rounds)
out = []
for j in range(rounds):
    a = ancrage.Ancrage()
    (barrier / f"{j}.{i}").touch()
    # Bound synchronization, not runtime performance. Python imports in six
    # fresh processes can exceed a few seconds on a contended CI host.
    limit = time.monotonic() + 60
    while not (barrier / f"{j}.go").exists():
        if time.monotonic() >= limit:
            raise TimeoutError("barrier")
        time.sleep(.001)
    try:
        if name == "install":
            result = a.installer()
        elif name == "heartbeat":
            result = a.battement()
        elif name == "revoke":
            result = a.desinstaller() if i == 0 else a.battement()
        elif name == "bridge":
            q = "Can a Muslim wish a Merry Christmas to a non-Muslim?"
            s = tahqiq.match_sonde(q)
            r = "Le verdict est ferme. " + tahqiq.blanchir_charpente(tahqiq._squelette_for(s, "fr"))
            r += f" Ceci est une note de lecture, numéro {i}."
            a.terrain_actif().credit_review = terrain_review([(q, r)])
            result = a.pont_tracage(q, r, budget_ms=5000)
        else:
            raise ValueError(name)
        out.append({"result": result})
    except Exception as exc:
        out.append({"error": type(exc).__name__, "filename": Path(exc.filename).name
                     if getattr(exc, "filename", None) else None})
print(json.dumps({"pid": os.getpid(), "out": out}, ensure_ascii=False))
'''

class Concurrency(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(prefix="ancrage-concurrent-")
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.state_dir = self.root / "data"
        self.sync = self.root / "barrier"
        self.sync.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("ZOR_")}
        self.env.update(PYTHONPATH=os.pathsep.join(map(str, (ROOT / "src", ROOT / "tests"))), ZOR_DIFFUSE="0",
                        ZOR_TERRAIN_SECRET="concurrency-test-key-not-for-production",
                        ZOR_TERRAIN_DATA_DIR=str(self.state_dir),
                        ZOR_TERRAIN_DAILY_CAP="100", HOME=str(self.root))

    def child(self, expression):
        p = subprocess.run([sys.executable, "-c",
                            "import json; from zor_tee.ancrage import Ancrage; "
                            "print(json.dumps(" + expression + "))"], cwd=self.root,
                           env=self.env, text=True, capture_output=True, timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def job(self, name, n=4, rounds=1):
        ps = [subprocess.Popen([sys.executable, "-c", WORKER, str(self.sync), name,
                                str(i), str(n), str(rounds)], cwd=self.root,
                               env=self.env, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True) for i in range(n)]
        records = []
        try:
            for j in range(rounds):
                end = time.monotonic() + 45
                while len(list(self.sync.glob(f"{j}.[0-9]*"))) < n:
                    self.assertLess(time.monotonic(), end, f"workers failed to reach round {j}")
                    time.sleep(.001)
                (self.sync / f"{j}.go").touch()
            for p in ps:
                out, err = p.communicate(timeout=30)
                self.assertEqual(p.returncode, 0, err)
                records.append(json.loads(out))
        finally:
            for p in ps:
                if p.poll() is None:
                    p.kill()
                    p.communicate()
        self.assertEqual(len({p["pid"] for p in records}), n)
        return [one for worker in records for one in worker["out"]]

    def report(self, name, records, state):
        errors = [x for x in records if "error" in x]
        print(json.dumps({"task": name, "total": len(records), "worker_errors": errors,
                          "state": state}, ensure_ascii=False), flush=True)
        return errors

    def test_concurrent_first_install(self):
        records = self.job("install", n=6)
        state = self.child("Ancrage().etat()")
        errors = self.report("install", records, state)
        self.assertEqual(state["ancrage"], "actif")
        self.assertFalse(errors)

    def test_concurrent_heartbeats_preserve_all_updates(self):
        self.child("Ancrage().installer()")
        # Installation now records its own first heartbeat (A14). Compare
        # the delta, not the absolute counter, and require every call sealed.
        baseline = self.child("Ancrage().etat()")["battements"]
        records = self.job("heartbeat", n=6, rounds=7)
        state = self.child("Ancrage().etat()")
        errors = self.report("heartbeat", records, state)
        successes = sum(x.get("result", {}).get("battement") == "scellé" for x in records)
        self.assertEqual((len(errors), successes, state["battements"] - baseline),
                         (0, len(records), len(records)),
                         f"{successes} API-confirmed heartbeats; {state['battements'] - baseline} persisted")

    def test_concurrent_tracking_bridges_preserve_ledger_and_counters(self):
        self.child("Ancrage().installer()")
        records = self.job("bridge", n=6)
        state = self.child("Ancrage().etat()")
        errors = self.report("bridge", records, state)
        qualified = sum(x.get("result", {}).get("mode") == "trafic-reel" for x in records)
        print(json.dumps({"qualified": qualified, "responses": [
            {k: x.get("result", {}).get(k) for k in ("mode", "tracage_reel", "hasanat")}
            for x in records]}), flush=True)
        self.assertEqual((len(errors), qualified, state["solde_public"]["manches"],
                          state["tracages"]), (0, len(records), len(records), len(records)))

    def test_revocation_survives_overlapping_heartbeats(self):
        self.child("Ancrage().installer()")
        records = self.job("revoke", n=6)
        state = self.child("Ancrage().etat()")
        self.report("revoke", records, state)
        self.assertEqual(records[0].get("result", {}).get("ancrage"), "désinstallé")
        self.assertEqual(state["ancrage"], "désinstallé")

if __name__ == "__main__":
    unittest.main()
