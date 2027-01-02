# AUTO-02 — contrôle des campagnes d'évolution

État expérimental, sans activation de profil ni moteur réel. Le module
n'écrit pas le code, la doctrine, les sources, ni les règles de validation.

## Contrat opt-in
- Instancier `EvolutionStore(..., measure_tokens=True)` et passer
  `limits=CampaignLimits(total_tokens, per_probe_tokens, total_attempts,
  per_probe_attempts, max_evaluations, timeout_seconds)` à evolve/monitor.
- L'évaluateur local de confiance accepte quatre arguments
  `(probe, steps, isolated_path, meter)`. Utiliser le seul ReviewBudget
  strict fourni (y compris, si applicable, pour le générateur vérifié et
  chaque rôle de révision). Retourner l'Evaluation avec ce même meter.
- Le plafond de chaque cas/bras est constant ; le dernier cas ne reçoit
  pas un plafond réduit. Une réservation complète précède son exécution.
- Les reçus à chaque tentative sont obligatoires ; tentatives, dispatches
  confirmés, tokens connus, réservations incertaines restent distincts.
  Aucun coût inconnu n'est crédité comme zéro. Une réservation incertaine
  n'est pas une borne garantie du transport réel.
- Fin de l'évaluation : clôture atomique du meter, interdiction de
  réutilisation pour de nouveaux appels, puis règlement du registre scellé.
- Une campagne incomplète n'autorise aucune promotion. Le monitoring
  incomplet gèle le profil. Les familles consommées ne sont pas recyclées.
- Un verrou d'exécution maintient une seule campagne par répertoire,
  même lorsque cancel_pending a révoqué la transaction. Un ancien
  évaluateur ne peut valider, ni effacer la transaction suivante.
- Annulation et délai monotone sont coopératifs, vérifiés avant chaque
  évaluation et chaque tentative du transport, ainsi qu'avant décision.
  Un appel déjà admis, concurrent de l'annulation, peut terminer ; un
  callback bloqué ne peut être tué par ce module. Imposer des délais
  réseau/processus au niveau hôte. L'hôte doit désactiver les retries cachés
  et rapporter les limites réellement appliquées.
- Si le processus s'arrête brutalement, le registre persistant garde
  l'état pending et la réservation. L'opérateur doit appeler cancel_pending
  explicitement ; ses coûts incertains sont alors archivés.
- Les anciens appels à trois arguments demeurent supportés mais ne
  bénéficient pas des plafonds cumulés opt-in. Les anciens états HMAC
  ont un schéma différent ; aucune migration ni réactivation silencieuse.
  Les états antérieurs doivent être réexaminés et requalifiés explicitement.

## Évaluation
Mesure synthétique reproductible depuis le dépôt, avec le checkout
AUTO-01 dans BASE et le checkout AUTO-02 courant (dépendances installées) :
```sh
PYTHONPATH="$BASE/src:$BASE/tests" python CHANTIER_NON_OFFICIEL/PREUVES/AUTO-02/mesure.py before
PYTHONPATH=src:tests python CHANTIER_NON_OFFICIEL/PREUVES/AUTO-02/mesure.py after
python -m pytest -q tests/test_auto02.py tests/test_auto01.py tests/test_evolution.py
```
Dans cette fixture, chaque appel coûte exactement 100 tokens simulés.
AUTO-01 effectue 120 évaluations et ne promeut rien. AUTO-02, limité à
1000 tokens, réserve 500 par cas et s'arrête à six cas (600 tokens connus)
avant un septième qui ne peut être entièrement réservé. Ce n'est pas une
comparaison de qualité à charge égale. Une deuxième fixture qualifie une
campagne complète de 200 cas/bras (tokens simulés, profil 2 moins coûteux).

## Travaux restant ouverts
- Intégration explicite, testée de bout en bout, de respond_checked avec
  EvolutionStore/RepairStore ; qualification réelle sur plusieurs moteurs.
- Protection anti-rollback externe et ancrage des états hors répertoire ;
  un HMAC local ne détecte pas la restauration d'un ancien état authentique.
- Délais de transport imposés et annulation de requêtes en vol ; mesurer
  sur vrais moteurs, y compris appels cachés et consommation auxiliaire.
- Stabilité multilingue, abstentions légitimes, convergence multi-rondes,
  coût des écritures synchrones et requalifications historiques.
