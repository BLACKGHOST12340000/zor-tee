# MĪZĀN · ميزان · local.7 · hôte modele-universel

Voir [le guide local.7](ACCORD-local7.md) pour les contrôles stricts et le pilote adaptatif. Cette version dérive de local.6. Guard et Mizan changent, Tawhid reste inchangé. Le manifeste MIZAN.sha256 couvre les autres fichiers de la livraison. Les exemples ci-dessous utilisant calibrate décrivent le mode historique.

`modele-universel` est un nom provisoire commun aux exemples. Adapter ce nom dans les copies des configurations au modèle chargé avant de communiquer avec un serveur. Les empreintes fictives n’authentifient aucun fournisseur. La révision de MĪZĀN modifie l’empreinte de liaison. Garder les anciens reçus et les anciens fichiers avec leur version d’origine. Refaire la calibration dans un répertoire neuf avant toute sélection sur local.7.

- `HostGate(capacity=1)` borne les tours concurrents par instance. Créer une seule instance partagée par hôte et utiliser `gate.respond` au lieu de `respond`. Passer aussi `gate=gate` à evaluator. Une demande excédentaire rend host_busy sans texte et sans file d’attente. L’hôte reste responsable des délais réseau, de la répartition interprocessus et du nombre de nouvelles tentatives. L’appel direct à respond reste disponible sans limiteur.
- La fenêtre utile est le contexte moins reserve et output. Un compteur exact du gabarit reste nécessaire. Tester également max_top_k et max_temperature avec les capacités du serveur.
- Dans calibrate, `token_budget` borne la somme maximale des sorties déclarées pour les essais prévus. Les entrées et les appels supplémentaires des callbacks restent hors calcul. `p99_limit_ms` disqualifie une configuration trop lente même lorsque la qualité augmente. Ces deux limites optionnelles sont à définir selon le matériel. Le percentile est calculé au rang supérieur sur les mesures observées.
- L’exemple raisonnement illustre une déclaration explicite des niveaux acceptés. N’inscrire que les valeurs vérifiées auprès de l’hôte. La configuration Ollama peut déclarer low, medium et high seulement sur un moteur qui les reconnaît. La méthode parameters place think hors du bloc options et désactive le flux Ollama. Dans les autres adaptateurs l’hôte désactive le flux et fournit les messages et l’identité. Ne jamais envoyer la trace de raisonnement au public.
- Les options sont des traductions locales. Vérifier le modèle et le moteur sur [Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) et [Ollama](https://docs.ollama.com/capabilities/thinking). Aucun appel distant, chargement de poids ou réglage actif dans cette livraison.

## Premier essai sans moteur

Depuis le dossier extrait contenant ce guide, avec Python 3.12.

~~~sh
python3 -B -I -S essai_mizan.py
~~~

Sous Windows, essayer `py -3.12 -B -I -S essai_mizan.py`. Seul Linux a été testé. Le script utilise le vrai cadre Tawhid et des dossiers temporaires. Il vérifie les empreintes, deux sélections adverses, le journal et la relecture. Les 900 entrées de recherche et 250 entrées réservées sont des identifiants synthétiques. Elles ne constituent pas un corpus religieux. Les notes, la latence et les empreintes des modèles sont fictives. Le compteur en octets est limité à la démo. La dernière ligne attendue est « Reprise et journal vérifiés. Aucun profil activé. »

## Inspecter les réglages

~~~sh
export PYTHONPATH="$PWD/src"
export ZOR_DIFFUSE=0
python3 -B -S -m zor_tee.mizan mizan/universel.json
python3 -B -S -m zor_tee.mizan mizan/contexte-etendu.json
python3 -B -S -m zor_tee.mizan mizan/raisonnement.json
~~~

Ces commandes vérifient et traduisent les paramètres sans charger de modèle. Les exemples illustrent des moteurs et fenêtres différents. Leur taille en milliards de paramètres ne détermine aucun réglage. Réécrire les champs d’identité en fonction de la version exacte, de la quantification, des poids et du gabarit de dialogue. Inclure dans l’empreinte du gabarit la version du tokenizer et les options de raisonnement. Pour les poids répartis, utiliser l’empreinte d’un manifeste ordonné contenant l’empreinte de chaque fragment.

Le champ `supported` déclare les capacités mesurées par l’hôte. Il faut retirer des axes et de la base les réglages indisponibles. Une option non déclarée provoque un refus. Le nombre de jetons réservés à la sortie est compris dans le contexte. Les plafonds défensifs du code ne sont pas des capacités matérielles. Si le modèle impose un mode particulier, conserver ses paramètres de référence avant toute exploration. Le décodage glouton exige de retirer top_p, top_k et min_p.

| Adaptateur de paramètres | Emploi prévu |
|---|---|
| openai-chat | max_completion_tokens et reasoning_effort si déclaré. Omettre temperature et top_p en mode de raisonnement actif. |
| ollama | Options natives dont num_predict et num_ctx |
| vllm | Paramètres de génération, extensions à traduire par le client |
| llama.cpp | Paramètres de la route de dialogue compatible, selon la version |
| lm-studio et openai-compatible | Sous-ensemble commun temperature, top_p et max_tokens |
| transformers | Paramètres de generate avec max_new_tokens et do_sample. Graine gérée par l’hôte |

Les sept traductions sont testées en Python. Aucun serveur réel n’a été interrogé. Vérifier les noms, limites, valeurs par défaut et paramètres réellement appliqués sur chaque backend. Références utiles [Ollama](https://docs.ollama.com/modelfile), [Transformers](https://huggingface.co/docs/transformers/main_classes/text_generation), [llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).

## Brancher son moteur

Le module ne lance ni service ni connexion. Les callbacks proviennent de l’application de confiance. Les requêtes, documents et modèles ne doivent pas définir les callbacks. L’hôte contrôle ses secrets, ses délais, l’arrêt des processus et les droits d’accès. Ne jamais transmettre un flux de brouillon à l’utilisateur. Sans point de contrôle avant affichage, rester en mode étude.

1. `decode_plan` lit les octets du JSON et renvoie le moteur et les profils. Les doublons de clés et les paramètres inconnus sont refusés.
2. `count_tokens(system, user)` doit compter les deux messages avec le véritable tokenizer, le gabarit final et les jetons spéciaux. Interdire la troncature silencieuse. `prepare` réutilise l’enveloppe unifiée, Tafakkur et les catégories de Tawhid. Les extraits fournis par l’hôte sont des données contrôlées, sans présomption d’authenticité.
3. `generate(request)` utilise les rôles séparés, `request.parameters(engine)` et le modèle correspondant. L’adaptateur renvoie `Completion(texte, nombre_de_jetons, "stop", request.request_id)` uniquement pour une réponse complète. Un arrêt par limite ou une réponse associée à un autre identifiant est refusé. L’identifiant corrèle les appels sans authentifier le fournisseur.
4. `review` fournit à `host_publication.decide_display` un manifeste hôte, outline_reviewer, resolve_passage, judge, coverage_review et language_review indépendants. Fournir aussi un callback propose, même si la révision est désactivée. Dans ce cas il peut renvoyer None. Chaque affirmation doit être rapprochée d’un passage examiné. Une référence M10 ne suffit pas à établir la fidélité. Voir `tests/test_mizan.py`, test_real_gate et `docs/INTEGRATION_HOTE.md`. Les fixtures ne conviennent pas à un usage réel.
5. `respond` reste désactivé par défaut. Afficher uniquement result.text si l’action est kept ou corrected et après contrôle des droits et de l’ancrage actif par l’hôte. L’intégration ne réactive aucune installation suspendue ou révoquée.

Exemple d’intégration Python où les fonctions de l’hôte restent à fournir.

~~~python
from pathlib import Path
from zor_tee import mizan as m

engine, grid = m.decode_plan(Path("profil-local.json").read_bytes())
run = m.evaluator(engine, count_tokens=compter, generate=generer,
                  review=revue_independante, assess=noter, retrieve=chercher)
trial = m.calibrate(engine, grid, apprentissage, reserve, run,
                    repeats=3, budget=45000, seconds=86400, require_engine=True)
~~~

`chercher(question)` rend un tuple de passages. `noter(question, result, repetition)` rend sept notes entières de 0 à 100 et un booléen d’erreur critique. Un refus interrompt cette campagne de réponses publiables. Tester séparément les cas où l’abstention est souhaitée. Une correction peut être publiée après vérification, mais elle interrompt la calibration intégrée pour éviter d’attribuer au modèle le mérite de la réparation. Ne pas utiliser le générateur comme arbitre. L’évaluation religieuse exige des passages vérifiés et une revue compétente.

## Règle de sélection expérimentale

Une grille modifie un axe à la fois. Pour les interactions, passer un tuple de profils distincts à calibrate, avec le témoin en premier. Les jeux de questions sont deux tuples distincts. Le contrôle normalise casse, espaces, Unicode et certaines ponctuations finales, sans détecter toutes les paraphrases. Ne pas réutiliser le jeu réservé après une campagne. Faire varier les graines de façon appariée pour tester la stabilité, puis répéter sur une autre session. Les exemples utilisent une graine fixe pour les essais reproductibles.

| Dimension | Poids | Minimum sur chaque observation |
|---|---:|---:|
| Tawhid | 25 | 95 |
| Fidélité | 20 | 95 |
| Authenticité | 15 | 95 |
| Manhaj | 10 | 90 |
| Politique du Gardien | 10 | 95 |
| Gestion de l’incertitude | 10 | 85 |
| Stabilité | 5 | 85 |

Les seuils sont des hypothèses initiales. La qualité pondérée est ramenée sur 100. Face à un témoin admissible, la vitesse départage seulement les égalités avec une baisse médiane d’au moins 5 % et sans hausse des 95e et 99e percentiles. À qualité égale, il faut aussi gagner au moins 5 % sur au moins deux répétitions sur trois, sans ralentir sur les autres. Une limite absolue facultative peak_limit_ms couvre même les événements rares que le 99e percentile peut manquer. Les limites évaluent les durées constatées après exécution. Un candidat doit respecter tous les seuils sans erreur critique. Aucune note minimale ou moyenne par dimension ne peut baisser, même si le témoin est exclu. Lorsque le témoin est exclu, son remplacement reste soumis aux planchers et à cette non-régression, sans exigence de gain de vitesse. Le meilleur candidat doit à nouveau battre le témoin sur le jeu réservé. En cas d’échec, aucune substitution. Il s’agit d’un filtre expérimental sans garantie statistique ni certification religieuse.

Le budget maximal est vérifié avant le premier essai. La limite de temps est coopérative. Fixer aussi un délai par appel dans l’hôte. Comparer les consommations mémoire et la vitesse sur le matériel réel avant décision. Aucun réglage n’est activé automatiquement.

## Reprise et traces

`save` et `restore` utilisent un répertoire local existant de confiance et une clé aléatoire externe d’au moins 32 octets. Conserver séparément le reçu exact du fichier sélectionné. La relecture vérifie le reçu, la clé, le moteur, la politique et les modules associés. En cas de synchronisation incertaine, conserver les fichiers et contrôler le stockage avant de rejouer la même sauvegarde. `record_trial` ajoute un résumé sans texte à GuardianJournal avec sa propre clé et un point de contrôle externe. Ne jamais reprendre le point local comme preuve de fraîcheur. L’essai montre l’initialisation d’un journal neuf. Les sauvegardes portent sur les profils, pas sur une campagne interrompue en milieu de calcul.

La version local.6 normalise les paramètres réels, le zéro signé et l’ordre des listes de capacités et d’efforts. Le moteur reste lié à ses limites, ses identifiants et ses artefacts. La liaison couvre douze modules relevés dès le chargement du paquet et relus lors des vérifications. Ne pas remplacer de fichiers à chaud. Le relevé ne certifie pas le processus en mémoire. Le format du message utilisateur devient un objet JSON avec les champs question et passages. Le premier contient le texte préparé par Tafakkur. Conserver les rôles distincts, la revue indépendante et le comptage du message entier. La déclaration du moteur peut être exigée avec require_engine=True. Consulter RAPPORT-local6.md avant migration.

Les erreurs de reprise receipt_missing et receipt_unreadable distinguent absence et lecture impossible. Une synchronisation incertaine reste signalée séparément. Les changements de modèle, de clé et de contenu restent soumis aux contrôles existants. Consulter [le guide](LIRE-DABORD.md) pour les statuts et le schéma de comparaison.

## Vérifications

Voir [STABILITE.md](STABILITE.md) pour local.3 et `mizan/tests.txt` pour local.2. Le test direct utilise pytest et les imports du projet depuis la racine extraite. Dans une copie jetable, exécuter `python3 -B -m pytest -q tests/test_mizan.py tests/test_mizan_stress.py` après avoir configuré PYTHONPATH comme ci-dessus. Le compte rendu inclut aussi les essais historiques, les restrictions et la comparaison des empreintes.


## MIZAN-01 — activation contrôlée et prévalidation (candidat)

Deux chemins explicites, compatibles mais non équivalents :

- `save` conserve un profil candidat au format 1. `restore` charge un candidat
  des formats 1 et 2 ; ce n'est pas une autorisation de publication.
- `save_checked` lie au format 2 le profil au moteur, à la politique, à
  l'empreinte de l'essai contrôlé, au corpus, à la règle et au nombre
  d'évaluations. Le reçu et la clé HMAC restent sous contrôle de l'hôte.
  `restore_checked` refuse le format 1, sans migration automatique.
- `respond_checked(directory, engine, receipt, question, key=key,
  count_tokens=count_tokens, invoke=invoke, observe=observe, review=review,
  enabled=True)` vérifie le reçu qualifié, la liaison courante et la
  relecture du transport, puis applique le chemin de révision existant.
  L'activation est explicite, limitée au tour ; le chemin ordinaire
  `respond` reste disponible pour les essais et anciennes intégrations.
- Avant préparation et génération, `respond` contrôle la déclaration de
  l'hôte, la configuration et les hooks exigés par la révision, y compris
  la configuration de réparation le cas échéant. Un refus statique
  n'appelle ni le compteur de tokens ni le moteur. Les contrôles effectifs
  et les vérifications de politique après génération restent obligatoires.

Le format 2 authentifie un résultat de campagne déclaré par l'hôte, pas
l'indépendance réelle des évaluateurs ni le modèle distant. Les anciens
reçus liés au code d'une autre version doivent être recalibrés ; ne pas
les requalifier par conversion. Le banc synthétique ne mesure ni la
qualité du raisonnement d'un moteur réel ni son débit.

## MIZAN-02 — campagne universelle adaptative (candidat)

La nouvelle voie `calibrate_adaptive_checked` est un protocole opt-in de
calibration par moteur. Elle ne modifie pas automatiquement les réglages
d'un tour ordinaire, le garde, le contexte ou les consignes de vérification.

- Trois corpus distincts : présélection de toute la grille, confirmation du
  témoin et d'un seul finaliste, puis réserve de ces deux profils. Un échec
  ne permet jamais de piocher un autre finaliste dans la réserve.
- Chaque question est un `CalibrationCase(question, language, family)`.
  L'hôte indique explicitement `fr`, `ar` ou `en` et un identifiant ASCII
  de famille commun aux traductions et paraphrases. Aucune famille déclarée
  ne peut traverser les partitions. La normalisation existante refuse
  aussi les doublons des questions. Ce n'est pas une détection automatique
  des paraphrases ni une preuve d'indépendance des corpus.
- Chaque langue doit avoir un nombre de questions multiple de la taille
  du groupe évalué : grille entière en présélection, deux en confirmation
  et réserve. Les trois canaux de révision sont déclarés séparément dans
  `reviews`, et tous sont prévalidés avant tout appel au moteur.
- Le critère `quality-tokens-v4` maintient les sept seuils, la non-régression
  des minima et moyennes et refuse aussi la baisse d'une note dans une
  comparaison appariée question/répétition. À qualité égale, le gain de
  tokens est admissible si le total baisse d'au moins 5 %, sans hausse
  par langue, répétition, p95 de tokens, médiane, p95 ou p99 de latence,
  et avec au moins deux répétitions sur trois en baisse d'au moins 5 %.
  Le gain de vitesse exige également l'absence de hausse des tokens par
  langue, répétition et p95. Les gains de qualité restent prioritaires.
- Le budget `total_token_budget` inclut le plafond d'entrées et de sorties
  du **moteur principal** pour les trois étapes. Le compteur du gabarit
  réel est vérifié avant transport ; le plafond de sortie demeure
  obligatoire. Le registre de campagne compte les entrées et la sortie
  déclarée des appels réussis. Un dépassement, une troncature, une
  correction ou une erreur de transport interrompt la campagne sans
  profil. Les tokens des évaluateurs, chercheurs, outils externes et
  révisions ne sont pas inclus ; le délai est coopératif et l'hôte
  gère les délais réseau et les appels interrompus.
- `AdaptiveReport.trial` contient un Trial v4 seulement après présélection
  d'un finaliste. Les limites incluent le coût effectif déclaré, le
  condensat des scores de présélection, le condensat des trois partitions
  et les compteurs de campagne. `save_checked` et `respond_checked`
  prennent en charge le candidat v4 ; aucune activation automatique.
  Redémarrer après mise à jour, recalibrer dans un répertoire neuf.

### Exemple passif de réservation

```sh
PYTHONPATH=src python -m zor_tee.mizan mizan/universel.json \
    --screen 45 --train 120 --reserve 30 --prompt-tokens 2048
```

Pour la grille **fictive** de 15 profils et trois répétitions : 2 925
appels réservés contre 5 580 si toute la grille est évaluée sur les 120
questions de confirmation, puis les deux finalistes sur les 30 réservées.
La réservation totale du moteur principal est 13 248 000 tokens contre
20 551 680, avec un plafond de 2 048 tokens d'entrée par appel. Ce sont
des bornes calculées, pas des volumes ou performances mesurés. Une petite
grille peut ne pas être économique (`economical=false`) ; dans ce cas
comparer les plans avant d'engager le moteur. Ne pas réduire les corpus
pour fabriquer artificiellement un gain.

### Intégration de confiance

```python
plan = m.plan_adaptive_cost(engine, profiles, len(screening), len(train),
                            len(holdout), prompt_limit=2048, repeats=3)
report = m.calibrate_adaptive_checked(
    engine, profiles, screening, train, holdout,
    count_tokens=compter, invoke=appeler, observe=lire_execution,
    reviews={"fr": revue_fr, "ar": revue_ar, "en": revue_en},
    assess=noter, retrieve=chercher, gate=porte_partagee,
    prompt_limit=2048, repeats=3, budget=plan["budget"],
    total_token_budget=plan["total_tokens"])
if report.decision == "proposed":
    receipt = m.save_checked(dossier_neuf, engine, report.trial, key=cle)
    assert m.restore_checked(dossier_neuf, engine, receipt, key=cle) == report.trial.proposed
```

Les sept adaptateurs sont exercés via des doubles de transport et de
relecture. Les notes et les compteurs synthétiques ne valident pas un
moteur réel ni la qualité religieuse sur trois langues. Le budget est une
borne pour une campagne, pas une limite universelle de facturation.

## MIZAN-03 — budget des révisions et abstention anticipée (candidat)

Le nouveau `ReviewBudget(total_tokens)` est opt-in. Le code existant sans
budget conserve ses diagnostics complets et ses règles de publication.
L'hôte fournit un adaptateur pour chaque callback externe configuré, en
conservant les signatures de résultat habituelles. Exemple d'interface :

```python
ledger = m.ReviewBudget(12000)
review["judge"] = ledger.wrap(
    "judge", max_input=2048, max_output=256,
    invoke=adapter_judge, observe=read_usage_judge,
)
# adapter_judge(ticket, request, passage) -> ClaimFinding
# read_usage_judge(ticket.request_id) -> ReviewUsage
# Enrôler de la même façon tous les autres callbacks de review.
result = m.respond_checked(directory, engine, receipt, question, key=key,
                           count_tokens=compter, invoke=appeler,
                           observe=lire_execution, review=review,
                           review_budget=ledger, enabled=True)
costs = ledger.costs()
```

Chaque réservation contient un identifiant aléatoire, un rôle et des plafonds
d'entrée/sortie. L'hôte doit appliquer ces plafonds au transport, interdire la
troncature silencieuse et inclure tous les appels/retries du callback dans le
relevé. Le relevé exact est `ReviewUsage(request_id, input_tokens, output_tokens)`,
avec compteurs entiers non négatifs distincts et dans les plafonds. Un relevé
manquant, invalide ou excessif est un veto même si le réviseur intercepte
l'erreur. Les appels incertains sont présentés séparément :
`uncertain_reserved` est une réservation prudente, pas une consommation
mesurée ni une garantie de borne réelle si le transport a violé le contrat.
Une erreur de comptage après invocation rend le registre inutilisable pour
la suite. Un refus statique avant le premier appel n'engage pas de tokens.
Les adaptateurs distincts évitent de masquer accidentellement un même callback
derrière des wrappers ; ils ne prouvent pas l'indépendance de leurs modèles.

Le registre est propre à un tour ou une campagne séquentielle. Pour
`calibrate_adaptive_checked(..., review_budget=ledger)`, utiliser un registre
neuf ; `AdaptiveReport.review_costs` fournit les compteurs agrégés séparés.
La règle qualité/tokens v4 et le reçu restent ceux du moteur principal.
Il ne s'agit pas d'un nouveau critère de sélection ou de qualification
multimoteur. Le coût des appels cachés, du retrieval, du scorer indépendant
et de la réparation autonome n'est pas couvert. Le chemin de réparation
avec ce budget est refusé avant génération ; le catalogue épinglé local
reste déterministe. Les adaptations des moteurs de révision restent à tester.

Le mode `economize_review=True` (activé automatiquement par la voie
avec registre) interrompt uniquement la première passe à un verdict
NON_VERIFIE ou la seconde à un verdict non CONFORME. Une correction
possible n'est pas court-circuitée. Les réponses autorisées passent
toujours tous les contrôles requis, y compris Guard et Minhaj.
Les listes de diagnostic des réponses suspendues peuvent être partielles ;
une contradiction non examinée ne peut plus être annoncée dans le repli.
Aucun profil n'est activé automatiquement et tout changement d'empreinte
exige une nouvelle calibration.

Voir `tests/test_mizan03.py` et `CHANTIER_NON_OFFICIEL/PREUVES/MIZAN-03`.

### MIZAN-04 (chantier)
Le reçu interne de `DisplayDecision` lie une révision propositionnelle
réussie aux octets de la question, de la réponse, à l'empreinte de
politique et aux exigences transitives. Il n'est généré qu'après la
révision complète et le contrôle de dérive. Mizan le vérifie si le signal
final Guard demande une revue. Une simple configuration affirmative
ne vaut pas achèvement. Le chemin de réparation préserve ce reçu.
La liste des fichiers ancrés au démarrage passe de 12 à 30 : recalibration
obligatoire après cette évolution. Le reçu n'atteste pas les fournisseurs
ni la vérité d'un modèle ; les réviseurs restent une frontière de confiance.
Voir `CHANTIER_NON_OFFICIEL/PREUVES/MIZAN-04`.

### MIZAN-05 (chantier)
`ReviewBudget.wrap("repair_proposer", ...)` enregistre le générateur de
candidats quand `respond(..., improvement_store=..., repair_proposer=...,
review_budget=...)` est explicitement utilisé. Tous les autres hooks
externes restent enrôlés dans le même registre. `propose` natif est
désactivé en réparation stricte. Aucun apprentissage sur erreur de
comptage ; le cache n'est pas mis en quarantaine pour une panne de
revalidation. La vérification locale avant révision d'un candidat ne
dispense jamais de la vérification stricte après examen. Le compteur
reste opt-in, séquentiel et ne peut pas observer les retries internes
d'un transport non coopératif. L'usage de vrais moteurs demeure à qualifier.
Voir `CHANTIER_NON_OFFICIEL/PREUVES/MIZAN-05`.

### MIZAN-06 (chantier)
`ReviewBudget(..., require_attempt_receipts=True)` exige les adaptateurs
`wrap_attempts` pour les hooks externes enrôlés. Un ticket par essai,
reçu indépendant avec identité/limites réellement appliquées/émissions
observées/tokens/état ; retry seulement après échec réessayable attesté.
Les dispatches confirmés sont séparés des tentatives et de la consommation
incertaine. Un adaptateur doit désactiver les reprises implicites. Un
reçu manquant/incohérent ou plus d'une émission rapportée bloque la suite.
Ce contrat ne peut pas détecter le trafic dissimulé au relevé et ne
couvre pas encore tous les appels du générateur principal.
`probe_generation_limit` est une sonde non publiable à un seul essai.
Elle exige une observation et un usage indépendants et ne vaut pas
autorisation d'activer un profil. Les essais réels sont toujours à faire.

### MIZAN-07 (chantier)
Opt-in : utiliser `checked_attempt_generator` avec un `ReviewBudget` et
les trois callbacks distincts `invoke/observe/observe_attempt`. Le callback
invoke reçoit (ticket, requête physique, rôle, paramètres) et renvoie
`AttemptReply`. La requête change d'ID physique à chaque retry ; un reçu
indépendant est obligatoire, y compris pour échec et annulation. Le reçu
doit inclure `applied_context_limit` du moteur ; le comptage du prompt et
des tokens générés doit correspondre au transport observé. Le budget peut
être partagé entre génération et révision en transmettant les deux options
`generation_budget` et `review_budget` à respond ou respond_checked.
La voie legacy reste compatible, sans garantie de comptabilisation intégrale.
Le profil vérifié ne s'active que sur demande explicite. Une annulation
confirmée avant émission vaut zéro ; l'usage non vérifié reste inconnu.
`reported_excess_dispatches` distingue les émissions excédentaires
rapportées sur un reçu invalide des dispatches confirmés. La réserve n'est
pas un plafond de l'usage réel d'un transport non contrôlé.
`multilingue.parity_check(..., include_states=True)` ajoute les états
blocked/review/clear sans changer le rapport binaire par défaut ; clear ne
signifie pas publication autorisée.
Voir `CHANTIER_NON_OFFICIEL/PREUVES/MIZAN-07`.

### AUTO-01 (chantier)
La boucle `improve_display` conserve sa borne dure de trois étapes ; le
plafond opérationnel choisi (1/2/3) limite aussi les nouvelles propositions
persistantes après réouverture tant que l'incident n'est pas résolu.
Un échec de callback est une tentative débitée. Les indices de cache
refusés au précontrôle sont révoqués sans lever une quarantaine existante.
`respond` contrôle l'intégrité locale et le `ProfileSelection` avant
comptage/génération, recontrôle la révision pendant le tour.
`EvolutionStore(..., measure_tokens=True)` ouvre une campagne distincte
par domaine HMAC. Un `Evaluation` de ce mode doit fournir une disposition
valide et un registre `ReviewBudget(...,require_attempt_receipts=True)`
frais et strict par cas/bras. `verified_usage()` agrège usage connu,
dispatches et nombre de propositions logiques en un instantané.
Le rejet technique ou une abstention portant du texte n'est pas une
bonne réponse. Sans gain sur le développement, la réserve est comptablement
consommée sans exécuter de nouvelles évaluations.
Voir PREUVES/AUTO-01/MODELE.md et BILAN.md. Aucun moteur réel qualifié.

### AUTO-02 — Budget de campagne
`CampaignLimits` optionnel pour evolve/monitor en mode tokens strict.
Le registre de campagne HMAC conserve les réservations, tokens connus,
tentatives, dispatches confirmés et réservations incertaines. Le meter
créé par la campagne est fourni à l'évaluateur et clôturé après une
mesure valide. Une campagne interrompue ne qualifie pas de nouveau profil.
Le verrou d'exécution couvre le callback hôte et les retries.
Délai et annulation coopératifs, pas de preuve de trafic caché.
Voir PREUVES/AUTO-02/MODELE.md. Aucun moteur réel qualifié.

### AUTO-03 — Réparation checked et pin externe
`respond_checked` accepte explicitement les stores de réparation et
d'évolution, le proposer et le pin externe attendu. Toute réparation
checked utilise le même ReviewBudget strict neuf pour génération,
révision et retries. Ce compteur est clôturé à l'issue du tour.
`checked_evolution_context` et `report_error_checked` isolent l'identité
du reçu checked ; pas de partage automatique de profil/cache avec respond.
Si un EvolutionStore est fourni, passation du `evolution_checkpoint`
indispensable ; l'hôte conserve le dernier pin de confiance séparément.
Aucun service monotone externe ni qualification réelle. Voir AUTO-03.

### AUTO-04 — Qualification checked non publiable
`checked_probe_evaluator` fournit à EvolutionStore un évaluateur à quatre
arguments sur Probe figé, avec le compteur strict de campagne. Le
builder fournit review, proposer et adjudicateur strict
`qualification_abstention` ; aucune génération initiale ni accès au gold,
même gate final que la publication, cache de réparation isolé et sans
persistance de texte. `early_reject=True` arrête un candidat développement
seulement pour sortie incorrecte ou perte d'une famille baseline correcte.
Les critères d'éligibilité et le contrôle complet de la réserve subsistent.
Pas de qualification réelle, pas d'activation.
