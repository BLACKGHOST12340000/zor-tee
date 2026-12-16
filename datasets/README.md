# Historical records: source review required

The legacy JSONL files in this directory are preserved as historical evidence.
They are **not approved for training** and are not independent evaluation sets.
See [historical_manifest.json](historical_manifest.json) for the exact byte
digests and review status. A past internal filter result is not source evidence.

Known documentary issue: line 1 of `gravure_mixte_c3_snapshot.jsonl` contains a
composite quotation, with initial material corresponding in part to
[Qur'an 10:18](https://quran.com/10/18) but attributed to
[Qur'an 9:74](https://quran.com/9/74). Its entire quotation needs independent
review; changing only a reference number is not a correction. Leave this
record in quarantine. All 40 distinct snapshot prompts overlap the main file.

Do not directly use any of these JSONL files for model training or automatic
memory. Preserve their original bytes for reproducibility. Any future
candidate must use the documented candidate-only path and undergo independent
source and rights review via `dataset_admission`. The manifest is a status
record, not a proof that an external consumer enforces it.
