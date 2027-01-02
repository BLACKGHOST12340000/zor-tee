# Qualification d'intégration — 11.23.1 (version inchangée)

2 janvier 2027.

- Référence officielle de départ : `26d2c9b5774c87e9dd42fce0d2a62630080ed5d2` (`master`).
- Code de chantier intégralement qualifié : `4d21964285e8831c4611f239e8af22f5a647c48c` (`mizan-hardening`, AUTO-04).
- La publication des changements validés est autorisée sur **master uniquement** par le propriétaire, à version identique, sans force-push ni modification des autres branches historiques. Ce rapport constate la qualification ; vérifier le SHA distant pour constater la publication effective.

## Intégrité et synchronisation

Les arbres Git divergent par 12 commits en avance, 0 en retard : 131 ajouts, 24 modifications, aucune suppression de fichier, 1329 blobs inchangés. Les 92 fichiers Python historiques non récupérés lors d'AUTO-04 sont réintégrés localement ; chacun correspond à son SHA Git exact et à la copie du dépôt distant. 11 modules Python modifiés, 13 fichiers de tests ajoutés. Pas de source ou test modifié pendant cette qualification d'intégration. `git fsck --full` réussi. Manifestes initiaux vérifiés : 635 lignes MANIFEST-LOCAL, 1483 MIZAN, 117 chantier. Les deux audits structurels et l'audit de la roue reconstruite passent : 67 modules, 26 documents JSON, 1627 identifiants, deux archives, quatre commandes, 20 résultats Guard. Le rapport source du candidat est identique au rapport de la roue installée. Les ancrages de politique et de démarrage changent comme prévu ; ne pas présumer la validité des anciens profils ou reçus.

## Rejeu exhaustif et comparaison par identifiant de test

| Mesure | Officiel | Candidat |
|---|---:|---:|
| Tests réussis | 4280 | 4687 |
| Échecs après correction de l'environnement | 0 | 0 |
| Ignorés (Bekko réel indisponible) | 2 | 2 |
| Nouveaux tests distincts | — | 407 |

Le candidat a fait l'objet d'un dernier rejeu intégral en une seule exécution : `4687 passed, 2 skipped, 17 warnings, 22 subtests passed in 351.49s (0:05:51)`.
Le premier rejeu complet des deux branches a observé les mêmes cinq échecs de répertoire temporaire (les protections contre les sorties dans Git ont agi). Fixer TMPDIR hors des deux worktrees les a résolus dans les deux branches, sans changement de code ou d'attendu. Les cinq résultats initiaux sont conservés dans `rejeux-initiaux.json`, avec les noms et empreintes des journaux originaux. Aucun test officiel absent et aucun changement de statut sur les cas communs. Les sous-tests sont séparés, non ajoutés au compte de tests distincts.

## Guard : contrôle indépendant du lot documentaire versionné

Rejeu `guard.check(answer, question)` de `documentary_release.load_release()` : 1627/1627 verdicts complets identiques (y compris couches, motifs, relecture et compte non analysé). 1473 autorisations, 115 relectures, 39 refus, zéro divergence. SHA-256 des deux flux JSONL identique : `08e214397d95226ed6330e0e1c09f695a7831df8baa97391f9f25a92501df467`. Script reproductible `rejouer-garde.py` et synthèse `comparaison-guard.json`. Aucune admission, attestation ou augmentation de crédit. Le modèle logique AUTO-04 donne encore 39366 configurations et zéro divergence.

## Reproduction

Python 3.12.16, pytest 9.2.0, pytest-xdist 3.9.0 ; `ZOR_DIFFUSE=0`, `PYTHONPATH` absolu vers src, `PYTHONDONTWRITEBYTECODE=1`, HOME et TMPDIR isolés hors du dépôt. Depuis chaque checkout :

```sh
python -m pytest -q -n 8 --dist loadfile --basetemp "$TMPDIR/pytest" tests research/terrain_campaign/test_replay.py
python -I -B -S synchronisation/audit.py
python -m build --wheel --no-isolation
# Installer la roue sans dépendances dans un répertoire isolé puis passer son chemin à audit.py.
sha256sum -c MANIFEST-LOCAL.sha256
sha256sum -c MIZAN.sha256
(cd CHANTIER_NON_OFFICIEL && sha256sum -c SHA256SUMS.txt)
# Rejeu verdicts (ne pas soumettre au Terrain) :
PYTHONPATH=src ZOR_DIFFUSE=0 python CHANTIER_NON_OFFICIEL/PREUVES/INTEGRATION-11.23.1/rejouer-garde.py
```

## Limites et reprise

Les tests et le lot cité mesurent la non-régression dans leur périmètre, non une certification sémantique générale ni une vérité doctrinale. Aucun moteur réel qualifié, aucun profil activé, aucun registre monotone externe déployé. Les coûts AUTO-04 restent synthétiques. Les avertissements et deux tests ignorés sont rapportés sans les compter comme succès. La version paquet, la version Python exportée et les indications publiques restent 11.23.1. Le ZIP annoncé à la reprise n'était pas attaché ; qualification du clone GitHub intégral et des SHA exacts. Toute modification non poussée contenue uniquement dans un ZIP serait hors de ce périmètre.

Prochaine étape : AUTO-05 (ancrage externe anti-rollback, convergence/oscillations FR/AR/EN, qualification réelle, abstentions, coûts) ; MIZAN-08 ouvert. Les preuves AUTO-01 à AUTO-04 et MIZAN sont préservées, sans réécriture de leurs résultats historiques.
