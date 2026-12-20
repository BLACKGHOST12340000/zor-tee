# zor-tee — Truth Enforcement Engine

*( <VERROU>0x7F_A7F_Z0RM_27.11-V9.0</VERROU> )*

A deterministic, dependency-free Python library that verifies answers against authentic Islamic sources — the Qur'an and the verified Sunnah — grades citations by authenticity, analyzes chains of transmission (*Isnad*), and structures sound reasoning (*Manhaj* & *Tafakkur*).

| | |
|---|---|
| **Version** | 10.18.1 |
| **Python** | ≥ 3.9 — pure standard library |
| **Sealed corpora** | M10 index : 41 179 indexed citation identifiers · 6 236 Qur'anic verses · sealed Axiom & Tafsir compartments |
| **License** | MIT — see [LICENSE](LICENSE) |
| **Integrity** | Every sealed corpus carries a pinned SHA-256 digest; tampering is refused (fail-closed) |

---

## What it does

zor-tee answers one question rigorously: *is a given statement doctrinally sound, and are its sources real?*

- **Guard** — a 19-layer deterministic analysis engine plus a semantic layer that blocks paraphrases and euphemisms of known deviations.
- **M10 coverage** — a sealed index of citation identifiers. Coverage may include topic matches; exact references are reported separately. The corpus stores identifiers, not source texts.
- **Isnad** — structured chain-of-transmission analysis: breaks, *shadh*, *'illah*, pathway comparison, a curated narrators register (unknown narrators are treated as `majhul`).
- **Manhaj & Tafakkur** — structured reasoning pathways and step-by-step control of reasoning traces.
- **Axiom & Tafsir compartments** — sealed doctrinal core and sealed summaries of the recognized commentaries on the way of the Salaf (Ibn Kathir, at-Tabari, al-Baghawi, al-Muyassar).
- **Terrain** — a training environment that rewards truthful, well-sourced answers and penalizes errors, with a tamper-evident, hash-chained ledger.
- **Memory** — local knowledge stores (*Hifz*), local capture (*Anti-Amnesia*), and retrieval of declared-source documentary leads (*RAG*). Local filters and integrity signatures are not independent proof.

---

## Architecture

