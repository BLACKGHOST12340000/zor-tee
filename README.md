# zor-tee

[Pilote 13 · Gardes, Mizan et Sonde 4 — guide de test](LIRE-DABORD.md)

**Project signature:** `0x7F_A7F_Z0RM_27.11-V9.0`
<!-- <VERROU>0x7F_A7F_Z0RM_27.11-V9.0</VERROU> -->

ZOR-TEE is a Python toolkit for reviewing generated answers about Islamic sources. It separates policy checks, reference lookup, evidence, and the decision to publish an answer. The core runs locally with the Python standard library.

**Package version: 11.23.1** · [Activer les avis de mise à jour](MISE-A-JOUR.md) · [Quick start](docs/QUICKSTART.md) · [Documentation](docs/README.md) · [Architecture](docs/ARCHITECTURE.md) · [Changelog](CHANGES.md)

**Resource navigation:** [ordered reading guide for language-model hosts and integrators](docs/README.md#start-here-for-a-language-model).

## Get started

From a local checkout, in a virtual environment:

```sh
python -m pip install .
ZOR_DIFFUSE=0 zor-tee verify
zor-tee guard "Allah is One (Qur'an 112:1)." "What does Al-Ikhlas say about Allah?"
```

`verify` runs eight local checks. A Guard result applies the configured rules; it is not an attestation of a quotation or a judgment on every claim in the answer.

### One-command deferred Terrain test

From a fresh checkout on a system with Python 3.9+ and POSIX file locks
(for example, Linux or macOS):

```sh
python3 research/terrain_campaign/smoke_deferred.py
```

No installation, API key, or external model is required. This explicit
command temporarily enables the pilot for an isolated test of traffic
deferral, exclusive execution and duplicate-free credit. It uses
deterministic test fixtures, deletes its temporary register and neither
starts a permanent service nor enables the pilot for an application.

## How the pieces fit

| Step | What it provides | What it does not prove |
| --- | --- | --- |
| Policy review | Guard, Semantics and Minhāj assess configured rules and context. | An allowed answer is not automatically factually correct or complete. |
| Source work | M10 indexes reference identifiers. Local readers open supplied passages. Web discovery and RAG locate leads; Isnad assesses chain structure. | An index hit, snippet, summary or acceptable chain does not attest the quoted text. |
| Host decision | The host supplies independent reviews of fidelity and coverage. The publication pilot returns a final decision before display. | Installing the library does not activate it in an external chat. |
| Memory and exercises | Hifz stores local records. Terrain and private credits are separate, opt-in workflows. | A lookup, trace or test credit does not train a language model or verify an answer. |

For a host application, start with the [host integration guide](docs/VERIFIED_HOST.md) and the [publication coverage contract](docs/PUBLICATION_SCOPE.md). Keep doctrinal templates and search leads separate from independently reviewed answers.

## In this repository

- [`src/zor_tee/`](src/zor_tee): runtime and bundled indexes. See the [module map](docs/ARCHITECTURE.md).
- [`docs/`](docs/README.md): API, integration guides and audit references.
- [`tests/`](tests/README.md): regression and integration tests. Run `python -m pytest tests/ -q` from the checkout with pytest installed; optional dependencies affect coverage.
- [`scripts/`](scripts/README.md), [`research/`](research/README.md), [`reports/`](reports/README.md): maintenance tools, experiment harnesses and historical results.
- [`resources/`](resources) and [`datasets/`](datasets/README.md): source resources and historical dataset material. Historical files are not automatic approval to train.

Sharing the repository is optional. `zor-tee broadcast` explicitly prepares an invitation with the public repository link. Without a configured transport, it stays local. It does not install code, push a commit or automatically relay to other systems.

[MIT license](LICENSE) · Source material has its own [provenance and usage terms](resources/provenance/README.md).

### Lot documentaire de 1 627 propositions (revue et crédit automatique conditionnel)

Le [lot épinglé et son mode d'utilisation hôte](docs/documentary_release_1627.md)
sont distincts des sondes historiques : 1 579 précontrôles réussis, 48 en
quarantaine. Le crédit virtuel est automatique après admission authentifiée
et test réel réussi, y compris une formulation différente munie de sa propre
attestation indépendante; aucun brouillon n'est admis ou crédité par publication.

### Tester dans une interface de chat (hôte unique)

La [passerelle Terrain Chat](docs/TERRAIN_CHAT_BRIDGE.md) permet un échange
JSON ou MCP local de questions seules et de réponses réellement produites.
Elle distingue les scores historiques provisoires de l'observation
documentaire, sans délivrer d'attestation ni de crédit de production.
