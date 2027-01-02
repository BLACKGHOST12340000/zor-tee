# ZOR-TEE — chantier non officiel
Branche unique de travail : mizan-hardening. Base officielle de départ du cycle MIZAN/AUTO-04 : 11.23.1 sur master
(26d2c9b5774c87e9dd42fce0d2a62630080ed5d2).
Ne jamais modifier master ni incrémenter la version officielle sans accord explicite.

## Reprendre après interruption
1. Récupérer mizan-hardening, sans réappliquer les correctifs déjà intégrés.
2. Lire ETAT.json, PLAN.md, PROTOCOLE.md, puis REPRISE.md à la racine.
3. Rejouer les tests et vérifier les empreintes avant nouvelle modification.
4. Lire les preuves de chaque étape. Une preuve archivée n'est pas un test neuf.
5. Sauvegarder chaque étape validée par un commit de la branche de travail.

Les sources sont conservées par Git. Les pièces archivées de la base et
MIZAN-02 sont des extraits authentifiés par leur SHA-256, pas des copies de
l'intégralité des dépôts. Le journal MIZAN-01 est une référence au commit.

## Qualification et nouveau cycle
Le dossier `PREUVES/INTEGRATION-11.23.1/BILAN.md` et ETAT.json consignent la qualification intégrale du cycle. La publication sur master uniquement est autorisée à version 11.23.1 constante. Vérifier les refs distantes : si master contient le commit de qualification, le cycle est intégré et ses preuves sont historiques ; le prochain chantier part du SHA officiel courant, sans réappliquer les correctifs. Conserver les preuves précédentes et poursuivre AUTO-05 dans la branche de travail.
