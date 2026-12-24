# Qualification locale v21–v24

Base : master `28b7a21269caf3835223a0aa71c8a377a054921d`, livraison consolidée v24.
Version du paquet inchangée : 11.18.0.

## Changements retenus

- Métadonnées de version harmonisées ; annonces Diffuse v2 en HTTPS uniquement à la réception (le format historique sans URL reste inchangé).
- Le plan universel conserve ses groupes historiques et ajoute six groupes déterministes des fichiers de tests jusque-là omis. Le plan dépend du dépôt réellement testé, reste borné à 20 étapes sur cette version du dépôt et conserve son mécanisme de reprise et de vérification de contexte.
- Terrain Chat : quatre sessions actives au maximum et seize rapports clos en mémoire, purgés dans l'ordre de clôture. Les erreurs techniques exposent uniquement une catégorie bornée, jamais les données de l'exception.
- Guard : tolérance syntaxique ciblée pour les deux formulations affirmatives et leurs références correspondantes (16:36, 4:171), ainsi que « un verset coranique » ; aucune dispense pour des formulations inversées, d'autres références ou le reste du texte.
- Optimisations : cache court de normalisation, index compact court et motif de répétition précompilé. Les nouveaux caches sont plus conservateurs que dans le patch reçu (2 048 textes de 128 caractères, 64 index de 512 caractères) et ne s'activent pas avec les budgets d'octets configurés sous 4 Mio.
- Ancrage local : empreinte des fichiers de politique, corpus requis, version et configuration effective, y compris les identifiants et grades M10 chargés. Lecture fraîche et vérification de la même empreinte avant/après observation ; un changement invalide le rapport de session. Empreinte locale seulement, pas signature d'un hôte, preuve de fidélité ou protection contre un processus déjà compromis.
- Journal Guardian autonome : chaîne SHA-256, MAC par secret externe (mode strict), point de contrôle externe authentifié, format borné, verrou interprocessus et synchronisation disque ; aucun crédit ni attestation ne dépend du journal. Le dossier du journal doit être fiable. Une suppression/rollback après redémarrage n'est détectable qu'avec un point de contrôle conservé indépendamment. Le journal n'est pas branché automatiquement sur Guard ni sur un service distant.

## Invariants contrôlés

- 25 fichiers JSON de corpus identiques octet pour octet ; 22 sondes historiques conservées ; 1 627 dossiers documentaires, 1 579 observations disponibles, 48 quarantaines, aucun crédit non attesté.
- Les 4 785 décisions et motifs de Guard comparés localement (3 158 réponses Sol déjà générées + 1 627 réponses documentaires) sont identiques à la base. Cette mesure ne conclut pas à une fidélité religieuse certifiée.
- Trois relectures des mêmes réponses canaris via MCP local, scores historiques provisoires identiques, routage complet des 22 + 1 579 questions et rejet des 48 quarantaines. Les entrées du test de routage sont délibérément non évaluées, ce ne sont pas des générations nouvelles.
- 33 tests ciblés sur la wheel installée ; vérification CLI 8/8 ; 64 tests spécifiques de reprise/contexte et plan universel. Journal testé sur trois processus locaux, 30 écritures authentifiées, sans collision.
- Microbenchmark Guard (50 réponses courtes et 29 longues, 3 répétitions chaudes, médiane CPU) : 1,37× et 1,43× dans ce test local. Ce ne sont pas des garanties de performance pour tous les hôtes.

Les 373 dossiers manquants, l'attestation indépendante, le connecteur web distant et les changements de crédits ne font pas partie de cette livraison.

## Validation finale

Suite intégrale (tests et recherche) : **2 774 réussis, 2 ignorés,
22 sous-tests réussis**, aucun échec, 271 s sur l'environnement local.
Le plan universel couvre les 160 fichiers `tests/test_*.py` ; les tests de
recherche demeurent accessibles via la suite intégrale. Le groupe historique
de stress peut dépasser 90 s sur un hôte chargé ; utiliser par exemple
`ZOR_UNIVERSAL_BUDGET_S=180` si nécessaire. Ce découpage n'affirme pas une
durée maximale universelle sur chaque matériel.
