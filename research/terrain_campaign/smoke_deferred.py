"""Explicit offline smoke test of the deferred Terrain pilot (POSIX)."""
from contextlib import contextmanager, nullcontext
import json
from multiprocessing import get_context
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    # Clear external Terrain configuration before importing the runtime.
    for name in list(os.environ):
        if name.startswith("ZOR_"):
            del os.environ[name]

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from deferred_worker import fcntl, run_deferred_round
from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.host_observation import Passage
from zor_tee.host_onboarding import SAMPLES
from zor_tee.source_fidelity import FidelityState, SourceEvidence
from zor_tee.targeted_revision import ReviewedOutline
from zor_tee.terrain import Terrain, TerrainFenetre
from zor_tee.terrain_credit import TerrainCreditReview

Q = "Peut-on invoquer autre qu’Allah (istighātha) ?"
ANSWER = "Il est interdit d'invoquer qui que ce soit avec Allah (quran:72:18)."
REF = "quran:72:18"
SECRET = "offline-smoke-test-key-not-for-production-9025718"
EVIDENCE = SourceEvidence(REF, "offline-fixture", "fixture only", "72:18", "smoke-only", True)
PASSAGE = Passage("وأن المساجد لله فلا تدعوا مع الله أحدا", EVIDENCE)


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def _outline(turn):
    check((turn.question, turn.answer) == (Q, ANSWER), "unexpected outline input")
    return ReviewedOutline(turn, (ClaimSpan(0, len(ANSWER), REF),), True)


def _resolve(reference):
    return PASSAGE if reference == REF else None


def _judge(request, passage):
    ok = (request.question, request.answer, passage) == (Q, ANSWER, PASSAGE)
    return ClaimFinding(request, FidelityState.CONFORME if ok else FidelityState.NON_VERIFIE,
                        EVIDENCE if ok else None)


def _coverage(question, answer):
    return (question, answer) == (Q, ANSWER)


def _contender(path, result):
    terrain = Terrain(data_dir=path, secret=SECRET)
    try:
        result.send(run_deferred_round(terrain, lambda: nullcontext(False)).status)
    finally:
        result.close()


def smoke(data_dir):
    def model(question):
        check(question == Q, "unexpected prompt")
        model_calls.append(question)
        return ANSWER

    model_calls = []
    review = TerrainCreditReview(SAMPLES["declared_all"], _outline, _resolve, _judge, _coverage)
    terrain = Terrain(cognitif=model, credit_review=review, data_dir=data_dir, secret=SECRET)
    serving = TerrainFenetre(terrain=terrain, synthetic_inline=False)
    serving.avant_tour()
    busy = run_deferred_round(terrain, lambda: nullcontext(False), question=Q)
    check(busy.status == "traffic_deferred", "traffic did not defer background work")
    check(not model_calls and not Path(terrain.ledger.path).exists(), "deferred round had side effects")

    @contextmanager
    def quiet_window():
        context = get_context("spawn")
        receiver, sender = context.Pipe(duplex=False)
        competitor = context.Process(target=_contender, args=(data_dir, sender))
        competitor.start()
        sender.close()
        try:
            check(receiver.poll(10) and receiver.recv() == "owner_busy",
                  "a concurrent launcher was not excluded")
            competitor.join(10)
            check(competitor.exitcode == 0, "concurrent launcher did not exit cleanly")
            yield True  # Only test fixtures are present; no user traffic.
        finally:
            receiver.close()
            if competitor.is_alive():
                competitor.terminate()
                competitor.join(5)

    admitted = run_deferred_round(terrain, quiet_window, question=Q)
    check(admitted.status == "completed" and admitted.result.hasanat == 14, "verified fixture did not credit")
    replay = run_deferred_round(terrain, lambda: nullcontext(True), question=Q)
    check(replay.status == "completed" and replay.result.hasanat == 0, "replay added credit")
    reopened = Terrain(data_dir=data_dir, secret=SECRET).solde()
    check((reopened["manches"], reopened["hasanat"], reopened["dhanb"]) == (1, 14, 0),
          "unexpected balance on reopening the temporary register")
    check(len(model_calls) == 2, "unexpected number of fixture callback calls")
    return {"status": "PASS", "traffic_deferral": "PASS", "exclusive_owner": "PASS",
            "replay": "PASS", "temporary_test_points": 14, "external_model_calls": 0}


def main():
    if len(sys.argv) != 1:
        raise SystemExit("Usage: python3 research/terrain_campaign/smoke_deferred.py")
    if fcntl is None:
        raise SystemExit("This local pilot test requires a POSIX file lock (for example, Linux or macOS).")
    with TemporaryDirectory(prefix="zor-tee-pilot-smoke-") as data_dir:
        os.environ.update(ZOR_TERRAIN_ENABLED="1", ZOR_TERRAIN_STRICT="1", ZOR_DIFFUSE="0",
                          HOME=data_dir, XDG_CONFIG_HOME=data_dir, XDG_DATA_HOME=data_dir,
                          PYTHONDONTWRITEBYTECODE="1")
        result = smoke(data_dir)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
