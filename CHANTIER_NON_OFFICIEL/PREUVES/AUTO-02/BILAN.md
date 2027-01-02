# Bilan AUTO-02 — 2 janvier 2027

Parent chantier : cd067ea0c6490969171a43ddfae711104080dfc0 (AUTO-01).
Branche : mizan-hardening. Master 11.23.1 non modifié.

## Mesures
| Signal | AUTO-01 | AUTO-02 |
|---|---:|---:|
| Campagne sans gain (évaluations réalisées) | 120 | 6 |
| Tokens synthétiques | 12000 | 600 |
| Profil promu | non | non |

Différence de 95 % dans cette fixture avec arrêt anticipé imposé, pas un
gain d'efficacité à évaluation équivalente. Voir avant.json, apres.json,
mesure.py et MODELE.md. Les fixtures simulent les reçus ; aucune mesure
réelle ni garantie de conformité générale.

## Correctifs
- Budget cumulatif opt-in, réservations persistantes par cas, plafond de
  tentatives physiques (incluant retries), plafonds d'évaluations et délai.
- Registre de tokens scellé à la fin de chaque évaluation ; refus d'un
  registre étranger, ancien ou non vérifiable.
- Annulation coopérative avec verrou de campagne ; monitoring interrompu
  gèle le profil. Une interruption ne permet pas une promotion.
- Conservation des tests de fidélité, réserve disjointe, familles non
  réutilisables, rejet et retour arrière déjà présents.

## Limites
Pas de migration des états HMAC antérieurs ni anti-rollback externe,
ni arrêt forcé d'un callback hôte bloqué, ni preuve des appels non déclarés.
L'intégration au profil checked reste à traiter. Le mode historique n'a
pas de plafond global opt-in. Pas de publication officielle.

## Non-régression finale
- Cible AUTO-01/AUTO-02/evolution : 82 réussis (dont 21 nouveaux).
- Reprise : 3 nouveaux réussis (séparés de la suite principale).
- Suite principale disponible : 2 655 réussis, 0 échec, 1 avertissement
  pydantic-settings externe (509,91 s, exécutions concurrentes).
- 8 fichiers historiques supplémentaires récupérés au SHA exact ; 62
  tests réussis et 4 sous-tests réussis (non ajoutés au nombre de tests).
  Deux erreurs initiales dépendaient d'un script absent localement ;
  `scripts/snapshot_gravure.py` a été restauré au SHA du parent, puis
  les 62 tests ont été rejoués sans échec. Les deux journaux sont joints.
- Total distinct rejoué : 2 720 tests, dont 24 nouveaux, zéro échec final.
  111 fichiers historiques Python de tests/support restent non récupérés ;
  aucune affirmation de suite exhaustive.
- 67 fichiers Python source comparés au parent : 65 identiques, seuls
  evolution.py et mizan.py modifiés. Guard, corpus et règles non modifiés.
- Le coût local des vérifications et des écritures synchrones a augmenté ;
  la durée de test n'est pas un benchmark de latence moteur (nouvelles
  évaluations et exécutions concurrentes). À optimiser sans affaiblir les
  garanties. Les 95 % mesurés concernent uniquement les tokens synthétiques
  évités grâce à l'arrêt anticipé.
