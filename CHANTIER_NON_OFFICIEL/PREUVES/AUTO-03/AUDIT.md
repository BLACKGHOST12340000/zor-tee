# Audit AUTO-03 : invariants et preuves

| Contrôle | Test synthétique |
|---|---|
| Génération retry + correction = même registre, tentatives physiques et propositions logiques distinctes | test_checked_recursive_correction_and_cost |
| Aucun comptage si profil invalide, registre séparé ou ancien, hook non lié, pin absent ou faux | test_checked_recursive_preflight |
| Arrêt avant retry si reçu supprimé, révision ou manifeste modifié | test_checked_recursive_retry_stops_on_drift |
| Révision revérifiée avant dispatch de révision/réparation | test_checked_revision_rechecked_before_repair_dispatch |
| Plafond commun des tentatives de génération et de révision | test_checked_shared_attempt_cap |
| Réutilisation directe d'une invocation interdite | test_checked_transport_callback_reuse |
| Signalement utilisateur dans le contexte checked | test_checked_report_namespace |
| Dispatch concurrent interdit sur un registre checked | test_cross_thread_ledger_gate_is_terminal |
| Une empreinte fraîche par lecture ; dérive encore rejetée | test_one_fresh_policy_snapshot_per_existing_load |
| Rollback complet d'un état HMAC authentique rejeté avec pin plus récent | test_authentic_rollback_rejected_by_external_pin |

Les tests utilisent des callbacks et reçus synthétiques, non des jetons
réels de fournisseurs. Ne pas interpréter ces tests comme une attestation
théologique, de sécurité face à un hôte compromis ou de qualité générale.
Aucune modification de Guard, des règles doctrinales, du corpus, des
critères de réserve ou d'éligibilité à la promotion.

## AUTO-04 : proposition de convergence
- Adapter l'évaluateur de qualification au reçu checked sans verrouiller
  la campagne avec une sélection active (pending doit continuer à
  interdire la publication). Chaque bras reçoit une profondeur imposée,
  un dossier isolé, un registre minté par la campagne et des reçus stricts.
- Privilégier des références de correction et d'abstention établies
  indépendamment. Les erreurs techniques restent une troisième classe.
- Comparer versions sur familles indépendantes FR/AR/EN ; gêner
  l'optimisation sur le jeu de réserve, et figer les seuils avant les essais.
- Définir un arrêt sur non-gain, régression de qualité, token budget ou
  oscillation. Révision humaine et retour arrière priment sur davantage
  de récursion. Mesurer en parallèle coût, appels réels et latence.
- Qualifier un moteur effectif seulement si l'hôte dispose du moteur,
  du tokenizer associé et de readbacks fiables.
- Ancrer le pin attendu sur un stockage monotone de confiance indépendant ;
  tester les interruptions entre commit local et progression externe.

## Cas de bout en bout supplémentaires
- test_explicit_checked_report_remediation : correction après signalement
  explicite ; quarantaine de l'incident conservée ; pas d'activation
  implicite du cache signalé.
- test_raw_cache_not_transferred_to_checked_receipt : un remède non checked
  ne vaut pas remède pour un reçu checked.
- test_checked_bad_proposal_receipt_never_learns : mesure inconnue = aucun
  apprentissage ni affichage.
- test_campaign_dispatch_gate_is_preserved : la porte checked ne remplace
  pas la porte d'annulation/limite préalable du registre de campagne.
