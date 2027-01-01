# ZOR-TEE — chantier non officiel
Branche unique de travail : mizan-hardening. Base officielle 11.23.1 sur master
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
