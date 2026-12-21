# Terrain startup readiness and turn latency

Terrain windows prepare process-local runtime tables during construction,
before the turn timer. The daemon does so before starting its worker. Ancrage
prepares before installation, active resumption, or the first trace, outside
its consent/ledger lock, and still checks authorization before writes.
For a low-level `Terrain.une_manche` host, call `terrain.preparer()` before
opening the service to traffic. A CLI batch also prepares before its loop.
Do not use a status/ledger read as a readiness probe.

`TerrainPreparation.elapsed_ms` is the time spent in the readiness call
(including waiting for another thread to finish). `reused` says whether that
process was already prepared. Measure this separately from the first real
turn and also report end-to-end startup plus the first turn. An earlier
preparation does not prove lower total work or sustained latency.

Readiness uses only fixed, short local witnesses. It does not call a trusted
host's source reviewer, a generator, a transport or a ledger. The resulting
Guard verdicts are discarded. Every real answer still goes through its own
checks and the same independent credit admission.

Additional allocations are avoided when no Tafsir reference or unknown M10
reference needs lookup, and when Terrain needs the Manhāj domain label but not
an evaluated answer template. VerifiedHost shares the Guard result only
within the same check of the exact question and answer.

## Measuring window stability

`benchmark_window.py` measures 12 consecutive 60 ms synthetic windows on
a fresh test ledger. Run it in separate, fresh processes, alternating the
two builds on the same machine without concurrent benchmark runs. It
records preparation, wall time, thread CPU time, completed rounds per
window, and credit status. The callbacks are local fixtures, not models.
The timings include the full synthetic round; there is no durable write
for a positive result without independent review.

A useful latency model is: preparation + first turn for startup, and
routing + full review + storage/callback waiting + admitted optional work
for a request. Thread CPU time helps separate computation from waiting but
does not identify the precise system cause of the difference. Report
completed work as well as wall time: if the first round is slower than the
whole window, its estimate can prevent subsequent synthetic rounds from
starting. Eleven almost-empty windows must not be reported as sustained
throughput. A round already started finishes cooperatively; neither this
setup probe nor a warm cache guarantees a hard deadline on a shared host.

Tahqiq reuses bounded pure artifacts (candidate tokens and literal regexes).
It does not cache routing or evidence decisions. Operator banks, ties,
mutable in-process probes and citation boundary rules still use the current
input and order. No admission or scoring rule is changed by these caches.

## Separating optional work from user turns

A host can use `TerrainFenetre(terrain=terrain, synthetic_inline=False)`
on the request path. The switch skips synthetic exercises before and
after a real answer, but real tracing keeps the same review, consent,
and persistent-credit admission. It does not start background activity.
On a host that supports it, run synthetic work separately with the
existing explicitly enabled `TerrainDaemon`, or in a host-managed batch.
Each job keeps its own authorization and review requirements. Report
request latency and completed synthetic exercises separately. A host that
only supports synchronous execution should choose between inline exercises
and no synthetic exercises in the request; it must not claim they ran.

Legacy inline behavior remains the default. Ancrage continues to trace real
traffic only. A window that defers all work due to the current estimate now
explains the empty result instead of looking like a faster training run.

Terrain template tokenization caches the configured text, not user answers.
Domain metadata now uses the actual question rather than the probe ID, and
the family view follows the active bank instead of a stale snapshot. Hifz
tokenizes each lookup question once; exact text needs no second tokenizer
pass. Reordered words, competing candidates, and the independent publication
review still follow their existing rules.

### Trace-only host integration and restart qualification

Calling `avant_tour()` in trace-only mode is a no-op: it does not reserve an
activation or open the ledger. The `apres_reponse()` call still counts as a
real activation and remains subject to the same anti-flood, quota, consent
and review rules. This also permits a host that keeps both hooks wired.

Run `python -m pytest -q tests/test_terrain_credit_admission.py
research/terrain_delivery/test_trace_worker_integration.py` from the repo
with `PYTHONPATH=src` if not installed. The restart test compares two
completed exercises per arm. Its host drives separate fresh workers and a
real loopback HTTP receipt service; it does not implement a durable
background queue or demonstrate deployment across machines. Reviewers,
questions, and answers are deterministic fixtures. Wrong or absent receipt
bytes do not award credit; recovery does not rerun review or send again.

### Optional background cadence recovery

On a host that already explicitly starts a `TerrainDaemon`, the host may
set `TerrainDaemon(terrain, recalibrate_after_cycles=2)`. It permits a
single fresh timing sample after two full cycles in which the existing
estimate deferred all work. The sample replaces the old estimate on
completion; the next sample after an error or another slow result still
requires the same cooldown. It never runs in a request, starts no service
on its own, and does not preempt work already admitted to the cooperative
background budget. The default is unchanged when the option is omitted.
Do not use the number of cycles as a proxy for completed rounds.
`status()` separately reports `completed_rounds`, `deferred_cycles`, and
`recalibration_attempts`; completion is not a credit. A round is still
executed by the existing Terrain entry point with its business checks,
including authorization, credit review, and deduplication.

### Shared-CPU local pilot

Use `TerrainFenetre(terrain=terrain, synthetic_inline=False)` on the
request path so synthetic exercises are not performed inline. For the
same registry, use `deferred_worker.run_deferred_round` as the only
synthetic launch path and do not also start `TerrainDaemon` or call
`Terrain.entrainer` from requests. The operator still explicitly enables
`ZOR_TERRAIN_ENABLED=1`.

Schedule a finite round only in a host-owned maintenance window. The
host's context manager must stop admitting user traffic to that CPU,
drain work already in flight, and keep the window reserved until the
context exits, including cleanup. A snapshot of low load is not
sufficient. If the host cannot reserve and drain the window, it should
yield `False` and skip the exercise. Never wait for this worker in the
user response path; keep normal requests on a serving instance or outside
the scheduled window.

The nonblocking POSIX owner lock is per canonical local registry path
and is retained until the worker has left the window, even if a
supervisor stops waiting or a model callback is slow. It does not
preempt an already-running callback. As before, infrastructure deadlines,
consent, source/coverage review and accounting all remain separate.
Run workers using a new process (spawn/exec); do not fork or inherit a
live owner descriptor. Do not delete or rotate the owner lock file while
workers may still use it. Local filesystem only; this is not a
distributed lease or a production scheduler.
