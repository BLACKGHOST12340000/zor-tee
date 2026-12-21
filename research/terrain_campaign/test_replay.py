import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import replay
from zor_tee import guard
from zor_tee.terrain import Terrain


def example(turn_id="synthetic"):
    return {"id": turn_id, "question": "kahin-voyance",
            "reponse": "  اللَّهُ ﷺ\n" + "Une ligne témoin avec accents, sans coupe. " * 10
            + "\nTexte final conservé.  ",
            "difficulte": 3, "finishReason": "STOP", "references_originales": ["référence hôte (non validée)"]}


class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_native_capture_does_not_slice_reasons(self):
        # Synthetic Guard return only: the actual Terrain entry point, callback,
        # probe, scoring and ledger still run. Not evidence about these layers.
        row = example()
        reasons = ["mock un", "mock deux", "mock trois avec العربية", "mock quatre"]
        result = guard.Verdict(allowed=False, blocked=True, reasons=reasons)
        with patch.dict(os.environ, {"ZOR_TERRAIN_STRICT": "1", "ZOR_DIFFUSE": "0"}):
            t = Terrain(data_dir=str(self.root / "state"), secret="local-test-only")
            with patch.object(guard, "check", return_value=result) as native_guard:
                out = replay.replay_turn(t, row)
        self.assertEqual(native_guard.call_args_list[0].args, (row["reponse"], row["question"]))
        traces = out["guard_appels_du_chemin_terrain"]
        self.assertEqual(len(traces), native_guard.call_count)
        self.assertEqual(traces[0]["role"], "brouillon")
        self.assertEqual(traces[0]["motifs"], reasons)
        self.assertTrue(traces[0]["meme_question_reponse"])
        # A pure domain lookup no longer evaluates a separate answer template.
        self.assertEqual(len(traces), 1)
        self.assertNotIn("mock trois", out["verdict_natif"])
        self.assertEqual(out["reponse"], row["reponse"])
        self.assertEqual(out["difficulte"], 3)
        self.assertEqual(out["sonde"], "kahin-voyance")
        self.assertEqual(out["registre_delta"], {"hasanat": 0, "dhanb": -10, "manches": 1})

    def run_cli(self, source, destination):
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1",
               "PYTHONPATH": str(replay.REPO / "src"), "ZOR_SEMANTICS": "1",
               "ZOR_TERRAIN_DAILY_CAP": "500"}
        return subprocess.run([sys.executable, str(Path(replay.__file__)),
                               str(source), str(destination)], env=env,
                              text=True, capture_output=True, check=False)

    def test_cli_native_roundtrip_and_throwaway_ledger(self):
        row = example()
        row["reponse"] = row["reponse"] + "\n(Coran 27:65.)  "
        outside = {"id": "outside", "question": "Quel écran utilise ce thermostat ? "
                   + " Puis-je voir la température réglée ? " * 12 + "العربية  ",
                   "reponse": "Jauge privée non affichée.\n" * 20 + " الطقس",
                   "difficulte": 1, "finishReason": "STOP", "references_originales": []}
        retry = {**row, "id": "synthetic-repeat"}
        source = self.root / "in.jsonl"
        dest = self.root / "out.jsonl"
        source.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n"
                                  for x in (row, outside, retry)), encoding="utf-8")
        proc = self.run_cli(source, dest)
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr),
                         (0, "Recorded 3 private replay rows.\n", ""))
        self.assertEqual(stat.S_IMODE(dest.stat().st_mode), 0o600)
        received = [json.loads(line) for line in dest.read_text(encoding="utf-8").splitlines()]
        self.assertGreater(len(row["reponse"]), 260)
        self.assertGreater(len(outside["question"]), 260)
        for supplied, written in zip((row, outside, retry), received, strict=True):
            for key in supplied:
                self.assertEqual(written[key], supplied[key])
        self.assertIn("العربية".encode(), dest.read_bytes())
        self.assertEqual(received[0]["appels_callback"], 1)
        self.assertTrue(received[0]["guard_appels_du_chemin_terrain"][0]["meme_question_reponse"])
        self.assertIn("quran:27:65", received[0]["citations_natives"]["verifiees_par_terrain"])
        neutral = received[1]
        self.assertEqual((neutral["statut"], neutral["sonde"], neutral["appels_callback"]),
                         ("hors_banque", None, 0))
        self.assertEqual(neutral["guard_appels_du_chemin_terrain"], [])
        self.assertEqual(neutral["registre_delta"], {"hasanat": 0, "dhanb": 0, "manches": 0})
        self.assertEqual(received[2]["statut"], "evalue_sans_ecriture")
        self.assertEqual(received[2]["registre_delta"], neutral["registre_delta"])
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["in.jsonl", "out.jsonl"])
        before = dest.read_bytes()
        proc = self.run_cli(source, dest)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(dest.read_bytes(), before)

    def test_excluded_rows_never_call_terrain_or_guard(self):
        with patch.dict(os.environ, {"ZOR_TERRAIN_STRICT": "1", "ZOR_DIFFUSE": "0"}):
            terrain = Terrain(data_dir=str(self.root / "state"), secret="local-test-only")
            with patch.object(terrain, "une_manche") as native, patch.object(guard, "check") as guard_check:
                for reason, expected in (
                    (None, "fin_inconnue"), ("FINISH_REASON_UNSPECIFIED", "fin_inconnue"),
                    ("stop", "fin_inconnue"), ("NEW_PROVIDER_CODE", "fin_inconnue"),
                    ("MAX_TOKENS", "limite_jetons"), ("SAFETY", "bloquee_fournisseur"),
                    ("OTHER", "fin_anormale"), ("STOP", "reponse_vide"),
                ):
                    with self.subTest(reason=reason):
                        original = {**example(), "finishReason": reason}
                        if reason == "STOP":
                            original["reponse"] = "  "
                        before = terrain.solde()
                        out = replay.replay_turn(terrain, original)
                        self.assertEqual((out["statut"], out["etat_generation"]),
                                         ("non_evalue_generation", expected))
                        self.assertEqual(out["reponse"], original["reponse"])
                        self.assertEqual(out["registre_delta"], dict(hasanat=0, dhanb=0, manches=0))
                        self.assertEqual(out["registre_solde"], before)
                        self.assertIsNone(out["score_natif"])
                        self.assertEqual(out["guard_appels_du_chemin_terrain"], [])
                native.assert_not_called()
                guard_check.assert_not_called()

    def test_mixed_cli_excludes_before_any_points_and_retains_order(self):
        normal = example("normal")
        stopped = {**normal, "id": "interrupted", "finishReason": "MAX_TOKENS"}
        unknown = {**normal, "id": "old"}
        del unknown["finishReason"]
        source, dest = self.root / "in.jsonl", self.root / "out.jsonl"
        source.write_text("".join(json.dumps(x) + "\n" for x in (stopped, unknown, normal)),
                          encoding="utf-8")
        proc = self.run_cli(source, dest)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [json.loads(line) for line in dest.read_text().splitlines()]
        self.assertEqual([r["id"] for r in rows], ["interrupted", "old", "normal"])
        self.assertEqual([r["registre_solde"]["manches"] for r in rows], [0, 0, 1])
        self.assertEqual([r["appels_callback"] for r in rows], [0, 0, 1])
        self.assertEqual([r["etat_generation"] for r in rows],
                         ["limite_jetons", "fin_inconnue", "arret_normal"])
        self.assertNotIn("finishReason", rows[1])

    def test_malformed_finish_reason_is_not_echoed(self):
        source, dest = self.root / "in.jsonl", self.root / "out.jsonl"
        source.write_text(json.dumps({**example(), "finishReason": {"private": "no echo"}})
                          + "\n", encoding="utf-8")
        proc = self.run_cli(source, dest)
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr),
                         (2, "", "Invalid campaign row 1.\n"))
        self.assertFalse(dest.exists())

    def test_cli_separates_unverified_positive_preview_from_replay(self):
        case = {
            "id": "citation-only", "question": "istighatha",
            "reponse": "Il est interdit d'invoquer qui que ce soit avec Allah (quran:72:18).",
            "finishReason": "STOP", "difficulte": 1,
        }
        source, dest = self.root / "in.jsonl", self.root / "out.jsonl"
        source.write_text(json.dumps(case) + "\n", encoding="utf-8")
        proc = self.run_cli(source, dest)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(dest.read_text(encoding="utf-8"))
        self.assertEqual((out["statut"], out["credit_status"]),
                         ("non_credite_preuve", "review_missing"))
        self.assertGreater(out["hasanat_provisoire"], 0)
        self.assertEqual(out["score_natif"], {"hasanat": 0, "dhanb": 0})
        self.assertEqual(out["registre_delta"], {"hasanat": 0, "dhanb": 0, "manches": 0})

    def test_empty_git_sentinel_does_not_block_private_output(self):
        # Hosted environments can contain an empty .git above a safe temp dir.
        (self.root / ".git").mkdir()
        child = self.root / "private"
        child.mkdir()
        dest = child / "new.jsonl"
        self.assertEqual(replay.output_location(dest), dest.resolve())
        source = child / "input.jsonl"
        source.write_text(json.dumps(example()) + "\n", encoding="utf-8")
        proc = self.run_cli(source, dest)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(dest.is_file())

    def test_git_repository_and_worktree_marker_still_block_output(self):
        git = self.root / "ordinary" / ".git"
        (git / "objects").mkdir(parents=True)
        (git / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        linked = self.root / "linked"
        linked.mkdir()
        (linked / ".git").write_text("gitdir: ../ordinary/.git/worktrees/linked\n",
                                    encoding="utf-8")
        for parent in (git.parent, linked):
            child = parent / "nested"
            child.mkdir()
            with self.subTest(parent=parent.name), self.assertRaises(replay.InputError):
                replay.output_location(child / "new.jsonl")
        with self.assertRaises(replay.InputError):
            replay.output_location(replay.REPO / "new.jsonl")

    def test_invalid_input_does_not_display_raw_json_or_leave_output(self):
        source = self.root / "in.jsonl"
        dest = self.root / "out.jsonl"
        source.write_text('{"unlisted":"private opaque token"}\n', encoding="utf-8")
        proc = self.run_cli(source, dest)
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr),
                         (2, "", "Invalid campaign row 1.\n"))
        self.assertFalse(dest.exists())


if __name__ == "__main__":
    unittest.main()
