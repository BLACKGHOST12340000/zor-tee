# AUTO-04 — bilan du chantier non officiel

Parent : 28953cc59711704b952e691aa3c4d1589f24db5a (AUTO-03).
Master de référence : 26d2c9b5774c87e9dd42fce0d2a62630080ed5d2 (11.23.1).

## Optimisations

- Adaptateur checked de qualification des profondeurs 1/2/3, isolé sur un
  brouillon figé, sans génération, apprentissage actif ou publication.
  Réutilisation du preflight et du gate Guard de la réparation checked.
- Registre strict fourni par la campagne, contrôle du reçu et du contexte
  à chaque appel, adjudication indépendante liée à la requête sans gold.
  Un refus injustifié constitue une perte de qualité. Un motif technique,
  invalide ou ambigu n'obtient jamais le crédit d'une abstention légitime.
- Pruning opt-in des bras de développement déjà disqualifiés (sortie
  incorrecte ou perte d'une famille correcte au baseline), sans modifier
  seuils, réserve, critères statistiques, gate Guard ou monitoring.
- Mesure simulée : 120 -> 42 évaluations ; 12000 -> 4200 tokens ; 78
  évaluations omises, 65 % de réduction, même rejet, profil 3 inchangé.
  Temps de fixture indicatif : 22,766 -> 9,665 s, pas de latence réelle.
- Intégrité au parent : 65/67 fichiers source Python inchangés, seuls
  evolution.py et mizan.py modifiés, aucun fichier source ajouté.

## Validation

- 23 tests ciblés finaux réussis en 248,40 s. Premier lancement : 19
  réussis, 1 échec de montage (injection du monkeypatch après capture de
  la closure). Correction du montage, durcissement de deux arrêts ambigus
  et ajout de trois cas ; journal initial conservé.
- 9 fichiers de tests historiques récupérés au SHA d'origine, conftest
  historique exact, 140 tests complémentaires réussis en 18,79 s.
- Vérification logique exhaustive du prédicat d'arrêt : 39 366 paires de
  configurations de deux familles et deux variantes (six ordres), 32 832
  disqualifications, 67 464 évaluations évitables, zéro divergence avec le
  prédicat complet. Ce modèle abstrait ne qualifie ni la sémantique ni les
  moteurs, et ne compte pas comme tests pytest. `preuve-pruning.py/.json`.
- Suite principale disponible : 2874 passed, 10 warnings, 4 subtests passed in 1149.18s (0:19:09).
- Total distinct : 3 014 tests réussis (2 874 dans la suite principale,
  dont les 23 nouveaux, et 140 complémentaires). Les tests ciblés ne sont
  pas comptés deux fois ; les sous-tests sont rapportés séparément.
  0 échec final. Les 10 avertissements concernent une dépendance
  pydantic-settings et les fixtures Hifz (magasin non signé, fichier
  volontairement surdimensionné). Configurer les secrets en production ;
  ces fixtures ne représentent pas des attestations de production.

## Limites et reprise

- Pas de modèle réel ni génération, pas de passages variables, aucun
  profil activé, aucun service monotone externe déployé. La confiance
  dans le host et l'indépendance réelle des adjudicateurs restent à auditer.
- 92 des 246 fichiers Python tests/support historiques du parent restent
  non récupérés localement (inventaire tests-restants.json, fichiers intacts
  dans le dépôt). La suite disponible ne constitue donc pas
  l'intégralité de la suite historique ni une preuve de fiabilité générale.
- Nouvelle étape AUTO-05 : convergence sur essais inédits FR/AR/EN,
  oscillations sémantiques, coûts réels et qualification des moteurs,
  ancrage monotone externe, récupération des tests historiques restants.
  MIZAN-08 demeure ouvert. Activation et publication officielle distinctes,
  soumises à accord explicite.
