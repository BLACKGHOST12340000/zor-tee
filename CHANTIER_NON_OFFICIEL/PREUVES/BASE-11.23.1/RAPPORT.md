# ZOR-TEE 11.23.1 — Publication officielle

1er janvier 2027.

Dépôt public https://github.com/BLACKGHOST12340000/zor-tee

- Base officielle 11.22.0 — 0e07db588f639c40838d1b0816c7258f71c0aa54
- Guard-60 — 6f6e3e3b20113e7839e6f04ff368bf6eee685405
- Nouvelle version officielle 11.23.1 — 26d2c9b5774c87e9dd42fce0d2a62630080ed5d2
- Branches master, development, guard-hardening, audit-regression au même commit après publication, sans mise à jour forcée.
- 28 commits et 96 fichiers modifiés depuis la précédente version officielle.

## Tests et validation

| Référentiel | Réussites | Échecs | Ignorés |
| --- | ---: | ---: | ---: |
| Version officielle 11.22.0 | 4214 | 0 | 2 |
| Guard-60 avant qualification finale | 4238 | 37 | 2 |
| Version officielle 11.23.1 | 4280 | 0 | 2 |

Suite commune tests et research/terrain_campaign/test_replay.py. Python 3.12.16, pytest 9.2, pytest-xdist, avec répertoire temporaire hors du dépôt Git. Les tests ignorés utilisent un modèle Bekko réel indisponible. La suite finale rapporte également 22 sous-tests réussis et huit avertissements.

L'évaluation hôte réutilise le verdict natif pour la correction et rétablit la vérification Minhaj. La relecture est un signal distinct de l'autorisation. Les anciens tests vérifient désormais les nouveaux contrats de CLI, les notices suspendues et les repères éditoriaux, tout en conservant les assertions de classification, de veto et de provenance. Le code source et la roue Python installée passent l'audit de synchronisation. Les deux manifestes et les six manifestes additionnels contrôlés passent. Une nouvelle copie de master reproduit exactement le rapport structurel du code source testé.

Les 1627 verdicts documentaires historiques complets de Guard-32 sont conservés à l'identique, avec 1473 autorisations, 115 relectures et 39 refus. Les 872 autres entrées d'essai n'ont pas été retrouvées sous forme reproductible. Les 68 cas du banc Guard-32 passent dans les deux ordres avec les trois changements d'attendu documentés dans REPRISE.md. 2048 contrôles de graphes passent également. Les six réserves de libellés de scène et les notices PI-4/IB-5 restent conservées. Les détails des cas et de la portée sont dans REPRISE.md du dépôt.

## Reproduire

Récupérer le commit publié depuis GitHub. Depuis sa racine, dans un environnement Python isolé contenant pytest et pytest-xdist, exécuter ces commandes.

```bash
export PYTHONPATH=src
python -m pytest -q tests research/terrain_campaign/test_replay.py
python -I -B -S synchronisation/audit.py
sha256sum --quiet -c MANIFEST-LOCAL.sha256
sha256sum --quiet -c MIZAN.sha256
```

Pour rejouer les verdicts documentaires, depuis la racine du dépôt publié, lancer PYTHONPATH=src python /chemin/vers/historique/rejouer.py. Le script compare les verdicts complets, sans soumettre les réponses au Terrain.

Le dossier installation contient la roue Python construite et vérifiée localement. Installer dans un environnement Python distinct. Démarrer une nouvelle session et recalibrer les profils, car l'empreinte de politique et l'ancrage changent. Préserver séparément les anciens magasins et reçus. La publication GitHub concerne la branche officielle, conformément au mécanisme d'avis de mise à jour qui consulte master.

## Limites

Cette qualification mesure les tests reproductibles et la cohérence du logiciel. Elle ne certifie pas la conformité religieuse générale, les chaînes de transmission, les traductions ou les performances des modèles réels. Guard-31 et les archives originales de certains lots reconstruits restent indisponibles. L'équipe peut effectuer une revue indépendante des sources avant toute qualification de fond.
