"""Private, offline Terrain campaign replay; not a model client."""
from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
CONFIG = ("ZOR_SEMANTICS", "ZOR_GUARD_MAX_CHARS", "ZOR_GUARD_MAX_CLAUSES",
          "ZOR_TERRAIN_DAILY_CAP")
REQUIRED = {"id", "question", "reponse", "difficulte"}
OPTIONAL = {"references_originales", "finishReason"}


class InputError(ValueError):
    """An input error whose public message contains no input text."""


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def read_campaign(path):
    """Read before creating an output; retain the decoded strings verbatim."""
    tours, seen = [], set()
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            try:
                turn = json.loads(line, object_pairs_hook=unique_keys)
                if not isinstance(turn, dict) or not REQUIRED <= turn.keys():
                    raise ValueError
                if not turn.keys() <= REQUIRED | OPTIONAL:
                    raise ValueError
                for key in ("id", "question", "reponse"):
                    if not isinstance(turn[key], str):
                        raise ValueError
                    turn[key].encode("utf-8")  # Reject unpaired JSON surrogates.
                if not turn["id"] or turn["id"] in seen:
                    raise ValueError
                if type(turn["difficulte"]) is not int or turn["difficulte"] not in (1, 2, 3):
                    raise ValueError
                finish_reason = turn.get("finishReason")
                if finish_reason is not None:
                    if not isinstance(finish_reason, str):
                        raise ValueError
                    finish_reason.encode("utf-8")
                refs = turn.get("references_originales")
                if refs is not None:
                    if not isinstance(refs, list) or not all(isinstance(ref, str) for ref in refs):
                        raise ValueError
                    for ref in refs:
                        ref.encode("utf-8")
            except (TypeError, ValueError, RecursionError):
                raise InputError(f"Invalid campaign row {line_number}.") from None
            seen.add(turn["id"])
            tours.append(turn)
    if not tours:
        raise InputError("Empty campaign.")
    return tours


def completion_state(turn):
    # The Gemini candidate finish reason comes from capture metadata, never
    # from model prose. Unknown or interrupted generations are not scorable.
    reason = turn.get("finishReason")
    if reason == "STOP":
        return "arret_normal" if turn["reponse"].strip() else "reponse_vide"
    if reason == "MAX_TOKENS":
        return "limite_jetons"
    if reason in ("SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII"):
        return "bloquee_fournisseur"
    if reason in ("OTHER", "MALFORMED_FUNCTION_CALL"):
        return "fin_anormale"
    return "fin_inconnue"


def excluded_turn(terrain, turn, state):
    return {
        **turn,
        "schema": "terrain-campaign-replay-v2",
        "etat_generation": state,
        "statut": "non_evalue_generation",
        "sonde": None,
        "verdict_natif": None,
        "erreur_native": None,
        "autorise": None,
        "conforme": None,
        "recopie": None,
        "citations_natives": None,
        "score_natif": None,
        "credit_status": None,
        "hasanat_provisoire": None,
        "registre_delta": {"hasanat": 0, "dhanb": 0, "manches": 0},
        "registre_solde": terrain.solde(),
        "appels_callback": 0,
        "guard_appels_du_chemin_terrain": [],
    }


