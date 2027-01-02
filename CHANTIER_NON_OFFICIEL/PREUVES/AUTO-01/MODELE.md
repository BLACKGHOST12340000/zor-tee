# AUTO-01 — Modèle d'auto-amélioration récursive bornée

Deux boucles distinctes, contrôlées par l'hôte. Elles ne modifient jamais
le code exécutable, les poids du modèle, Guard, les sources religieuses,
les catalogues de preuves ni les règles du jugement. Aucun agent de fond,
aucune activation ou publication de version officielle.

## Boucle A : réparation d'un tour
Une proposition est un brouillon non fiable. Une revue indépendante peut
la valider, la contredire ou constater l'insuffisance de preuve. Les trois
signaux ne sont jamais fusionnés.

```mermaid
flowchart TD
 A[Configuration et état local vérifiés] --> B[Brouillon + contexte exact]
 B --> C[Guard et revue indépendante]
 C -->|accepté et non signalé| D[Contrôle final]
 C -->|contradiction admissible| E[Budget persistant + cache non fiable]
 C -->|preuve manquante / panne / veto| X[Retenir]
 E -->|budget disponible| F[Proposer une correction ou relire indice]
 E -->|budget épuisé| X
 F --> G[Précontrôle local / cycle / quarantaine]
 G -->|refus| X
 G -->|passage| H[Revue intégrale indépendante]
 H -->|contradiction admissible et budget restant| E
 H -->|incertitude ou refus| X
 H -->|texte exact validé| D
 D -->|politique, contexte, profil et reçu valides| I[Réponse contrôlée]
 D -->|écart| X
 I -->|opt-in| J[Indice local non fiable à revalider]
```

Invariants :
- Profondeur maximale choisie : 1, 2 ou 3 propositions par incident exact,
  y compris après réouverture du stockage tant que l'incident est non résolu.
  Un succès vérifié clôt le budget associé. Le nombre de tentatives
  physiques, y compris reprises, est compté séparément par Mizan-07.
- La tentative est débitée avant le proposant, même si le callback échoue.
  Un indice de cache utilise une étape du tour, pas une nouvelle proposition.
- Le proposant ne juge jamais son propre texte à lui seul. Le graphe
  documentaire double, les preuves, Guard, couverture, langue et le contrôle
  final restent obligatoires. Un statut technique, une preuve manquante,
  une portée ambiguë ou une règle non attestée n'autorise pas la réparation.
- Un signalement est une quarantaine exacte, pas un label doctrinal. Une
  suggestion de cache qui échoue au précontrôle est retirée sans inventer
  ni lever un signalement. Le cache n'est jamais une autorisation.
- Aucun texte n'est conservé par défaut. L'option persist_text=True conserve
  des indices contrôlables, sans encryption. HMAC ne protège pas d'une
  restauration externe d'un ancien fichier authentique.
- Une course est vérifiée en plusieurs points, mais le stockage local
  ne constitue pas un verrou transactionnel sur la publication externe.
  L'hôte doit servir la décision seulement après son contrôle final.

## Boucle B : qualification d'une stratégie (1 / 2 / 3 étapes)
1. L'opérateur assemble des familles de développement et de réserve indépendantes,
   avec attentes épinglées et validation documentaire par des rôles distincts.
2. Comparer le profil courant aux alternatives sur le développement. Si
   aucun gain admissible, ne pas appeler le moteur sur la réserve ; les
   identifiants de la réserve restent consommés pour éviter une réutilisation
   opportuniste. En cas de gain, sélectionner une seule alternative.
3. Sur la réserve, mesurer par famille ; toutes ses variantes doivent passer.
   Aucun nouveau défaut ni fausse publication, 100 % des familles de réserve
   attendues correctes pour promotion. Gain de qualité significatif ou
   diminution d'effort >= 5 % sans famille ralentie et test unilatéral
   p <= ALPHA; le seuil historique est conservé.
4. Mode legacy: mesurer le nombre de propositions. Mode opt-in tokens:
   `EvolutionStore(..., measure_tokens=True)` exige une disposition
   indépendante et un ReviewBudget strict et distinct par cas/bras.
   Le profil est lié au mode par domaine HMAC distinct. Aucun passage
   silencieux du mode tokens au mode tentatives.
5. `Evaluation(..., disposition="accepted"|"legitimate_abstention", meter=ledger)`.
   La disposition technique ou inconnue invalide la qualification stricte.
   Une abstention ne peut transporter de texte. Compter les propositions
   logiques et les tentatives physiques séparément, avec reçus, plafonds
   et tokens entrée/sortie. Une erreur inconnue n'est jamais un coût nul.
6. Profil retenu : sélection liée au contexte, à la révision et au mode.
   Mizan vérifie avant comptage, avant dispatch, après génération et avant
   publication ; un profil gelé, transaction pendante, état corrompu,
   révision concurrente ou contexte différent donne un veto.
7. Surveillance sur une nouvelle réserve : retrait si faux négatifs,
   fausse publication, perte de l'avantage token face à un ancien profil
   encore correct. Si panne ou ancien profil également non correct, gel.
   Aucune sélection universelle implicite, aucun nouveau modèle activé.

## Axes de recherche suivants
**AUTO-02 (P0)** : budget total de campagne, délais des callbacks et annulation
coopérative, réservation vérifiée avant chaque arm/probe, reçu de clôture
global ; liaison du chemin respond_checked à cette boucle si elle est
explicitement activée. Révision des risques de rollback local et course
entre signalement et service externe (checkpoint ancré hors du stockage).
**AUTO-03 (P0)** : instrumentation de moteurs réels, séparer prompt,
réponse, reasoning, reprise, récupération, révision indépendante,
réparation et diagnostic ; mesurer latence et ressources.
**AUTO-04 (P1)** : mémoire d'incidents sans texte par défaut, signatures
de familles FR/AR/EN, candidats de développement validés par experts,
réserves réellement disjointes, distinction d'abstention légitime et
refus injustifié ; aucune promotion automatique du corpus documentaire.
**AUTO-05 (P1)** : test de convergence, oscillations sémantiques,
correction qui altère une proposition correcte ou enlève une preuve,
mesurer récupération, qualité, coût par erreur et taux de révision ;
un candidat incomplet reste retenu, pas de récompense du simple refus.
**AUTO-06 (P2)** : essais réels reproductibles, non-régression exhaustive
et qualification avant proposition de publication officielle.

## Limites et responsabilité
Le test par famille suppose que les familles sont effectivement
indépendantes. L'évaluateur et la télémétrie restent des interfaces d'hôte
de confiance, non des preuves cryptographiques de vérité ni de trafic
exhaustif. Le mode tokens est évalué ici à l'aide de fixtures synthétiques,
pas un résultat de moteur réel. Les profils déjà signés sous l'empreinte
historique doivent être requalifiés après changement de code/politique.
Le budget global d'une campagne et les timeouts de l'hôte restent à implémenter.
