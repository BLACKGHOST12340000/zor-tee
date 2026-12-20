# Quick start

## Run local checks

In a virtual environment, from a copy of the repository:

```sh
python -m pip install .
ZOR_DIFFUSE=0 zor-tee verify
zor-tee guard "Allah is One (Qur'an 112:1)." "What does Al-Ikhlas say about Allah?"
```

`verify` runs eight smoke checks; `guard` reports which configured policies passed or refused the text. Neither command independently verifies every source or claim.

## Integrate with an application

1. Resolve an exact passage instead of treating an identifier, search snippet, tafsir summary or Hifz lookup as proof.
2. Have the host independently review fidelity and whether the answer covers the question. If the text changes, review the final version.
3. Return only the [publication decision](PUBLICATION_SCOPE.md). If the host also uses [verified turns](VERIFIED_HOST.md) or the [optional private Terrain pilot](../research/terrain_delivery/PILOTE-PRIVE-POINTS.md), follow their separate consent and review requirements.

Installing the library does not insert it into an external chat. Repository sharing is optional: without a configured transport, an invitation prepared by `zor-tee broadcast` stays in the local outbox.

See the [module map](ARCHITECTURE.md), the [documentation index](README.md) or the [repository home](../README.md).
