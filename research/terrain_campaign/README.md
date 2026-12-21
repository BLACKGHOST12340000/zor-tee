# Private offline Terrain campaign replay

This is a replacement replay tool, not an edit to any existing Gemini runner.
It was tested with ZOR-TEE commit `a3c1fb44e06b7c1b4a385de98f4089e6a9a241c3`.
Use the actual tested checkout, not an installed copy from another commit. This
tool cannot recover text that an earlier campaign already truncated or omitted.

## Collect the provider response before any truncation

Capture the raw `finishReason` of the exact Gemini candidate whose text is
saved, before transforming the response. A successful HTTP status or a matching
text hash does not prove generation finished normally. Do not infer `STOP`
from a paragraph ending or supply it for old records that lack it. Record
whether custom stop sequences were enabled; an API `STOP` is not proof that the
answer fully covers the question. Preserve interrupted or unknown candidates
for diagnosis, but exclude them from doctrinal evaluation.

In the model campaign that you control, manually export one UTF-8 JSON line per
tour **in original order**, including turns outside the bank. Record the complete
question passed to Terrain and the complete model reply at the callback boundary,
before display formatting or logging. If a native result is already available,
the raw `result.question` and `result.reponse` attributes are not display excerpts;
prefer the original inputs where available. Do **not** use `to_dict()` excerpts,
string slices such as `[:260]`, paraphrases, or screenshots as input. Keep the
actual difficulty sent to Terrain and any original reference labels. Keep both
the original and the replay report private; do not commit them. Log provider
failures (such as HTTP 429) separately with their turn IDs and original order;
do not insert invented or empty replies to make those failed calls replayable.
This offline replay is neither an endurance test nor an independent judge.

Input schema, one object per line:

```json
{"id":"case-01","question":"Complete original question","reponse":"Complete original reply, including all paragraphs","difficulte":1,"finishReason":"STOP","references_originales":["optional original label"]}
```

Unique IDs identify report rows; Terrain itself still decides whether an
identical question/reply pair is a duplicate. Difficulty must be 1, 2 or 3.
`references_originales` may be omitted, null or a list of strings. It is copied
as supplied and is never given to the scoring engine.

## Run locally

From the checkout, with a new output filename outside all Git checkouts:

```sh
umask 077
work=$(mktemp -d)
# Save the original private JSONL as "$work/input.jsonl" before running.
git rev-parse HEAD
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 research/terrain_campaign/replay.py \
  "$work/input.jsonl" "$work/result.jsonl"
```

The replay makes a native `Terrain.une_manche` call only for a nonblank reply
with exact `finishReason: "STOP"`. Missing, null, or unrecognized reasons
(including `FINISH_REASON_UNSPECIFIED`), interrupted and blocked generations,
and blank STOP replies are retained as `non_evalue_generation`. The reason
and text are kept as supplied; there is no callback, Guard call, point or
penalty, or test ledger entry for that row. Historical inputs without finish
metadata are excluded under this policy; this does not change past ledgers.

For eligible rows, Terrain decides
when to request the unchanged reply from the callback. No model, web service,
diffusion, production ledger, or persistent training is used. The signed test
registry is newly created next to the output inside a private temporary directory,
and is removed on normal exit. The new report is mode `0600`; existing outputs
are rejected. Console output is restricted to safe messages and a row count.
After an interrupted run the report can be partial: compare its row count with
the source. A successful exit means the report was written, not that all answers
passed the engine. On a forced kill, inspect the private working directory for
any leftover test state before sharing anything.

## Read the report

- Each row preserves the question, reply, difficulty and original references.
  `citations_natives` is what Terrain recognizes from the reply, not a proof of
  textual fidelity or an endorsement of the original references.
- `guard_appels_du_chemin_terrain` observes the actual runtime Guard function
  inside each call and returns its original result unchanged. `brouillon` is
  Terrain's first Guard call on the draft at the tested commit; later
  `auxiliaire` calls may check Manhaj templates independently of the draft.
  Each contains **all** exact native reasons, not the two selected by Terrain's
  display verdict. Exact alternate inputs are recorded if they differ from the
  original turn. An empty list means no Guard call was observed, not approval.
- `etat_generation` is a technical classification, not a fidelity judgment.
- `evalue` means the turn was processed and written to the test registry. It
  does not mean the response was conforming. Read the native verdict, sonde and
  score separately. `evalue_sans_ecriture` includes replayed pairs.
- `non_credite_preuve` means a positive candidate score was not admitted to
  the ledger. This offline CLI supplies no independent credit reviewer.
  `hasanat_provisoire` is then diagnostic only; `score_natif` and the ledger
  delta both report zero. See [native credit admission](CREDIT-ADMISSION.md).
  Hors banque, quota and native refusals are separate; absent observations are
  `null`, not inferred. Compare the native score with the actual registry delta.
- Configuration and effective daily quota are included per line; normal
  Terrain caps still apply. Record the exact commit and originating host
  configuration separately. These results do not test real-time endurance,
  native chat integration, or a model's ability to learn.

Regression tests:

```sh
(cd research/terrain_campaign && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../../src \
  python3 -m unittest -v test_replay)
```

The multi-reason test supplies a synthetic Guard result through the real
Terrain path to prove the exporter does not slice the returned reasons. It is
not a claim that the native Guard emits those fixture reasons. The CLI test
runs the real Guard and checks UTF-8 Arabic, text longer than 260 characters,
citation separation, a turn outside the bank, and replay without a second
ledger write.
