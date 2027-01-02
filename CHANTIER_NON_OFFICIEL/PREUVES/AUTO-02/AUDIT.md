# Invariants et frontière de confiance — AUTO-02

| Invariant | Vérification automatisée | Limite |
|---|---|---|
| Aucun appel si la réservation complète ne tient plus | test_global_budget (tokens, tentatives, cas) | Les appels hors adaptateur ne sont pas observables |
| Une tentative physique réservée avant invocation | test_retry_charged_in_total, test_uncertainty_is_not_zero | Le callback hôte doit limiter le transport à une requête par ticket |
| Usage incertain distinct de zéro | test_uncertainty_is_not_zero, test_restart_with_reserved_probe | La réservation n'est pas un maximum réel sans transport contrôlé |
| Clôture atomique d'un registre strict | test_sealed_meter_cannot_dispatch_later | Le code Python hôte de confiance n'est pas sandboxé |
| Aucun nouveau profil sur campagne incomplète | test_global_budget, test_deadline, test_legacy_cancel_prevents_next_evaluation | Un profil précédemment qualifié peut rester sélectionnable après échec d'évolution |
| Monitoring incomplet = gel | test_monitor_budget_is_not_success, test_restart_monitor_freezes | Réactivation / requalification explicite ultérieure |
| Pas de campagne concurrente sur le même répertoire | test_no_overlap_after_cancellation | Pas de verrou distribué entre répertoires ou hôtes |
| Réserve consommée après interruption | test_restart_with_reserved_probe | Restauration complète d'un vieux fichier HMAC authentique non détectée |
| Une amélioration réellement moins coûteuse peut être promue | test_complete_campaign | Coûts synthétiques et labels fournis par fixture ; pas de qualification réelle |

## Protocole de recherche AUTO-03
1. Relier le profil vérifié checked à l'évolution bornée, en contrôlant
   l'identité du moteur, du profil, de sa révision et de la politique avant
   génération, avant tout nouvel appel de réparation et avant rendu.
2. Sceller séparément les reçus des transports puis joindre les registres
   génération/révision d'un même cas. Interdire des compteurs doublons,
   manquants, partagés ou incompatibles avec la campagne.
3. Vérifier un ancrage d'état monotone séparé du répertoire local ; simuler
   interruption au point de persistance et restauration d'un ancien état.
   Ne pas réinitialiser automatiquement la confiance.
4. Mesurer sur un moteur réellement disponible, en isolant version,
   tokenizer, contexte et adaptateur, coûts d'entrée/sortie et appels
   auxiliaires. Comparer à qualité et corpus identiques. Déclarer les
   appels non observables comme inconnus, jamais zéro.
5. Réaliser des campagnes indépendantes FR/AR/EN, sans recycler la réserve.
   Distinguer réponse acceptée, abstention légitime et échec technique.
6. Mesurer le coût des contrôles et deux écritures synchrones par cas,
   notamment sur disque lent. Réduire le coût uniquement si les garanties
   de réservation persistante et de clôture restent démontrées.
