# Terrain : points persistants en pilote privé

L'essai utilise un registre SQLite dédié, deux comptes de test et un serveur
HTTP lié à la boucle locale. Les points sont non monétaires et valables
uniquement dans ce bac. Le registre historique Terrain, le mode simulation,
Guard et Minhāj ne sont pas modifiés. Ne pas ouvrir les routes du banc au public.

Le crédit de 10 et la finalisation de l'exercice appartiennent à la même
transaction. Le tour est unique. Le pilote exige un exercice accepté, une
revue complète et une confirmation du texte livré. Deux crédits sont autorisés
par compte et par campagne. La liste des comptes est fournie explicitement
par l'hôte privé à la création. Une instance avec une liste différente
ne peut pas ouvrir le registre. Utiliser `withdraw(actor)` pour retirer
un participant sur toutes les instances partageant la base : ses tours
en attente sont révoqués dans la même transaction, sans effacer son
solde acquis. Utiliser une base neuve pour cette version du pilote.
Un registre existant du mode simulation n'est pas importé.

Depuis la racine du dépôt, dans un environnement Python avec pytest.
Le pilote `zor_tee.terrain_private_points.PrivatePoints` comptabilise
automatiquement les points sur les exercices acceptés et vérifiés :
aucun réglage supplémentaire ne déclenche le crédit. Chaque installation
indépendante a son propre registre. Ce n’est pas encore un solde commun à
plusieurs machines.

```sh
export PYTHONPATH=src ZOR_DIFFUSE=0
python research/terrain_delivery/test_private_points.py
python research/terrain_delivery/check_private_points_extra.py
python -m pytest -q tests/test_terrain_exercise_shadow.py
python -m zor_tee.cli verify
```

Trois passes locales : deux écritures de 10 et solde de 20 relu par un
autre processus. Une écriture après une correction validée et une après
la reprise d'une confirmation, malgré 16 reprises concurrentes. Zéro
écriture pour le refus sans preuve, l'offre sans acceptation, le retrait
et un tour au-delà du plafond. Réponses et revue déterministes préparées
pour le test ; aucun appel LLM ni participant réel.

Avant diffusion publique : tester de vrais participants consentants sur un
hôte authentifié, vérifier les reçus de l'interface réelle, la persistance
et le quota partagé avec deux machines. Ne rien activer par défaut dans
les chats des participants.
