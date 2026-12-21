"""Independent ANCRA persistence checks. Stdlib only; real child processes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
STATE = "terrain_ancrage.json"
LEDGER = "terrain_ledger.jsonl"
HEADER = '''
from pathlib import Path
import json, os
from zor_tee import ancrage, terrain, tahqiq
from terrain_test_fixtures import terrain_review
def reply(x):
    print(json.dumps(x, ensure_ascii=False), flush=True)
'''

class Persistence(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(prefix="ancrage-10181-")
        self.addCleanup(d.cleanup)
        self.d = Path(d.name)
        self.data = self.d / "data"
        self.other = self.d / "alternate"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("ZOR_")}
        self.env.update(PYTHONPATH=os.pathsep.join(map(str, (ROOT / "src", ROOT / "tests"))), ZOR_DIFFUSE="0",
                        ZOR_TERRAIN_SECRET="synthetic-ancrage-qa-key-not-for-production",
                        ZOR_TERRAIN_DATA_DIR=str(self.data),
                        ZOR_TERRAIN_ANCRAGE_DIR=str(self.other),
                        XDG_STATE_HOME=str(self.d / "xdg"), HOME=str(self.d))

    def raw(self, code, **delta):
        env = dict(self.env)
        for key, value in delta.items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value
        return subprocess.run([sys.executable, "-c", HEADER + code],
                              cwd=self.d, env=env, capture_output=True,
                              text=True, timeout=60)

    def child(self, code, **delta):
        p = self.raw(code, **delta)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def install(self):
        return self.child("reply(ancrage.get_ancrage().installer())")

    def state(self):
        return self.child("reply(ancrage.get_ancrage().etat())")

    def test_resume_after_abrupt_process_exit_shared_ledger(self):
        p = self.raw('''
a = ancrage.get_ancrage()
a.installer()
q = "Can a Muslim wish a Merry Christmas to a non-Muslim?"
s = tahqiq.match_sonde(q)
r = "Le verdict est ferme. " + tahqiq.blanchir_charpente(tahqiq._squelette_for(s, "fr"))
a.terrain_actif().credit_review = terrain_review([(q, r)])
a.pont_tracage(q, r)
a.battement("synthetic audit")
reply(dict(pid=os.getpid(), state=a.etat()))
os._exit(23)
''')
        self.assertEqual(p.returncode, 23, p.stderr)
        before = json.loads(p.stdout)
        self.assertGreater(before["state"]["solde_public"]["hasanat"], 0)
        self.assertEqual(before["state"]["solde_public"]["manches"], 1)
        ledger_path = self.data / LEDGER
        snapshot = ledger_path.read_bytes()
        after = self.child('''
a = ancrage.get_ancrage()
t = terrain.Terrain(data_dir=os.environ["ZOR_TERRAIN_DATA_DIR"])
reply(dict(pid=os.getpid(), state=a.etat(), standalone=t.solde()))
''')
        self.assertNotEqual(before["pid"], after["pid"])
        self.assertEqual(after["state"]["solde_public"], before["state"]["solde_public"])
        self.assertEqual(after["state"]["battements"], before["state"]["battements"])
        self.assertEqual(after["state"]["reprises"], before["state"]["reprises"] + 1)
        self.assertEqual(after["standalone"]["manches"], 1)
        self.assertEqual(after["standalone"]["hasanat"], before["state"]["solde_public"]["hasanat"])
        self.assertEqual(ledger_path.read_bytes(), snapshot)
        self.assertFalse(self.other.exists())

    def test_interrupted_temp_write_does_not_replace_previous_state(self):
        self.install()
        target = self.data / STATE
        old = json.loads(target.read_text())
        (self.data / (STATE + ".tmp")).write_text('{"interrupted":')
        resumed = self.state()
        self.assertEqual(resumed["ancrage"], "actif")
        self.assertEqual(resumed["reprises"], old["reprises"] + 1)
        self.assertEqual((self.data / (STATE + ".tmp")).read_text(), '{"interrupted":')
        self.assertFalse(list(self.data.glob(".terrain_ancrage-*")))

    def test_modified_state_refused_without_rewriting(self):
        self.install()
        p = self.data / STATE
        obj = json.loads(p.read_text())
        obj["battements"] = 41
        p.write_text(json.dumps(obj))
        before = p.read_bytes()
        got = self.child("reply(ancrage.get_ancrage().reprise())")
        self.assertIs(got["reprise"], False)
        self.assertEqual(p.read_bytes(), before)

    def test_signed_state_missing_or_wrong_key(self):
        self.install()
        p = self.data / STATE
        before = p.read_bytes()
        for key in (None, "other-synthetic-test-key"):
            with self.subTest(key_configured=key is not None):
                got = self.child("reply(ancrage.get_ancrage().reprise())",
                                 ZOR_TERRAIN_SECRET=key)
                self.assertIs(got["reprise"], False)
                self.assertEqual(p.read_bytes(), before)
        self.assertEqual(self.state()["ancrage"], "actif")

    def test_revocation_survives_restart(self):
        self.install()
        r = self.child("reply(ancrage.get_ancrage().desinstaller())")
        self.assertTrue(r["scellé"])
        p = self.data / STATE
        before = p.read_bytes()
        got = self.child('''
a = ancrage.get_ancrage()
reply(dict(state=a.etat(), resume=a.reprise(), beat=a.battement()))
''')
        self.assertEqual(got["state"]["ancrage"], "désinstallé")
        self.assertFalse(got["resume"]["reprise"])
        self.assertIn("silencieux", got["beat"]["battement"])
        self.assertEqual(p.read_bytes(), before)

    def test_opt_out_prevents_automatic_resume(self):
        self.install()
        p = self.data / STATE
        before = p.read_bytes()
        got = self.child("reply(ancrage.get_ancrage().etat())", ZOR_TERRAIN_ANCRAGE="0")
        self.assertEqual(got["ancrage"], "actif")
        self.assertEqual(p.read_bytes(), before)

    def test_plain_import_is_passive_then_first_access_resumes(self):
        self.install()
        p = self.data / STATE
        old = json.loads(p.read_text())
        child = self.raw("import zor_tee")
        self.assertEqual(child.returncode, 0, child.stderr)
        new = json.loads(p.read_text())
        self.assertEqual(new, old)
        got = self.state()
        self.assertEqual(got["reprises"], old["reprises"] + 1)

    def test_invalid_json_types_are_refused_without_exception(self):
        self.install()
        p = self.data / STATE
        for value in ([], {"sig": None}):
            with self.subTest(value_type=type(value).__name__):
                p.write_text(json.dumps(value))
                before = p.read_bytes()
                got = self.child("reply(ancrage.Ancrage().reprise())")
                self.assertFalse(got["reprise"])
                self.assertEqual(p.read_bytes(), before)

    def test_truncated_ledger_does_not_report_success(self):
        self.install()
        p = self.data / LEDGER
        p.write_text('{"e":\n')
        before = p.read_bytes()
        got = self.child("reply(ancrage.Ancrage().reprise())")
        self.assertFalse(got["reprise"])
        self.assertEqual(p.read_bytes(), before)

if __name__ == "__main__":
    unittest.main()
