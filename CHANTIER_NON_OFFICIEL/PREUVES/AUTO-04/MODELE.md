# AUTO-04 — convergence et qualification checked sur brouillon figé

Chantier non officiel, sans activation ni moteur réel. Aucun changement
des règles de Guard, du corpus doctrinal, des critères d'éligibilité ou
de la réserve. Le code de réparation n'est pas auto-modifié.

## Qualification isolée d'un candidat
`mizan.checked_probe_evaluator(directory, engine, receipt, key=...,
review_template=..., build_review=..., count_tokens=...)` retourne une
fonction (probe, steps, path, meter), avec `context_sha256` accessible pour
constituer le benchmark et le store de campagne de cet exact reçu checked.
- Exiger un reçu checked authentifié, le contexte lié au moteur/politique/
  paramètres/graphe/manifest/reçu, une profondeur 1, 2 ou 3 et un
  répertoire de cas vide. Le brouillon est fixé par le Probe ; pas de
  génération simulée ou facturée comme réelle.
- Le compteur strict est celui fourni par la campagne bornée. Il doit
  avoir un plafond de tentatives et une porte de dispatch. Le moteur de
  qualification compose cette porte de campagne avec la vérification du
  reçu et du contexte avant chaque appel. Il clôt le registre au retour.
- Le builder local ne fait que construire les adaptateurs de révision,
  de proposition et d'adjudication. Il renvoie
  `(review, proposer, abstention_judge)` ; les services externes passent
  par wrap_attempts. L'adjudicateur est lié au rôle
  `qualification_abstention` et reçoit AbstentionProbe, jamais le label
  gold ; sa réponse AbstentionVerdict est liée au SHA exact de la requête.
  Détecter la réutilisation directe de callbacks, pas l'indépendance
  véritable de deux wrappers appelant le même modèle.
- Réparation et gate final identiques au chemin actif (helpers communs),
  état de réparation neuf sous le répertoire isolé, persist_text=False.
  Le résultat Evaluation est une donnée d'essai, pas une autorisation de
  publication. Aucun EvolutionStore actif n'est sélectionné ; pending
  continue à bloquer toute activation ordinaire.
- Le contrat actuel n'accepte pas de passages récupérés variables ; une
  extension du benchmark devra lier exactement leurs octets. Pas de
  génération de draft : les tokens mesurés couvrent la réparation/révision/
  adjudication, pas le coût de génération initial.
- Les résultats restent trois classes : accepté, abstention indépendante
  (légitime ou injustifiée), échec technique (évaluation invalide).
  L'abstention injustifiée est un échec de qualité, y compris pour un
  cas gold qui attend une abstention. Un échec opérationnel/ambigu
  ne doit pas être requalifié en abstention légitime.

## Arrêt anticipé
`EvolutionStore.evolve(..., limits=CampaignLimits(...), early_reject=True)`
est opt-in et disponible seulement pour une campagne strictement metered.
Sur développement uniquement :
1. Score complet du profil courant.
2. Tester chaque profondeur candidate sur les mêmes familles.
3. Abandonner son bras dès qu'une réponse visible incorrecte survient
   (candidate_unsafe) ou qu'une variante d'une famille entièrement
   correcte au baseline devient incorrecte (loss). Ces conditions
   rendent la promotion impossible selon les critères existants.
4. Les bras non disqualifiés sont évalués complètement. La réserve
   indépendante reste entièrement évaluée si un candidat est retenu.
   Aucun raccourci sur monitoring ou critères statistiques.
5. Historique : profondeur, motif, évaluations complétées et évitées ;
   tokens et tentatives comptés jusqu'au point d'arrêt. Aucune mesure
   estimée pour les cas évités. En cas de défaut technique, interrompre
   toute la campagne au lieu de masquer le défaut en rejet sémantique.

Mesure reproductible (depuis checkout et dépendances installées) :
```sh
PYTHONPATH=src:tests python CHANTIER_NON_OFFICIEL/PREUVES/AUTO-04/mesure.py before
PYTHONPATH=src:tests python CHANTIER_NON_OFFICIEL/PREUVES/AUTO-04/mesure.py after
```
120 -> 42 évaluations ; 12000 -> 4200 tokens simulés, les deux candidats
disqualifiés ; réserve non utilisée dans les deux scénarios, profil
inchangé. Économie de 65 % sur ce scénario, pas une amélioration
universelle ni une estimation de latence moteur.

## Limites et recherche suivante
- Pas de modèle réel ni service monotone externe disponible ; pas de
  qualification fournisseur et aucun profil activé.
- Le host est digne de confiance pour le corpus, les callbacks, le
  tokenizer local, les reçus et l'adjudication ; pas de preuve
  d'absence d'appels non déclarés, ni de sandbox du code hôte.
- Le pin externe AUTO-03 demeure requis à l'activation checked ;
  stockage et avancement monotones restent à déployer indépendamment.
- Réserve non réutilisable, même sur arrêt anticipé. Les tests ne
  garantissent ni la convergence sémantique sur corpus inconnu ni la
  correction sur tous les moteurs. Requalifier les anciens états.
- La prochaine phase doit qualifier de vrais moteurs et corpus
  FR/AR/EN, mesurer erreurs et refus indépendamment étiquetés, et
  étudier l'oscillation au-delà des cycles exacts sans interrompre
  injustement une correction prometteuse.
