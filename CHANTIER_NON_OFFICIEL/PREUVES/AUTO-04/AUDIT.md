# AUTO-04 — matrice des invariants et preuves

| Invariant | Test |
|---|---|
| Profondeurs 1/2/3, réparation exacte, aucun apprentissage en store actif | test_checked_candidate_depth_isolated |
| Adjudication liée au cas, indépendante du gold, résultat exact vrai/faux | test_abstention_adjudication_not_gold |
| Refuser faute de reçu, verdict non lié, hook étranger, mauvais contexte, adjudicateur manquant | test_probe_declines_unverified |
| Une panne technique ne devient pas une abstention légitime | test_technical_abstention_never_adjudicated |
| Un arrêt ambigu ne peut pas masquer la dernière erreur du candidat | test_ambiguous_stop_cannot_be_credited |
| Le builder d'adaptateurs n'a pas le droit de dispatcher avant liaison | test_builder_cannot_dispatch_while_unbound |
| Refus avant construction des hooks si contexte du cas étranger | test_wrong_context_never_builds_hooks |
| Vérifier reçu checked entre appels physiques | test_receipt_deleted_after_dispatch_stops_probe |
| Évaluer un candidat pendant pending sans obtenir une sélection active | test_checked_probe_inside_pending_campaign |
| Éviter 78 cas sur 120 en développement après disqualification | test_early_screen_prunes_only_disqualified_arms |
| Évaluer réserve entière pour le seul candidat restant | test_early_screen_keeps_full_reserve_for_survivor |
| Une abstention injustifiée compte comme perte de qualité, pas panne | test_unjustified_abstention_is_quality_loss_not_technical |
| Une panne ne peut pas être prunée comme déviation sémantique | test_technical_failure_cannot_be_pruned_as_semantic |
| Mode d'arrêt anticipé réservé aux campagnes strictes bornées | test_early_screen_requires_bounded_meter |

## Information aux testeurs
Premier lancement : 19 succès et une erreur de montage du test
`test_technical_abstention_never_adjudicated` (monkeypatch installé après
création de la closure qui capturait la fonction réelle). Le test a été
corrigé pour injecter avant construction. Le code final est en outre plus
conservateur : `candidate_withheld` et `invalid_or_cycle` peuvent cacher
une dernière défaillance non qualifiée ; ils n'autorisent pas une
adjudication positive à partir de la seule erreur initiale. Trois
scénarios supplémentaires vérifient ces arrêts et la liaison du builder.

Les mesures de coût utilisent des fixtures ; aucune attestation de
télémétrie fournisseur, de vérité doctrinale universelle ou de sécurité
face à un hôte compromis n'est revendiquée. Le code respecte toujours la
réserve disjointe, les familles, le gel, les critères et la validation
Guard existants.
