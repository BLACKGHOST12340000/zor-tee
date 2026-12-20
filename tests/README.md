# Test suite

Run from a source checkout with pytest installed:

```sh
ZOR_DIFFUSE=0 python -m pytest tests/ -q
```

From an uninstalled checkout, also set `PYTHONPATH=src`. The `mesh` and `bekko` extras enable optional coverage; record skipped tests instead of counting them as passes. Keep the public checkout, the candidate, and generated state separate when comparing versions.

| Area | Representative files |
| --- | --- |
| Guard and reasoning | [Guard](test_guard.py), [Minhāj](test_manhaj_sectes.py), [Semantics](test_semantics_sentence_scope.py) |
| Source evidence and display | [Claim review](test_claim_review.py), [Publication](test_host_publication.py), [Web discovery](test_web_documentary_discovery.py) |
| Memory and exercise effects | [Hifz publication](test_host_hifz_publication.py), [Verified host scope](test_verified_host_scope.py), [Terrain exercises](test_terrain_exercise_shadow.py) |
| Operations | [Universal resume](test_universal_checkpoint_context.py), [Voluntary sharing](test_diffuse_workflow.py), [Cascade and broadcasting](test_voluntary_broadcast_and_cascade.py) |

`zor-tee verify` is a smoke test. `zor-tee universal` has a bounded, resumable plan; it is not a replacement for the full test suite. Controlled model and transport experiments are documented under [research](../research/README.md).
