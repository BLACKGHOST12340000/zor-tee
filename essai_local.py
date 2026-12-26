"""Essai autonome de la copie locale, sans installation ni état utilisateur."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify_files():
    count = 0
    for line in (ROOT / "MANIFEST-LOCAL.sha256").read_text(encoding="utf-8").splitlines():
        expected, path = line.split("  ", 1)
        current = ROOT / path
        require(ROOT in current.resolve().parents and not current.is_symlink(), path)
        require(hashlib.sha256(current.read_bytes()).hexdigest() == expected, path)
        count += 1
    return count


def run(folder):
    sys.path.insert(0, str(ROOT / "src"))
    from zor_tee import guard, hifz, host_session as sessions, local_quran, m10, unified_anchor
    from zor_tee.guardian_journal import GuardianJournal

    require(Path(guard.__file__).resolve().parent == ROOT / "src/zor_tee", "Mauvais paquet")
    pairs = json.loads((ROOT / "exemples-lot.json").read_text(encoding="utf-8"))
    verdicts = guard.check_many(pairs)
    require(verdicts == [guard.check(**row) for row in pairs], "Différence de verdict")
    print("Guard ·", len(pairs), "résultats identiques aux appels individuels")
    key = next(iter(m10.documentary_library()["references"]))
    require(m10.documentary_evidence_many([key, "unknown:99"]) ==
            [m10.documentary_evidence(key), None], "M10")
    file = ROOT / "resources/tanzil/tanzil-uthmani-v1.1-original.txt"
    passages = local_quran.read_many(file, ["quran:112:1", "quran:49:6"])
    require(all(passages), "Tanzil")
    mem = str(folder / "hifz.json")
    added = hifz.HifzStore(mem).learn_many([
        ("Quelle est la cote du document 1 ?", "La cote du dossier est A1."),
        ("Quelle est la cote du document 2 ?", "La cote du dossier est A2.")])
    require(added["stored"] == 2 and hifz.HifzStore(mem).stats()["records"] == 2, "Hifz")
    print("M10, Tanzil et Hifz · lectures par lot et rechargement vérifiés")

    secret = secrets.token_bytes(32)
    for name in ("progress.json", "checkpoint.json"):
        state = folder / ("session-" + name)
        first = sessions.init_session(state, "documentary", limit=2, secret=secret)
        offer = sessions.next_questions(state, count=2, secret=secret,
                                         expected_checkpoint=first["checkpoint"])
        previous = offer["checkpoint"]
        answers = [dict(q, answer="La notice est datée.", completion="manual_complete")
                   for q in offer["questions"]]
        write = sessions._atomic_write
        def interrupt(path, body):
            if path.name == name:
                raise OSError("Interruption simulée")
            write(path, body)
        try:
            with patch.object(sessions, "_atomic_write", interrupt):
                sessions.submit_answers(state, answers, secret=secret, expected_checkpoint=previous)
        except sessions.HostSessionError:
            pass
        else:
            raise RuntimeError("Interruption absente")
        before = (state / "journal.jsonl").read_bytes()
        recovered = sessions.recover_session(state, secret=secret, expected_checkpoint=previous)
        require(recovered["recovered"] and recovered["journal_seq"] == 3
                and recovered["summary"]["submitted"] == 2 and recovered["production_credit"] == 0,
                "Reprise incomplète")
        cp = recovered["checkpoint"]
        retry = sessions.recover_session(state, secret=secret, expected_checkpoint=cp)
        require(not retry["recovered"] and before == (state / "journal.jsonl").read_bytes(),
                "La deuxième reprise a modifié le journal")
        print("Reprise · arrêt avant", name, "· deux résultats, aucun doublon")

    key = secrets.token_bytes(32)
    anchor = folder / "unified.json"
    journal = state / "journal.jsonl"
    require(GuardianJournal(journal, secret=secret, strict=True).export_checkpoint() == cp,
            "Reçu incohérent")
    record = unified_anchor.write_checkpoint(anchor, secret=key, journal_head=cp["tip_hash"],
                                              journal_seq=cp["last_seq"])
    ok, info = unified_anchor.verify_journal_checkpoint(
        anchor, journal, secret=key, journal_secret=secret,
        expected_checkpoint_sha256=record["checkpoint_sha256"], expected_journal_checkpoint=cp)
    require(ok and info["journal_binding_authenticated"], "Rattachement au journal")
    print("Gardien · correspondance du point unifié et du journal vérifiée")


if __name__ == "__main__":
    print("Manifeste ·", verify_files(), "fichiers vérifiés")
    with TemporaryDirectory(prefix="zor-essai-") as td:
        saved = Path.cwd()
        try:
            os.chdir(td)
            # Processus éphémère. Aucun secret réel n’est nécessaire.
            for key in list(os.environ):
                if key.startswith("ZOR_"):
                    del os.environ[key]
            os.environ.update(ZOR_DIFFUSE="0", ZOR_TERRAIN_ENABLED="0", ZOR_TERRAIN_ANCRAGE="0",
                              ZOR_HIFZ_SECRET=secrets.token_hex(32))
            run(Path(td))
        finally:
            os.chdir(saved)
    print("Essai terminé. Données temporaires supprimées.")

