# Maintenance scripts

Run scripts from a source checkout. The library and its normal CLI do not run these scripts automatically.

| Family | Examples | Intended use |
| --- | --- | --- |
| Checks and local examples | `battery_zor.py`, `verify_claims.py`, `exemple_chatbot_fenetre.py` | Read the script and its arguments before running; prefer temporary state for checks. |
| Benchmarks | `batterie_*.py`, `stress_*.py`, `audit_tahqiq_deep.py` | Reproduce an explicitly scoped experiment, not a production guarantee. |
| Source and corpus operations | `import_m10_datasets.py`, `extraire_passages_tafsir.py`, `collecter_tafsirs.py`, `sceller_overlay_m10.py` | Review sources, licenses, destinations and write behavior before use. A preview is not a trusted import. |
| Dataset preparation | `snapshot_from_journal.py`, `snapshot_gravure.py`, `generer_dataset_modele.py` | Candidate exports, not approved training data. Follow [DPO revalidation](../docs/DPO_REVALIDATION.md). |

Prefer `ZOR_DIFFUSE=0 zor-tee verify` for the first smoke test. See the [documentation index](../docs/README.md) for current operational contracts.
