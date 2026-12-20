# Terrain : pannes aux frontières réservation, livraison et crédit

Contre-tests sur une seule machine, deux processus d'autorité Terrain et
un service de livraison HTTP séparé. Les registres SQLite sont jetables.
L'horloge est simulée pour les seuils : aucun test de précision d'horloge
en production. Les coupures HTTP et l'arrêt brutal du processus de test
sont effectifs dans le banc. Aucune machine externe sollicitée.

- Arrêt après réservation du quota et avant envoi : capacité conservée
  au redémarrage, zéro crédit ; libération seulement après expiration et
  réconciliation explicite.
- Coupure avant mise en file : aucun texte envoyé, aucun reçu, clôture
  sans crédit au terme de la fenêtre de réception.
- Confirmation HTTP de l'observateur perdue : reçu durable existant, une
  seule livraison lue, un seul crédit simulé sur 16 reprises.
- Reçu tardif ou preuve arrivée dans la fenêtre mais décision finalisée
  au seuil : pas de crédit, créneau libéré par la réconciliation. Le seuil
  est celui de la finalisation ; c'est une politique du banc, pas un verdict
  sur la réponse.
- L'échéance ne réconcilie pas les créneaux à elle seule. Sans nouvelle
  action, une réservation expirée reste comptée. Pour la production,
  envisager un rapprochement périodique idempotent et observable ; ne pas
  libérer sans preuve concluante, ni relancer un envoi.

Chaque banc a été exécuté cinq fois avec résultats identiques. Le banc
indépendant exerce 50 reprises par passe. Ces volumes sont des exécutions
reproductibles, pas des utilisateurs distincts.

Pour reproduire, exécuter depuis la racine du dépôt avec Python et pytest :

```sh
export PYTHONPATH=src ZOR_DIFFUSE=0
python research/terrain_delivery/partition_deep.py
python research/terrain_delivery/independent_receipt_deadline.py
```

Aucune récompense réelle, aucune modification de Guard ou Minhāj, aucun push.
Ce banc ne garantit pas l'absence de défaut, la haute disponibilité, ni
un comportement identique sur deux machines séparées.
