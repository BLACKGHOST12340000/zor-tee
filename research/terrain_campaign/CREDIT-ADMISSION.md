# Native Terrain credit admission

Native Terrain still computes its ordinary Guard/Tahqiq score, but an indexed
reference alone is not an independent review. Positive scores are provisional
until the exact question and final answer have been reviewed. With no complete
review, the native result reports zero points, no penalty for that absence,
a fixed `credit_status`, and no ledger entry. The previous candidate score
remains available as `hasanat_provisoire` for the host's private diagnostics.
Do not report that number as an earned point or send it to the model.

Configure `Terrain(credit_review=TerrainCreditReview(...))` with application-owned
manifest, outline, source resolver, judge and independent coverage callback.
The credit check uses `host_publication.decide_display` in review mode.
It never applies a suggested revision to an old score: the final text must
enter scoring as its own exact answer. The underlying point amounts, quota,
replay and revocation checks are unchanged.

The existing `VerifiedHost.trace_turn` and strict `cognitive_callback` paths
carry an exact in-process attestation after their own source and scope checks.
They do not call a second independent judge at settlement. The historical
unscoped callback opt-out does not authorize verified credit. Text from
a provider, input JSON, a reference identifier, consent and mere display do not
constitute this attestation. A bare native CLI/daemon with no trusted reviewer
can produce diagnostic feedback but cannot settle a positive score.

This concerns the native test-point ledger. It is not a spiritual reward,
retraining, a production checkout, or a change to PrivatePoints delivery.
See the regression tests for the scorer's contract.


## Default credit in an explicitly enabled host

The native credit gate needs no separate per-turn credit switch: configure
an application-owned `TerrainCreditReview` when constructing the host's
`Terrain`. A qualifying positive score is then settled automatically; missing
or failed review never settles credit. For an explicitly consented background
pilot, the operator may set `ZOR_TERRAIN_ENABLED=1` and
`ZOR_TERRAIN_STRICT=1`, provide a host-managed secret and a dedicated data
directory, and choose a finite quota. No background activity is started by
installing or importing the package.

The 2,000 French research questions are already available in
[the question archive](../terrain_question_archive/README.md). They are not
admitted probes. Do not weaken the review gate or bulk-register placeholders
to obtain points. Only independently qualified entries should be admitted
through the operator bank with the existing routing and direction checks.
