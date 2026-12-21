# Reusing a Guard worker

If an application starts Python for every turn, it pays process startup and
module initialization costs repeatedly. Import Guard once per application
worker and call it on each new draft **with the actual question**. A long-lived
application that already does this does not need a new service. Replacing or
reconfiguring the application should restart its workers; keep different
deployments and trust boundaries isolated. Do not share user data between
sessions or cache publication decisions.

This is a process-lifecycle choice, not a different publication policy. A host
already using `host_publication.decide_display` should keep calling it for
every turn inside the reused process (including its source, scope and other
required checks). Guard alone does not authenticate a source or authorize
display. Do not stream an unreviewed draft to gain speed.

## Reproduce the microbenchmark

From a checkout, using its supported Python environment:

```sh
ZOR_DIFFUSE=0 python research/guard_worker/benchmark.py --rounds 5
```

The benchmark does not install anything, start a daemon, contact a model,
send a network request or add a verdict cache. It compares real `guard.check`
calls on three short synthetic civic responses (French, English and Arabic)
and an empty-response control. A fresh Python worker handles each input on
one side. A single worker handles the same ordered inputs on the other, after
one distinct untimed priming call. It exits nonzero on an unexpected control
outcome or a difference in any verdict field, including reasons and layers.

The JSON reports milliseconds (median and nearest-rank p95). Fresh process
wall time includes interpreter startup, import, check, output and exit.
Import and first-check times are measured separately inside each fresh
worker. Compare **first-check vs. reused-check** for the check alone; do not
interpret the difference between process wall and reused check as browser or
model latency. OS file caches may already be warm. Repeated texts exercise
existing internal caches; these four cases do not predict performance on
new content, theological accuracy, concurrency or end-to-end host latency.
