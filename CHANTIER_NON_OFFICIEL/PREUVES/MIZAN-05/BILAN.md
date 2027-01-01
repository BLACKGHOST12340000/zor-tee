# MIZAN-05 — candidat non officiel, 1er janvier 2027

Parent vérifié : 1f51ef1409526eb26cbe465acaa46040963b36b1 (MIZAN-04).
Version officielle 11.23.1, master inchangé. Aucun profil activé.

## P0 — comptabilité de la réparation
- Nouveau rôle `repair_proposer` dans le registre de consommation de Mizan.
  Le budget optionnel peut désormais couvrir la voie de réparation stricte,
  le premier examen, chaque proposition et la revalidation d'une solution
  mémorisée. Les hooks natifs, atomiques, secondaires et documentaires sont
  vérifiés avant génération ; la proposition native est désactivée dans
  cette voie. Seules les sources épinglées locales sont autorisées pour la
  réparation ; catalogue et vérification locale ne sont pas des appels LLM.
- Le même registre doit réserver avant chaque appel, vérifier le reçu et
  refuser si le relevé est manquant, incorrect ou inexploitable. Le proposeur
  doit être distinct des réviseurs et associé au même registre.
- Le plafond est vérifié avant le débit du quota persistant de réparation
  puis une seconde fois atomiquement à l'appel réel. Une réservation
  impossible en mode séquentiel ne consomme pas un essai persistant.
- Une panne de comptage interdit la sortie et l'apprentissage. Une panne
  lors de la revalidation ne doit pas être traitée comme une contradiction,
  ni mettre la solution antérieure en quarantaine.
- Mizan contrôle localement le texte candidat avant d'engager de nouveaux
  réviseurs. Ce contrôle ne peut que refuser : les candidats qui passent
  restent soumis à tous les examens, au reçu et à la vérification finale.
  Une pré-vérification refusée ne modifie pas le cache ; elle peut être
  retestée plus tard. Le contrôle local supplémentaire a un coût CPU.
  Les callbacks de pré-vérification et d'acceptation du chemin direct sont
  des veto locaux de confiance ; Mizan fournit les siens.

### Mesures synthétiques reproductibles
Chaque appel de fixture déclare 100 tokens d'entrée et 10 de sortie.
La comparaison du veto utilise le même code MIZAN-05, sans/avec veto local,
avec observation native réelle et graphe strict sur sources synthétiques.
Aucun moteur réel n'a été invoqué.

| Scénario | Appels | Tokens déclarés |
|---|---:|---:|
| Proposition bloquée, sans veto anticipé | 16 | 1760 |
| Même proposition, veto local anticipé | 13 | 1430 |
| Réparation réussie | 21 | 2310 |
| Revalidation cache réussie sans proposition | 20 | 2200 |

Économie locale : 330 tokens déclarés, 18,75 % dans ce seul scénario.
La comparaison réparation/cache illustre une économie déjà inhérente
à la revalidation locale ; ce n'est pas un gain nouvellement inventé.
Les coûts ne sont pas des relevés de véritables tokenizers/fournisseurs.
Les appels cachés effectués à l'intérieur d'un callback, retries et
annulations restent à comptabiliser par l'adaptateur de transport ;
le registre ne certifie ni indépendance des modèles ni dépenses réelles.
Le critère de calibration v4 et les exigences de preuve ne sont pas affaiblis.

## P1 — signal Guard P-090
Grammaires fermées de destinataires directs et modalités : constructions
passives, exclusives, clivées, avec refus arabes explicites. Pas de
dispense des règles documentaires, ni de permission générale d'afficher.
FR/AR/EN : on distingue l'invocation adressée au destinataire de la prière
pour le bénéficiaire. Cas de question, de description et de négation
encore à approfondir.

| Corpus P-090 | Avant | Après |
|---|---:|---:|
| Anciennes formulations exploratoires : endossements détectés | 0/9 | 9/9 |
| Anciennes formulations : autres phrases sans P-090 | 8/9 | 9/9 |
| Total devenu ciblé | 8/18 | 18/18 |
| Nouveau corpus exploratoire : endossements détectés | 3/10 | 8/10 |
| Nouveau corpus : autres phrases sans P-090 | 10/14 | 11/14 |
| Total nouveau corpus | 13/24 | 19/24 |

Le nouveau corpus a été fixé avant le changement de grammaire et n'a
pas servi à l'ajuster. Il n'est pas statistiquement indépendant ni
représentatif. Les 5 erreurs restantes incluent deux formulations
d'approbation et trois descriptions/questions signalées à tort par P-090.
Ces chiffres concernent uniquement ce signal, pas la permission de
publication, la justesse religieuse générale ou l'ensemble de Guard.
Les matrices contiennent aussi les autres couches et le signal review.

## P2 — qualification
Les commandes ollama, llama-cli, llama-server et vllm ne sont pas
installées dans la session ; aucun moteur configuré n'a été exécuté.
Pas de qualification réelle ni de promesse de réduction générale de
tokens. Prochaine étape : adaptateurs avec plafonds effectivement
appliqués, relevés d'usage par requête et tentative, séparation des
pannes/abstentions, corpus disjoint et mesures de coût/latence.
Les preuves MIZAN-03 et MIZAN-04 restent intégralement conservées.

Reproduction : `PYTHONPATH=src:tests python CHANTIER_NON_OFFICIEL/PREUVES/MIZAN-05/mesure.py`
et `PYTHONPATH=src:tests python CHANTIER_NON_OFFICIEL/PREUVES/MIZAN-05/mesure-reparation.py`.

## Non-régression finale
1322 tests réussis, zéro échec, aucune exclusion de la sélection locale,
dont 30 tests propres à MIZAN-05.
Commande : `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=src:.deps:tests:. python -m pytest -q tests`.
La copie reconstituée reste partielle ; la suite historique intégrale
n'a pas été rejouée. Les trois fichiers sources modifiés correspondaient
aux blobs Git exacts du parent avant modification. Les vérifications
locales Axiome, piliers, Tawhid, politique et 30 empreintes de démarrage
sont positives. Les 20 couches de verdict restent présentes.
