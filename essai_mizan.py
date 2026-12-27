"""Essai local sur deux configurations fictives. Aucune inférence réelle."""
import hashlib
import os
from pathlib import Path
import secrets
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def main():
    os.environ["ZOR_DIFFUSE"] = "0"
    sys.path.insert(0, str(ROOT/"src"))
    from zor_tee import mizan as m
    from zor_tee.guardian_journal import GuardianJournal

    check(Path(m.__file__).resolve().parent == ROOT/"src/zor_tee", "mauvais paquet")
    for line in (ROOT/"MIZAN.sha256").read_text().splitlines():
        fingerprint, file = line.split("  ", 1)
        path = ROOT/file
        check(ROOT in path.resolve().parents and not path.is_symlink() and
              hashlib.sha256(path.read_bytes()).hexdigest() == fingerprint, file)
    print("Intégrité des fichiers vérifiée. Simulation sans appel à un modèle.")
    for file in ("universel.json", "contexte-etendu.json"):
        engine, grid = m.decode_plan((ROOT/"mizan"/file).read_bytes())
        request = m.prepare(engine, grid[0], "Que signifie le Tawhid ?",
                            count_tokens=lambda system, user: len((system+user).encode()))
        check("Tawhid" in request.system and len(grid) == 15, "préparation")
        # Le candidat 1 est le plus rapide mais produit une erreur critique.
        # Le candidat 2 échoue sur le jeu réservé. Aucun rattrapage sur ce jeu.
        def simulated(profile, question, repeat):
            bad = profile == grid[1] or (profile == grid[2] and question.startswith("R"))
            ms = 10 if profile == grid[1] else 40 if profile == grid[2] else 100
            return m.Assessment((100,)*7, bad, ms)
        train = tuple("T"+str(i) for i in range(900))
        hold = tuple("R"+str(i) for i in range(250))
        trial = m.calibrate(engine, grid, train, hold, simulated, repeats=3,
                            budget=45000)
        check(trial.finalist == 2 and trial.proposed is None, "sélection incorrecte")
        check(trial.evaluations == 42000, "budget")
        with tempfile.TemporaryDirectory() as folder:
            key = secrets.token_bytes(32)
            ref = m.save(folder, engine, grid[0], key=key)
            check(m.restore(folder, engine, ref, key=key) == grid[0], "reprise")
            path = Path(folder)/"journal"
            journal_key = secrets.token_bytes(32)
            journal = GuardianJournal(path, secret=journal_key, strict=True)
            cp = m.record_trial(engine, trial, path, key=journal_key,
                                expected_checkpoint=journal.export_checkpoint())
            check(journal.verify(cp)[0] and cp["last_seq"] == 1, "journal")
        print(engine.model, "· 15 profils · 42 000 évaluations simulées · deux pièges détectés")
    print("Reprise et journal vérifiés. Aucun profil activé.")


if __name__ == "__main__":
    main()