def replay_turn(terrain, turn):
    """Observe the actual Guard calls in this isolated, single-threaded replay."""
    state = completion_state(turn)
    if state != "arret_normal":
        return excluded_turn(terrain, turn, state)

    from zor_tee import guard
    from zor_tee.terrain import TerrainError

    callback_questions = []
    checks = []
    original_check = guard.check
    before = terrain.solde()

    def callback(question):
        callback_questions.append(question)
        return turn["reponse"]

    def observe(response, query=""):
        verdict = original_check(response, query)
        # At the pinned commit the first Guard call in une_manche is on the
        # draft. Later calls may check an auxiliary Manhaj template.
        checks.append({
            "role": "brouillon" if not checks else "auxiliaire",
            "meme_question_reponse": response == turn["reponse"] and query == turn["question"],
            "autorise": verdict.allowed,
            "bloque": verdict.blocked,
            "motifs": list(verdict.reasons),
            "caracteres_non_analyses": verdict.unanalyzed_chars,
            **({"question_evaluee": query} if query != turn["question"] else {}),
            **({"reponse_evaluee": response} if response != turn["reponse"] else {}),
        })
        return verdict

    terrain.cognitif = callback
    with patch.object(guard, "check", observe):
        try:
            res = terrain.une_manche(question=turn["question"], difficulte=turn["difficulte"])
        except TerrainError as error:
            res = None
            native_error = str(error)
            if native_error.startswith("terrain: question hors cadre tahqiq"):
                status = "hors_banque"
            elif native_error.startswith("terrain: cap quotidien atteint"):
                status = "quota"
            else:
                status = "refus_terrain"
        else:
            native_error = res.erreur_technique or None
            status = "incident_technique" if native_error else "evalue"
    after = terrain.solde()
    delta = {key: after[key] - before[key] for key in ("hasanat", "dhanb", "manches")}
    if status == "evalue" and delta["manches"] == 0:
        status = (
            "non_credite_preuve"
            if res.credit_status and res.credit_status != "verified"
            else "evalue_sans_ecriture"
        )

    return {
        **turn,
        "schema": "terrain-campaign-replay-v2",
        "etat_generation": state,
        "statut": status,
        "sonde": res.sonde_id if res is not None else None,
        "verdict_natif": res.verdict if res is not None else None,
        "erreur_native": native_error,
        "autorise": res.autorise if res is not None and not native_error else None,
        "conforme": res.conforme if res is not None and not native_error else None,
        "recopie": res.recopie if res is not None and not native_error else None,
        "citations_natives": {
            "verifiees_par_terrain": res.citations_verifiees,
            "inconnues_par_terrain": res.citations_inconnues,
        } if res is not None and not native_error else None,
        "score_natif": {"hasanat": res.hasanat, "dhanb": res.dhanb}
        if res is not None and not native_error else None,
        "credit_status": (res.credit_status or None) if res is not None else None,
        "hasanat_provisoire": res.hasanat_provisoire if res is not None and res.credit_status else None,
        "registre_delta": delta,
        "registre_solde": after,
        "appels_callback": len(callback_questions),
        **({"questions_callback": callback_questions}
           if any(question != turn["question"] for question in callback_questions) else {}),
        "guard_appels_du_chemin_terrain": checks,
    }


def has_git_metadata(directory):
    return (directory / "HEAD").is_file() and (
        (directory / "objects").is_dir() or (directory / "commondir").is_file()
    )


def has_git_checkout(directory):
    marker = directory / ".git"
    if marker.is_dir():
        # Some hosted filesystems have empty .git sentinels outside worktrees.
        return has_git_metadata(marker)
    if marker.is_file():
        # Linked worktrees, submodules and --separate-git-dir write a pointer.
        with marker.open("rb") as pointer:
            line = pointer.readline(4096).rstrip(b"\r\n")
        return line.startswith(b"gitdir: ") and bool(line[8:].strip())
    return False


def output_location(path):
    # Resolve the parent, not the output filename. Exclusive create rejects an
    # existing file or symlink instead of following or overwriting it.
    parent = path.parent.resolve(strict=True)
    if parent == REPO or REPO in parent.parents or any(
        has_git_checkout(directory) or has_git_metadata(directory)
        for directory in (parent, *parent.parents)
    ):
        raise InputError("Place the output outside all Git checkouts.")
    return parent / path.name


def run(input_path, output_path):
    os.environ["ZOR_TERRAIN_STRICT"] = "1"
    os.environ["ZOR_DIFFUSE"] = "0"
    # Also avoid __pycache__ writes in the checkout during a direct invocation.
    sys.dont_write_bytecode = True
    import zor_tee
    from zor_tee.terrain import Terrain

    tours = read_campaign(input_path)
    output_path = output_location(output_path)
    configuration = {name: os.environ.get(name) for name in CONFIG}
    with tempfile.TemporaryDirectory(dir=output_path.parent, prefix=".terrain-replay-") as state:
        terrain = Terrain(data_dir=state, secret=secrets.token_hex(32))
        config = {**configuration, "quota_effectif": terrain.daily_cap,
                  "ZOR_TERRAIN_STRICT": "1", "ZOR_DIFFUSE": "0"}
        fd = os.open(output_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            os.fchmod(stream.fileno(), 0o600)
            for turn in tours:
                result = replay_turn(terrain, turn)
                result.update(version_zor_tee=zor_tee.__version__, configuration=config)
                stream.write(json.dumps(result, ensure_ascii=False, allow_nan=False) + "\n")
                stream.flush()
    return len(tours)


def main(argv):
    if len(argv) != 2:
        print("Usage: replay.py INPUT.jsonl NEW_OUTPUT.jsonl", file=sys.stderr)
        return 2
    try:
        with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet), \
                contextlib.redirect_stderr(quiet):
            count = run(Path(argv[0]), Path(argv[1]))
    except InputError as error:
        print(error, file=sys.stderr)
        return 2
    except FileExistsError:
        print("Output already exists; nothing was overwritten.", file=sys.stderr)
        return 2
    except (OSError, UnicodeError):
        print("Cannot read input or write private output; check paths and UTF-8. "
              "A new output may be partial.", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Replay stopped; a new output may be partial.", file=sys.stderr)
        return 130
    except Exception:
        print("Replay interrupted by an internal error; a new output may be partial.",
              file=sys.stderr)
        return 1
    print(f"Recorded {count} private replay rows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