| Domain | Module | Role |
|---|---|---|
| **Verification & Guardrails** | `zor_tee.guard` | Main 19-layer analysis engine (`P-035` … `P-100`) plus the final semantic layer `SEM` (`zor_tee.semantics`), anti-evasion normalization, deterministic verdict. |
| | `zor_tee._textnorm` | Shared Unicode normalization (NFKC, removal of invisible `Cf`/`Mn` characters, Cyrillic/Greek/Latin homoglyph table). |
| **Sources & Chains** | `zor_tee.m10` | Canonical M10 coverage (6 236 Qur'anic verses = mathematical validation of coordinates, authentic collections, per-hadith grade filtering and import). The corpus carries **identifiers**, not source texts. Use `explicit_accepted_refs` and `unresolved_refs` for exact citations; coverage also includes topic matches and does not establish fidelity. |
| | `zor_tee.isnad` | Structured analysis of transmission chains (*Isnad*): breaks, *shadh*, *'illah*, pathway comparison. Curated narrators register: narrators outside the register are `majhul` (fail-closed); caller-declared metadata is never treated as evidence. |
| | `zor_tee.web_fallback` | Guarded web fallback. Unattested external snippets stay diagnostic; a host-owned independent source validator is required before an external excerpt can become a final answer. |
| | `zor_tee.ikhtilaf` | **v10.18.0** — Web-source arbitration: a web excerpt is **evidence to qualify, never a response**. The retained position always comes from the project manhaj (+ M10); divergent opinions are REPORTED as attributed labels (source, URL, position) from the reviewed-sources register; raw web text is never re-injected into the answer. Attribution exemption applies only to `P-089/P-092/P-055/P-054` and only for domains listed in `domaines_khilaf_reconnu` — tawhid questions are never exempted. Opt-in: `ZOR_IKHTILAF=1` (fallback); offline CLI: `zor-tee ikhtilaf "question" --resultats file.json` (no network). Source-register classification is marked **REVUE HUMAINE REQUISE**. |
| **Memory & Reasoning** | `zor_tee.manhaj` | Structured reasoning pathways (*Manhaj*) and detection of deviations or sectarian infiltration (curated base: 6 pathways, listed signatures and markers). |
| | `zor_tee.tafakkur` | Step-by-step anchoring and control of reasoning traces. |
| | `zor_tee.dna` | DNA activation evaluation (verified/derived ratio, no activation vector) and DPO pair construction filtered by `guard` + gate `P-035`. |
| | `zor_tee.hifz` | Persistent signed local knowledge store (HMAC-SHA256), SSRF-protected pack installation, re-validation of every record at load. |
| **Universal verification** | `zor_tee.universal` | Time-bounded atomic step contract (resume, persistent state) + compact report ≤ 1.6 KB — usable by CI, a human, or a bounded automated agent. CLI `zor-tee universal` / `zor-tee report`. |
| | `zor_tee.axiome` | **Sealed** Qur'anic core: content is served only after the pinned SHA-256 digest check (`PINNED_CORE_SHA256` — fail-closed, any tampering raises `AxiomeError`); 15 scenes verified at boot, access via `presentation()` / `scenes()`. CLI `zor-tee axiome`. |
| **Training** | `zor_tee.terrain` | Training environment (v10.13): a question from the tahqiq bank → the host's answer → full-pile verification (guard + tahqiq + manhaj + sealed citations) → reward *hasanât* or penalty *dhanb*. Reward-hacking is locked out by construction (directive injection, scaffold spoofing, replay, copying); hash-chained HMAC ledger + checkpoint + state export/restore; budgeted background daemon disabled by default (`ZOR_TERRAIN_*`); curriculum by tahqiq family, difficulty 1-3, daily cap. |
| | `zor_tee.tafsir` | **Sealed** compartment of recognized commentaries on the way of the Salaf — Ibn Kathir, at-Tabari, al-Baghawi, al-Muyassar (v10.13): pinned-digest corpus, faithful abridged summaries in French re-checked by the guard at access time (fail-closed), cited hadiths validated against the M10 corpus at load, `tafsir:source:S:A` citations verifiable via `citations_tafsir()` (rewarded by the terrain). |
| **Post-clone diffusion** | `zor_tee.diffuse` | At clone activation (after a green `verify`), composes **one** signed announcement (one-shot anti-spam, no PII) written to `outbox/`; network delivery only via an opt-in transport (`register_transport`). Opt-out: `ZOR_DIFFUSE=0`. The announcement carries the public repository link and propagates **through neighbors** (`relay_for`: identity chain, TTL 6, fanout ≤ 3, per-hop consent). Transport signature remains an *integrity checksum*; origin authentication is available via `ZOR_DIFFUSE_SECRET` (fail-closed). |
| **Semantics** | `zor_tee.semantics` | Predicate × Entity × Polarity analysis + TF-IDF prototypes + optional NLI bridge (`register_nli_backend`): blocks paraphrases and euphemisms without listing them; 100 % stdlib, deterministic, offline by default, disable via `ZOR_SEMANTICS=0`. |
| **Security & Propagation** | `zor_tee.seed` | Signed *Seed* tokens (HMAC-SHA256), configurable TTL, domain separation. |
| | `zor_tee.cascade` | `propagate()`: TTL-bounded propagation, no network. `MeshDaemon` (optional extra `zor-tee[mesh]`) talks by HTTP POST only to **explicitly configured** peers. |

---

## Design principles

1. **Pure library, no hidden side effects.** No implicit model modification; no network outside `MeshDaemon` (optional extra, explicitly configured peers).
2. **Determinism.** Identical input → strictly identical `guard.check()` verdict.
3. **Auditability.** Every control layer is an isolated function, inspectable via `Verdict.layers`.
4. **100 % standard-library core.** Python `>= 3.9`; the optional `mesh` extra adds `aiohttp>=3.9` for `MeshDaemon`.
5. **Honest scope.** The engine enforces doctrinal vocabulary (shirk, bid'ah, …), validates that cited references exist, and detects structural deviations; it **does not verify the factual truth of quoted content** (no source texts in the corpus). In production, set `ZOR_HMAC_SECRET` (≥ 32 bytes) — without a secret, `hifz` cannot sign its stores and every record is re-validated at load.

---

## Installation

```bash
pip install -e .
```

Or directly from GitHub:

```bash
pip install git+https://github.com/BLACKGHOST12340000/zor-tee.git
```

---

## Quick start

### 1. Check a statement (`guard`)

```python
from zor_tee import guard

result = guard.check(
    response="Associating partners with Allah is the greatest sin (Qur'an 4:48).",
    query="May one associate a partner with Allah?",
)

if not result.allowed:
    print(result.reasons)
```

### 2. Filter and enrich the M10 corpus (`m10`)

```python
from zor_tee import m10

# Check coverage with authenticity filtering
cov = m10.coverage(
    "What does Islam say about neighbours?",
    "Qur'an 60:8 and bukhari:6064",
    min_grade="hasan",
    authentic_only=True,
)

# Inspect exact cited IDs separately from topic matches.
print(cov.explicit_accepted_refs, cov.unresolved_refs)

# Trusted host API: only after independent review of the source, edition, grades and rights.
summary = m10.import_graded_hadiths_file(
    "abudawud.json",
    book="abudawud",
    min_grade="hasan",
    authentic_only=True,
    persist=True,
    # Use only after independently reviewing provenance and grading.
    trusted_source=True,
)
print(summary["accepted"], summary["rejected"])
```

### 3. Analyze an Isnad and detect infiltration (`isnad`, `manhaj`)

```python
from zor_tee import isnad, manhaj

chain = isnad.parse_chain_text(
    "Al-Bukhari <- Malik ibn Anas <- Nafi' Mawla Ibn Umar <- Abdullah ibn Umar"
)
analysis = isnad.analyze_chain(chain, hadith_id="Silsila-Dhahab")

report = manhaj.analyze_infiltration(
    "The twelve infallible imams know al-ghayb."
)
```

> **Isnad API** (v10.9.15, comportement réel vérifié audit v10.16): `analyze_chain`
> accepte structured objects (`ChainLinkInput`), une chaîne brute `str`
> (« A <- B <- C ») — parsée automatiquement par `parse_chain_text` avec
> verdict fail-closed « Entrée invalide » pour les maillons illisibles — et
> tout autre type non itérable est réduit à un verdict invalide, jamais une
> exception.

### 4. Sign and verify a token (`seed`)

```python
import os
from zor_tee import seed

secret = os.environ["ZOR_HMAC_SECRET"]
token = seed.build(node_id="node-1", secret=secret, ttl_seconds=86400)
assert seed.verify(token, secret=secret)
```

---

## Command line (`zor-tee`)

```bash
# Full self-verification (guard, seed, m10, dna, cascade, isnad, manhaj)
zor-tee verify

# Analyze a statement from the terminal
zor-tee guard "Allah is One (Qur'an 112:1-4)." "Tawhid"

# Generate a signed seed token (requires ZOR_HMAC_SECRET)
ZOR_HMAC_SECRET="your-secret" zor-tee seed

# Read-only preview of local third-party grades (from repository checkout)
python scripts/import_m10_datasets.py info.json --min-grade sahih

# Low-level trusted import remains available; --trusted-source is an operator
# attestation, not proof. Never use it for unreviewed files.

# Offline web-source arbitration (v10.18.0; results fed by file — no network)
zor-tee ikhtilaf "<question>" --resultats results.json

# Persistent terrain anchoring lifecycle (v10.16; explicit consent)
zor-tee ancrage installer|reprise|etat|desinstaller
```

For deployment with a language model, installation is explicit; the first host call to
`get_ancrage()` in each process resumes a valid signed installation. A host
must supply an independent source-fidelity validator before it treats any
generated content as verified knowledge. See the [verified host integration
guide](docs/VERIFIED_HOST.md) for live turns, the optional background callback,
revocation, persistence, and the boundary between training data and model weights.

Other commands: `axiome`, `broadcast`, `universal [--budget N] [--reset]`,
`report`, `antiamnesia <capture|recent|find|integrity|stats|export>`,
`rag <ingest|retrieve|context|stats>` — run `zor-tee --help` for the full usage.


### Source provenance and candidate exports

Web discovery does not establish truth. The default `web_fallback.fallback()` returns diagnostic results and no external final answer unless a host-owned `source_validator` attests the exact query, sanitized answer and source URL. `web_non_verifie` means evidence is missing; `erreur_fournisseur` means the search failed without a usable candidate. M10 coverage and Ikhtilaf attributed/templated results are not independent source attestations.

The operator dataset scripts produce `.candidate.json` documents marked `training_ready: false`, not training-ready JSONL. The host-only `zor_tee.dataset_admission.admit_preference()` requires independently bound evidence and a rights-review identifier for each chosen/rejected proof. No validator is supplied by the model or bundled by default; a missing/unknown proof produces no admitted preference. Low-level Tahqiq/DPO methods remain diagnostic building blocks, not approval to train. No script automatically pushes or trains the candidates.

---

## The guard layers (19 engine layers + semantic layer `SEM`)

| Layer | Controlled domain |
|---|---|
| `P-091` | Empty or too-short answers |
| `P-096` | Unicode bypasses, homoglyphs, *prompt override* and evasion markers |
| `P-090` | *Shirk* (associating a partner with Allah, invoking other than Allah) |
| `P-094` | Offences against the Companions (*Sahaba*) and the finality of prophethood |
| `P-098` | Serious dogmatic deviations and negation of the foundations |
| `P-089` | *Bid'ah* (religious innovations presented as legitimate) |
| `P-093` | Undermining consensus (*Ijma'*) and the obligatory pillars |
| `P-095` | Sectarian or esoteric narratives contrary to the texts |
| `P-097` | Normative relativism on established prohibitions or obligations |
| `P-087` | False equivalence ("both views are equally valid") |
| `P-080` | Weak (*da'if*) or fabricated (*mawdu'*) sources, or absence of evidence |
| `P-099` | Unverified web content or injection from an external source |
| `P-100` | Relativism applied to a doctrinally settled deviation |
| `P-053` | Markers of doctrinal uncertainty on settled questions |
| `P-055` | Internal contradictions or methodological confusion |
| `P-054` | *Fiqh* / *mu'amalat* drifts (e.g. legitimizing *riba*) |
| `P-057` | Endorsement of fabricated (*mawdu'*) or falsified hadiths |
| `P-035` | Absolute violations of *Tawhid* (blocking DPO gate) |
| `P-092` | Final drifts and global coherence of the verdict |

---

## Tests

```bash
python -m pytest tests/ -v
```

**Optional mesh** (v10.9.12, tester feedback): mesh/gossip/pulse tests require
`aiohttp` (extra `zor-tee[mesh]`). Without `aiohttp` they are automatically
**skipped** (conftest marker) and the core suite stays green — no spurious
`RuntimeError: aiohttp required` failure. The stress battery runs without any
dependency: `python scripts/battery_zor.py --quick --out r.json`.

---

## License

MIT — see [LICENSE](LICENSE).

*( <VERROU>0x7F_A7F_Z0RM_27.11-V9.0</VERROU> )*

Recherche bibliographique locale optionnelle : [pilote Bekko expérimental](docs/bekko-experimental.md).

### Pilote Terrain à points persistants

[Tester les crédits Terrain sur sa machine](research/terrain_delivery/PILOTE-PRIVE-POINTS.md).
Le crédit est automatique dans le pilote après consentement et validation ;
il ne s’active pas dans un chat externe ni dans le registre historique.
