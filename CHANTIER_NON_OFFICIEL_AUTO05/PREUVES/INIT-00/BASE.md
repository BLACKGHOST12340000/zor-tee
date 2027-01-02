# Baseline immuable de reprise

Officiel : commit `fbd4bf05f0b1773a477beb7fb922381fc6882a4d`,
arbre `b4843f4f17cb2576c6e7e5ee70b258360d9a1b83`.
Référence 11.23.1 : 4687 tests réussis, 2 ignorés, 22 sous-tests, zéro échec ;
1627 verdicts Guard complets identiques. Les preuves d'intégration du cycle
précédent sont conservées dans `CHANTIER_NON_OFFICIEL/PREUVES/INTEGRATION-11.23.1`.

Premier constat : `EvolutionStore.activation_checkpoint` fournit un pin exact
mais n'est pas un service monotone. Une restauration de l'état et d'un ancien
pin est possible si l'hôte ne les conserve pas indépendamment. `mizan.Engine`
prend en charge sept familles d'adaptateurs natifs, mais chaque reçu est lié
à une identité moteur et à l'empreinte du code ; aucun reçu portable ne peut
être réputé qualifié sur un autre moteur.
