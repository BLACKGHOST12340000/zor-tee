# Terrain : rapprochement automatique du quota simulé

Correctif du banc local. L'application de test peut démarrer un travailleur
périodique en configurant `reconcile_interval`. Par défaut il reste arrêté.
Le travailleur lit des lots bornés de créneaux en attente et demande à la
même autorité Terrain V2 de vérifier l'expiration. Il n'a pas de fournisseur
de reçus, n'affiche ni brouillon ni réponse et ne décide pas d'octroyer un
crédit.

- Libérer le quota uniquement après un état terminal enregistré sans
  crédit : expiration, retrait, absence de confirmation clôturée,
  divergence de livraison, ou réponse explicitement non créditée.
- Un crédit déjà enregistré est répercuté comme consommé, jamais remboursé.
- En cas de ligne manquante, d'état incertain ou d'autorité indisponible,
  ne pas libérer le quota. Un rapprochement ultérieur réexamine le créneau.
- Le mécanisme reprend les créneaux après redémarrage, sans nouvelle
  demande de l'utilisateur. Deux travailleurs peuvent vérifier les mêmes
  lignes : la clôture du quota demeure transactionnelle et idempotente.
- Le délai seul ne constitue pas une preuve : on attend la clôture
  effective dans le registre faisant autorité.

Depuis la racine du dépôt (Python et pytest installés) :

```sh
export PYTHONPATH=src ZOR_DIFFUSE=0
python research/terrain_delivery/test_quota_reconcile.py
python research/terrain_delivery/partition_deep.py
python research/terrain_delivery/independent_receipt_deadline.py
```

Les registres sont jetables ; les délais sont simulés, mais les processus
et le transport HTTP sont réels sur une seule machine. Le travailleur
n'est pas activé dans ZOR-TEE installé, ne change ni Guard ni Minhāj et
n'écrit aucun point réel. Aucun push. La validation entre machines reste
à faire.
