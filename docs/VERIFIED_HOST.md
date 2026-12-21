# Verified host integration: Ancrage, Terrain and Hifz

An administrator explicitly installs Ancrage. On its first call in each process, `get_ancrage()` can resume a valid existing installation. Importing the package does not write state. `ZOR_TERRAIN_ANCRAGE=0` suspends the integration; uninstalling revokes access but does not delete history. A model callback is never installed implicitly. Use a private deployment key and a persistent state directory; do not switch either silently.

## Separate policy, fidelity and coverage

Guard and Minhāj check configured policies. M10 checks references, not what their text implies. Terrain scores exercises according to its question bank and configured rules; it does not update model weights. DNA metrics describe caller-supplied labels. Raw DPO output and synthetic Axiome scenes are not verified training examples. Do not present low-level API results as certification of a model answer.

`zor_tee.source_fidelity` records one of three states: `CONFORME`, `CONTRADICTOIRE` or `NON_VERIFIE`. The attestation is tied to the exact question, full answer and reference. The module does not fetch a passage, authenticate its edition or issue a theological verdict. The host supplies an independent validator with authenticated source material and relevant context. A model-generated `authenticated=True` field is not evidence.

## Set up the host and trace a final turn

1. Install a qualified package version. Before explicitly installing Ancrage, configure `ZOR_TERRAIN_SECRET` using your secret manager and point `ZOR_TERRAIN_DATA_DIR` at a backed-up directory. A strict local profile uses `ZOR_TERRAIN_STRICT=1` and `ZOR_DIFFUSE=0`.
2. Run `zor-tee verify`. The deployment administrator can then run `zor-tee ancrage installer` and check `zor-tee ancrage etat`. On restart, use `get_ancrage()`. Do not reinstall to bypass a failed resume; investigate and recover from a verified backup.
3. Configure `VerifiedHost(trusted_validator, ancrage=anchor, store=trusted_hifz_store)`. The Hifz store is optional and needs its own private key. Validators and review callbacks belong to the host, not to model output or unchecked request fields.
4. For each final answer, resolve the exact reference and submit the full final text with a separate coverage reviewer:

   ```python
   result = host.trace_turn(question, final_answer, reference,
                            coverage_review=trusted_coverage_reviewer)
   ```

The reviewer receives the exact question and final answer. It returns literal `True` only if the answer addresses every requested point. Do not use an always-approve callback or reuse a decision made on a different draft. If review is missing, refused, inconclusive or fails, the call still returns a result, but `content_verified` is false and the turn does not change the Terrain score or write to Hifz. Fidelity is recorded separately: an answer can be faithful to a passage and still be incomplete.

`coverage_confirmed`, `trace_accepted` and `memory_stored` distinguish coverage, Terrain admission and Hifz persistence. Revocation or an out-of-scope turn still blocks the corresponding write. Keep `result.fidelity` in the host provenance journal rather than feeding rewards or synthetic attestations into prompts. Existing records are not migrated or retroactively reviewed.

For DPO, `host.preference(...)` requires independently supported content for the chosen answer, an independently attested contradiction for the rejected answer, and the applicable DNA, M10 and Guard checks. Keep both attestations with the pair and apply [dataset revalidation and rights checks](DPO_REVALIDATION.md) before use.

Full-question coverage is now required by default. Pass a trusted
`coverage_review(question, final_text)` to both `preference` and
`cognitive_callback`. The former reviews the chosen text, not the intentionally
contradicted rejected text; the latter reviews the exact model output **before**
calling the evidence journal or returning it to Terrain. Only literal `True`
passes. A missing required reviewer, exception or inconclusive result yields
no pair / no cognitive response. An unconfigured cognitive callback raises
`UnverifiedCognitiveResponse("coverage_review_missing")` when invoked, before
calling the model. Terrain treats it as a technical error, not a score or
penalty. To migrate, provide a reviewer, or choose the previous fidelity-only
scope contract explicitly with `require_coverage=False` and no reviewer. That
legacy preference has `coverage_confirmed=None`, not `True`. A supplied reviewer
is never ignored, even with the requirement flag set to false.
This change does not change `trace_turn`, which already requires coverage,
or certify direct `Terrain.une_manche` calls outside VerifiedHost.
The host must ensure actual reviewer independence: detecting an identical
callback cannot certify the independence of separate wrappers or models.
Consent, dataset rights, durable acknowledgments and source review still apply
where required; a scope review grants none of these.

## Optional background process

The operator, not the model, configures and starts the service. Implement the trusted callbacks before deployment:

```python
from zor_tee.ancrage import get_ancrage
from zor_tee.terrain import TerrainDaemon
from zor_tee.verified_host import VerifiedHost

anchor = get_ancrage()
host = VerifiedHost(trusted_validator, ancrage=anchor)
terrain = anchor.terrain_actif()
terrain.cognitif = host.cognitive_callback(
    real_llm_with_deadline,
    trusted_reference_resolver,
    record_evidence=durable_host_evidence_journal,
    coverage_review=trusted_coverage_reviewer,
)
# The operator must enable ZOR_TERRAIN_ENABLED=1 explicitly.
daemon = TerrainDaemon(terrain)
daemon.start()
```

The callback blocks reinforcement when the model, source check or provenance journal fails. This separate entry point does not inherit callbacks from a previous turn; the example above requires a fresh scope review on every answer. External inference deadlines and cancellation belong to the provider; check daemon status after `stop(timeout)`, which is cooperative. Revoking Ancrage prevents further writes for the associated Terrain, not other standalone daemons the operator may run.

## Related guides

- [Host capability diagnostic](INTEGRATION_HOTE.md) checks the integration surface without installing Ancrage or starting Terrain.
- [Targeted documentary revision](REVISION_CIBLEE.md) can prepare a correction without writing a trace or Hifz record.
- [Publication coverage](PUBLICATION_SCOPE.md) and [Hifz before display](HIFZ_BEFORE_DISPLAY.md) cover the separate display decision.

Use verified editions, suitable independent reviewers and a durable provenance journal in a real host. Synthetic tests assess the software contract; they do not certify religious conclusions. Any change to model weights requires a separate, authorized training and evaluation pipeline.
