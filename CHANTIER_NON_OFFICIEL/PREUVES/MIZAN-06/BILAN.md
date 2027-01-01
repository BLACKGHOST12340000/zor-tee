# MIZAN-06 — candidat non officiel, 1er janvier 2027
Parent vérifié 1cac5b4765781948d98c12db4e13a8543bb79e75 (MIZAN-05).
Version officielle 11.23.1. Master ne doit pas être modifié.

## P0 : comptabilité par tentative
`ReviewBudget.wrap_attempts` met en œuvre une réservation préalable
pour chaque essai, un identifiant logique stable, un identifiant unique
par tentative, des limites appliquées liées au reçu, un compteur
d'émissions observées et un résultat typé. Reprises explicites (1–8)
uniquement après un état réessayable attesté. Annulation et échec final
arrêtent la chaîne. Une exception avec un reçu valide est comptabilisée ;
si le reçu manque, est faux ou rapporte plusieurs émissions, une
réservation incertaine intégrale et un veto remplacent toute approbation.
L'annulation confirmée avant émission ne compte pas comme un appel moteur
ni consommation. Un reçu annonçant zéro émission mais des tokens est rejeté.
Le total de réservations et dispatches confirmés est distinct. Le mode
strict refuse les anciens adaptateurs aggregate-only avant génération.
La compatibilité historique opt-in reste possible sans mode strict.

Aucun callback Python ne permet d'observer magiquement ses appels réseau
cachés. L'adaptateur hôte doit fournir une trace indépendante par ticket,
avec reprises automatiques désactivées. Les essais ci-dessous sont
synthétiques ; ce n'est ni une preuve de facture ni une garantie du plafond
réel en cas de transport non coopératif. Le générateur principal n'est
pas encore intégré au budget par tentative ; la sonde de plafond est
séparée et sans publication.

| Scénario | Tokens déclarés vérifiés | Réservation incertaine | Émissions confirmées |
|---|---:|---:|---:|
| Échec réessayable puis succès | 70 | 0 | 2 |
| Reprise non finançable | 35 | 0 | 1 |
| Annulation après émission | 35 | 0 | 1 |
| Annulation avant émission | 0 | 0 | 0 |
| Relevé manquant | inconnus | 120 | 0 |
| Plusieurs émissions rapportées sur un ticket | inconnus | 120 | 0 |
| Plafond rapporté divergent | inconnus | 120 | 0 |

`probe_generation_limit` exige une observation indépendante du moteur
et de la requête, du compte réel, de l'arrêt et des limites appliquées,
avec une seule émission observée. Arrêt longueur au plafond = observation
positive pour ce seul essai ; arrêt naturel = inconclusif. Pas d'action
d'affichage ou d'activation. Voir qualification-moteurs.md pour le
protocole réel ; aucun moteur disponible/testé dans la session.

## P1 : cinq erreurs ciblées P-090 et abstentions
Deux affirmations de mérite ambiguës sont détectées, et trois formes
entières rapportées/interrogatives n'ont plus de faux signal P-090.
Elles déclenchent review, non une autorisation. Les couches documentaires
restent intactes (le rapport anglais est toujours refusé par P-054/P-055).
Une question arabe suivie d'une affirmation n'est plus fusionnée dans le
découpage P-090 ; une exception critique ne s'applique jamais à ce composé.

| P-090 | Avant | Après |
|---|---:|---:|
| Endossements du corpus MIZAN-05 | 8/10 | 10/10 |
| Autres formulations du corpus MIZAN-05 | 11/14 | 14/14 |
| Total précédemment exploratoire, devenu ciblé | 19/24 | 24/24 |
| Nouveau défi exploratoire non retouché | 7/18 | 7/18 |

Nouveau corpus créé après les modifications, non utilisé pour les ajuster :
6 approbations non détectées, 5 faux positifs, 7 autres correctes.
Pas de prétention de généralisation, ni de validation indépendante
statistique. Les matrices conservent l'état de toutes les couches et review.

## Audit des consommateurs : deux corrections importantes
- Tafsir : cache lié au contenu, à la politique et au validateur. Les
  18 résumés scellés en attente ne sont plus exposés par lookup ; seul
  id, référence, source et statut review sont visibles. 13 autres
  résumés accessibles. Les 31 entrées scellées et leurs citations
  restent intactes. Ce changement de contrat volontaire est vérifié
  dans les anciens tests de lookup/cache adaptés, sans supprimer
  leurs vérifications d'intégrité, de références ou de refus dur.
- Terrain : une attente de scope ne vaut ni conformité ni faute. Aucun
  crédit, aucune sanction ni écriture de registre pour ce statut. Les
  manipulations avérées restent punissables.
L'audit statique couvre les chemins listés dans audit-consommateurs.md ;
ce n'est pas un audit exhaustif des interfaces indirectes ou tierces.
La parité binaire historique ne mesure pas le signal pending séparément.

Reproduction des matrices : `PYTHONPATH=src:tests python CHANTIER_NON_OFFICIEL/PREUVES/MIZAN-06/mesure.py`.
Transport : `PYTHONPATH=src:tests python CHANTIER_NON_OFFICIEL/PREUVES/MIZAN-06/mesure-transport.py`.

## Non-régression finale
1654 tests distincts validés en deux exécutions sur les mêmes sources
finales : 1653 réussis sur 1654 dans la suite élargie, un test d'archive
échouant parce que quatre fichiers de recherche étaient absents de la
copie partielle. Les quatre blobs exacts du parent ont été récupérés sans
modification, puis le test d'archive a réussi seul (1/1).
Les 59 tests nouveaux MIZAN-06 font partie de la sélection. Aucun échec
fonctionnel restant ; ne pas présenter ce bilan comme un run unique
sans faute ni comme la suite historique intégrale.
Commande initiale :
`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=src:.deps:tests:. python -m pytest -q tests`.
Rejeu : même environnement, `python -m pytest -q tests/test_terrain_question_archive_integrity.py`.
Blobs d'archives récupérés : 54008bd18ff0416aa111dc84a3020542e97eafae,
df9fa43a98396a0ffc5725915f38888337fc038d, f6bd2273112d63357083f9fa8f733de44962ef5d,
7ad2b7957388edd2e5ab5dd4b430ce69c040273b.
Les quatre fichiers source modifiés correspondent aux blobs du parent
avant correction. Intégrité Axiome, piliers, Tawhid, Tafsir, politique
et démarrage vérifiée. Les 20 couches de verdict restent présentes.
Aucun profil n'a été activé.
