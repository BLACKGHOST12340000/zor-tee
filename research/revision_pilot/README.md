# Pilote de recherche : révision factuelle ZOR-TEE

Banc public expérimental, sans entraînement, sans intégration automatique à un
LLM, sans écriture Hifz/Terrain ni publication de réponse. Le troisième bras
rejoue des retouches préparées manuellement à partir des sources ; il ne
détecte pas lui-même les erreurs. Certains brouillons contiennent
**volontairement des contresens**. Ne pas les utiliser comme réponses vraies,
ni comme corpus d'entraînement.

## Reproduire le banc

Depuis le dépôt téléchargé ou cloné, dans un environnement Python compatible
avec ZOR-TEE :

```sh
python -m pip install .
python research/revision_pilot/run.py > revision-results.json
```

Le résultat est un JSON d'observations et de durées locales, non un score
de certification. Le programme ne fait aucun appel modèle/Internet par lui-même
et n'écrit aucun fichier ; la redirection est volontaire.

Baseline sur 9e4799b : 14 cas (6 anciens, 8 nouveaux construits),
5 sorties du miroir, 9 cas sans sortie. Deux erreurs anciennes corrigées ;
un texte nouveau hors sujet. Le rejeu de six retouches préparées conserve
les six textes fidèles et signale deux cas non vérifiés. Deux répétitions
identiques hors durées. Ce n'est pas une preuve de généralisation.

## Mesures distinctes (candidat v3)

Le rapport indique séparément le résultat du Guard, la couverture générique
M10, les identifiants reconnus explicitement, les identifiants non résolus et
les mentions littérales de Bukhari/Muslim. Une mention littérale ne change
pas la décision de M10 et n'établit pas la fidélité.
Les références attendues provenant des annotations ne prouvent pas que le
brouillon les mentionne ; un identifiant absent ne signifie donc pas à lui
seul un bug de reconnaissance. Une référence reconnue ne prouve pas non plus
la fidélité de son contenu.

Les annotations du jeu sont distinguées de la vérification indépendante :
cette dernière reste `non_verifie`, et RAG `not_run`, car le banc ne dispose
ni d'un validateur indépendant ni d'un index fourni. Les réécritures restent
non vérifiées. Aucun état de production ni d'entraînement n'est accordé.
La sortie inclut les empreintes des fichiers et le réglage sémantique.

Pour ajouter un fichier de recherche local, déclaré `research_only: true` et
`training_ready: false` (même format que `fixtures.json`, identifiants distincts) :

```sh
python research/revision_pilot/run.py --additional-fixtures mes-cas.json > revision-results.json
```

## Évaluation avec un LLM réel

1. Utiliser seulement `questions.json` comme lot public de régression.
   Ne pas donner `fixtures.json` ni le résultat attendu au modèle testé.
   Recueillir les réponses originales du modèle ainsi que, si possible,
   ses réponses dans un mode de vérification volontairement activé par son
   opérateur. Respecter les politiques et les réglages du modèle hôte.
2. Conserver le modèle, la version du dépôt et les paramètres à l'identique
   entre les conditions. Ne pas enregistrer de données privées.
3. Après les générations, faire relire les sorties par des personnes distinctes
   qui comparent les affirmations aux passages exacts. Une citation correcte
   ne suffit pas ; vérifier narrateur, quantité, portée, attribution et sens.
   Signaler séparément preuve absente, contradiction et texte étayé.
4. Remplir `review_template.csv` (une ligne par comparaison) sans transmettre
   de secret ou de donnée personnelle. Les testeurs décident où partager
   volontairement leurs résultats. Aucun envoi automatique n'est prévu.

Le lot public sert à la régression, pas à une évaluation aveugle. Pour mesurer
la généralisation, préparer un lot nouveau indépendant des exemples publics et
des règles, le figer avant les générations et ne révéler les étiquettes qu'aux
relecteurs. Comparer erreurs initiales corrigées, erreurs nouvelles,
affirmations fidèles conservées, pertinence, abstentions et temps total.
Un passage non vérifié ne doit pas être déclaré faux uniquement faute de preuve.

Le test ne démontre pas le changement des poids d'un LLM, ne garantit aucune
vérité doctrinale universelle et ne modifie aucun réglage de production.
