# AUTO-03 — Intégration checked et évolution contrôlée
2 janvier 2027, parent AUTO-02 : 4f3b4f1eb7a7672fe9f239440c1f24c91964e44c.
Chantier mizan-hardening, master 11.23.1 inchangé.

## Corrections
- Réparation checked reliée à RepairStore et EvolutionStore, avec registre
  neuf unique strict de génération/révision et contrôle de chaque
  tentative, y compris retry/annulation coopérative.
- Contexte et cache cloisonnés par reçu exact ; préflight du profil et de
  la télémétrie, contrôle continu puis clôture du compteur.
- Pin attendu du dernier état autorisé obligatoire pour un profil évolutif
  checked. test_authentic_rollback_rejected_by_external_pin reproduit
  le retour à un état HMAC valide, avec refus avant comptage si pin récent.
  Aucun service monotone externe implémenté ; l'hôte doit stocker et avancer
  ce pin indépendamment, sans réancrer silencieusement un état restauré.
- Suppression du recalcul redondant de policy_sha256 à chaque chargement :
  60 -> 30 snapshots pour 30 sélections. La fraîcheur, HMAC, règles et
  verrous restent intactes. 0,852 -> 0,438 s (rejeu final 0,455 s) sur cette
  fixture locale, sans moteur, sans garantie de latence en production.
- 65/67 fichiers Python source inchangés par rapport au parent ; seuls
  mizan.py et evolution.py modifiés. Pas de changement de Guard, du corpus,
  des seuils de promotion ou de l'autorisation de publication.
- 23 tests nouveaux ciblés réussis ; première itération 20 réussis, puis
  3 cas supplémentaires (pin manquant/faux et rollback authentique).
- 10 fichiers historiques supplémentaires vérifiés au SHA d'origine ;
  104 tests réussis, 9 avertissements Hifz dans les fixtures (dont magasins
  non signés et fichier surdimensionné volontaire). 11 erreurs de fixture
  au premier lancement, résolues en copiant le conftest historique exact ;
  journaux initiaux et finaux conservés.

## Limites
Pas de qualification réelle moteur, de profil activé ni de service
monotone externe. Aucun pin généré automatiquement pour un état restauré.
Le système ne prétend pas détecter le rollback conjoint état+pin externe,
ni maîtriser les appels hors adaptateur. Les anciens reçus et états sont
liés à une empreinte de code antérieure : requalification explicite.
L'évaluateur d'une campagne de profondeurs candidates checked reste à
construire (isoler les bras d'essais de la sélection d'un profil actif).
101 fichiers Python tests/support historiques ne sont pas encore récupérés.

### Rejeu d'intégration additionnel
4 tests supplémentaires réussis : correction explicite après signalement,
non-transfert du cache ordinaire, absence d'apprentissage sur reçu de
proposition manquant, et préservation du gate de campagne. Total nouveau :
27 tests. Journal tests-integration.log (exécution distincte).
La mesure avec pin externe fixé (apres-avec-pin.json, mesure.py --pin)
confirme 30 snapshots frais pour 30 sélections ; temps indicatif 0,438 s.

## Non-régression finale
- Suite principale disponible : 2 743 réussis, 4 sous-tests réussis,
  1 avertissement externe pydantic-settings, 0 échec (480,74 s).
- 104 tests historiques complémentaires réussis, 9 avertissements de
  fixtures Hifz, 0 échec final ; 4 tests d'intégration séparés réussis.
- Total distinct : 2 851 tests réussis, dont 27 nouveaux. Les 23 tests
  ciblés sont inclus dans la suite principale et ne sont pas ajoutés deux fois.
- 101 fichiers Python tests/support historiques restent non récupérés.
  Les avertissements de Hifz concernent des scénarios de tests sans secret
  de signature et un fichier volontairement surdimensionné ; en production,
  configurer les secrets, et ne pas assimiler ces fixtures à une attestation.
- Aucun moteur réel, profil actif, publication officielle ou modification
  de critères doctrinaux. L'ancrage externe doit encore être déployé par
  l'hôte indépendamment de ses fichiers locaux.
