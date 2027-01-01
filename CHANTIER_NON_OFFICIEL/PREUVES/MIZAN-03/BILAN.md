# MIZAN-03 — candidat du 1er janvier 2027
Base GitHub exacte MIZAN-02 : cfbe6f6c544b08f6aae7cd1f70eb1f939908317a.
Arbre de base : eba012049bf329fa877074bfdf92aa98493f4a0a.
Version officielle conservée : 11.23.1.

## Résultats reproductibles
- Baseline : 634 tests historiques récupérés, réussis, zéro échec.
- Candidat : 671 réussis (les mêmes 634 et les 37 premiers nouveaux cas).
- Lot ciblé final : 42 réussis, zéro échec (les 37 précédents et cinq cas
  supplémentaires). 676 cas distincts réussis sur les deux exécutions candidat.
- Mode exhaustif contre mode arrêt anticipé du même candidat : 81 contre 63
  appels sur 12 scénarios synthétiques FR/AR/EN. 8910 contre 6930 tokens
  déclarés par fixture (100 entrée et 10 sortie par appel), -22,22 %.
  Trois autorisations et neuf abstentions attendues préservées. Rien ne
  prouve une économie de tokens identique sur un moteur réel.
- Trois réponses contraires à la politique, artificiellement acceptées par
  un réviseur, restent suspendues. Un rejet en seconde passe n'autorise
  jamais les autres affirmations. Une correction valide revoit toutes les
  affirmations. Le fallback peut devenir neutre lorsqu'une contradiction
  n'a pas été examinée.
- Tests d'activation checked sur reçus et lecture d'exécution simulée ;
  invalidité, appels non enrôlés, budget insuffisant, lecture invalide :
  publication suspendue.
- Mizan, les empreintes de politique, les deux corpus Axiome et le nombre
  de couches sont contrôlés. Aucune modification des fichiers de Guard ni
  des données scellées.
- Aucun moteur réel, aucun profil activé, aucun appel de modèle distant.
  La suite intégrale (4342 réussites historiques MIZAN-02) et l'audit
  synchronisation/audit.py ne sont pas exécutés ici : copie locale partielle,
  reconstruite depuis la roue vérifiée et les objets GitHub. Le clone
  direct a précédemment rencontré une erreur de certificat. GitHub conserve
  l'arbre complet. Avant publication il faut récupérer et tester ce dernier.

## Commandes depuis la racine Git
Python 3.12, pytest 9.2.0. En environnement isolé :
```sh
export PYTHONPATH=src:tests:.
python -m pytest -q tests/test_mizan*.py tests/test_host_publication.py tests/test_host_observation.py tests/test_guard45.py tests/test_claim_review.py tests/test_targeted_revision.py tests/test_independent_semantic.py
python CHANTIER_NON_OFFICIEL/PREUVES/MIZAN-03/mesure.py
# Qualification officielle, à réaliser sur dépôt complet :
python -m pytest -q tests research/terrain_campaign/test_replay.py
python -I -B -S synchronisation/audit.py
sha256sum --quiet -c MANIFEST-LOCAL.sha256
sha256sum --quiet -c MIZAN.sha256
```
Le compteur synthétique n'est pas un tokenizer ; les jugements ne sont pas
des certifications religieuses. Le critère v4 reste limité aux tokens
du moteur principal. Les frais des callbacks non enrôlés, du scorer, du
retrieval et de la réparation restent hors compteur. Ne pas confondre
réservation prudente et consommation mesurée.
