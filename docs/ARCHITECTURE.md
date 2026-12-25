# Architecture and repository map

For a language model, see the [ordered resource map](LLM_READING_ORDER.md) and [machine-readable index](LLM_RESOURCE_INDEX.json).

The public Python import paths remain under `zor_tee`. This map groups files by responsibility without moving modules or bundled resources.

## Runtime groups

| Group | Modules | Boundary |
| --- | --- | --- |
| Policies and reasoning | `guard`, `semantics`, `manhaj`, `tafakkur`, `_textnorm` | Policy decisions and reasoning diagnostics, not independent evidence. |
| Reference and source work | `m10`, `isnad`, `local_quran`, `local_hadith`, `tafsir`, `axiome`, `tawhid` | Citation identifiers, structural chain checks, exact local texts and separate summary compartments. |
| Discovery and attribution | `documentary_route`, `web_fallback`, `ikhtilaf`, `citation_observation`, `bekko_search`, `multilingue` | Leads and attributed opinions. Do not publish a legacy template as an independently verified answer. |
| Host review and publication | `source_fidelity`, `claim_review`, `targeted_revision`, `host_observation`, `host_onboarding`, `host_publication`, `host_hifz_publication`, `verified_host` | Independent evidence and question coverage before publication; the traced final turn is separately reviewed before legacy Terrain/Hifz writes. |
| Local memory and retrieval | `hifz`, `antiamnesia`, `rag` | Persistence and retrieval. A record or retrieval score is not approval to display. |
| Exercises and datasets | `tahqiq`, `terrain`, `ancrage`, `terrain_exercise_shadow`, `terrain_private_points`, `terrain_documentary`, `documentary_release`, `dna`, `dataset_admission`, `dataset_consumption` | Separate exercise, credit and dataset workflows. These modules do not update model weights. |
| Operations and interfaces | `__init__`, `cli`, `universal`, `seed`, `cascade`, `diffuse`, `terrain_chat`, `host_session`, `policy_anchor`, `guardian_journal`, `unified_anchor` | Package/CLI entry points, validation and explicitly configured sharing. |

## Recommended host flow

1. Treat generated text as a draft. Keep source identifiers, passages and attributed interpretations distinct.
2. Resolve the exact passages and review the draft for fidelity and coverage. If a correction is proposed, review the final text again.
3. Serve only the host publication decision. A Hifz recall must go through [its own publication check](HIFZ_BEFORE_DISPLAY.md); it does not inherit permission from a score or stored label.
4. If recording the final text through the [legacy verified host](VERIFIED_HOST.md), require an explicit coverage check before scoring and memory. [Private Terrain credits](../research/terrain_delivery/PILOTE-PRIVE-POINTS.md) have their own consent and review requirements.

## Files outside the package

| Path | Role |
| --- | --- |
| [`tests/`](../tests) | Repeatable checks for runtime behavior. |
| [`research/`](../research/README.md) | Controlled exercises and experimental integration; not default runtime. |
| [`scripts/`](../scripts/README.md) | Maintenance, operator actions and local diagnostics. |
| [`reports/`](../reports/README.md) | Historical outputs, not current guarantees. |
| [`resources/`](../resources) | Source material and candidate provenance outside the wheel. Use documented loaders with explicit paths. |
| [`datasets/`](../datasets/README.md) | Historical material. Admission for training requires independent evidence and rights checks. |
| [`rag_index.json`](../rag_index.json) | Existing checkout test index (two repetitive test fragments), not documentary evidence; maintained for compatibility. |
| [`pyproject.toml`](../pyproject.toml) | Package version, optional dependencies and CLI entry points. |

Files shipped inside the Python package, source resources outside the wheel, and generated state are separate. Do not relocate them without testing the installed package, existing integrations and resource loaders. See the [documentation index](README.md) for integration contracts and migration notes.
