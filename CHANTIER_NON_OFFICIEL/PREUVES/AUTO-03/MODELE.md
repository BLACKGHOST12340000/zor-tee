# AUTO-03 — activation checked, réparation et ancrage explicite

Chantier expérimental ; aucun changement des critères doctrinaux, du
corpus, de Guard ou des sources authentifiées. Pas de publication officielle.

## Invariants du nouveau chemin

`respond_checked` supporte les options `improvement_store`,
`repair_proposer`, `evolution_store`, `repair_reported` et
`evolution_checkpoint`. L'ancien chemin checked sans réparation conserve son
contrat. L'activation reste explicite (`enabled=True`). Un ticket checked
ne sert pas à autoriser une modification de la politique ni du code.

1. Restaurer le reçu checked : HMAC, identité exacte du moteur, paramètres,
   empreinte de lancement, qualification et politique courante vérifiés.
2. Pour la réparation checked, exiger un RepairStore, un générateur par
   tentative et **un seul** ReviewBudget strict frais pour génération,
   révision, propositions et retries. Pas de registre déjà utilisé, même
   pour un appel à consommation nulle. Vérifier les adaptateurs avant
   comptage. Détecter la réutilisation directe de callbacks entre génération,
   révision et lecture indépendante ; cela ne prouve pas l'indépendance
   de deux wrappers appelant le même fournisseur.
3. Le contexte de l'évolution et de la réparation contient le reçu checked
   exact : aucun transfert silencieux du profil ou du cache non checked.
   Dériver le contexte via `checked_evolution_context`; utiliser
   `report_error_checked` pour un signalement dans ce même espace.
4. Si un EvolutionStore est utilisé, un `evolution_checkpoint` non vide
   et exact est obligatoire. Vérifier l'identité du contexte, l'état
   disponible, le HMAC, le pin et la révision avant le comptage, avant
   chaque tentative physique (incluant retries et propositions) et avant
   restitution. Le pin est le HMAC de tout l'état, pas simplement le numéro
   de révision. Sans EvolutionStore, la réparation conserve sa borne
   historique de profondeur et le contexte checked est encore vérifié.
5. Le ledger ne peut être partagé entre deux tours ni par plusieurs threads
   de dispatch dans un tour checked. Les dépenses et reçus restent
   consultables après clôture ; erreur de télémétrie terminale = aucun
   résultat affiché. Le registre est clôturé à toute sortie, y compris
   refus. L'ancien gate de campagne (délai/annulation/réservation) est
   conservé et composé avec le gate checked.
6. Guard et le graphe de preuves continuent à vérifier le texte proposé ;
   la promotion d'un profil ne remplace jamais ces contrôles.

## Préparation hôte (schéma, pas activation automatique)

```python
context = checked_evolution_context(directory, engine, receipt, key=key, review=review)
store = EvolutionStore(state_directory, secret=secret,
                       context_sha256=context, measure_tokens=True)
# Au moment d'une admission initiale ou transition autorisée, vérifiée :
pin = store.activation_checkpoint(context)
# Persister ce pin dans un registre de confiance INDEPENDANT du state_directory.
# Ensuite lire le pin attendu depuis ce registre, pas le recalculer au démarrage.
# Le même compteur strict neuf pour chaque tour :
meter = ReviewBudget(total_tokens, require_attempt_receipts=True, max_attempts=max_attempts_turn)
# Tous les hooks de révision et de réparation sont liés à meter via wrap_attempts.
# respond_checked(... generation_budget=meter, review_budget=meter,
#    improvement_store=repair_store, repair_proposer=proposer,
#    evolution_store=store, evolution_checkpoint=external_pin,
#    invoke=invoke, observe=observe, observe_attempt=observe_attempt,
#    enabled=True)
```

L'API `activation_checkpoint` fournit une empreinte ; elle ne crée pas un
registre monotone externe. L'hôte doit contrôler lui-même l'avancement du
pin, après validation de la transition. Reconstituer le pin à partir d'un
dossier potentiellement restauré annule la protection. Si le pin externe et
l'état local sont tous deux restaurés, le système ne peut pas détecter le
rollback. Aucune synchronisation réseau, service monotone matériel,
migration ou activation implicite n'est implémentée. Le chemin historique
selection sans pin demeure compatible et n'offre pas ce contrôle externe.

Les appels physiques précédant un changement ou déjà admis peuvent se
terminer ; l'annulation est coopérative. Les hooks sont du code hôte de
confiance ; seuls les appels passant par le meter sont comptés.
Configuration recommandée : plafond de tokens ET max_attempts au niveau
du registre. Le plafond de tentatives est seulement global s'il est fourni.

## Optimisation locale

`EvolutionStore._load` compare la forme à un ensemble constant de clés,
plutôt que de reconstruire un état initial qui recalculait la politique.
Chaque lecture de l'état existant continue de recalculer une empreinte
fraîche. Les HMAC, les contrôles de forme et de politique, les écritures
synchrones et le verrou ne sont pas supprimés. Mesure : 60 -> 30 snapshots
pour 30 sélections, voir avant/apres/apres-final.json et mesure.py.
Temps local indicatif et non comparable à la latence d'un moteur.

## Limites restantes

- Aucun moteur réel ni télémétrie du fournisseur disponible dans ce chantier.
- Campagne d'évaluation complète : l'adaptateur de qualification de
  profondeurs candidates 1/2/3 sans publication reste à construire ; le
  chemin checked ici est celui d'un profil effectivement sélectionné,
  pas une certification de profils candidats pendant une campagne pending.
- Écrire le protocole hôte de stockage atomique/monotone et de reprise du
  pin externe ; la restauration complète de l'ancien pin reste hors garantie.
- FR/AR/EN sur corpus inédit, abstentions indépendantes, convergence,
  coût des contrôles et qualification réelle : étapes AUTO-04 et suivantes.
- Nouvelle empreinte de code : les anciens reçus/états ne sont pas
  automatiquement migrés, ils doivent être réexaminés et requalifiés.
