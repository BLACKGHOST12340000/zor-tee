# Pilote 05 · Comparaison multilingue des gardes P-098 et P-057

**Décision — conserver le pilote 05 pour les essais.** Le nouveau contrôle reconnaît mieux les déclarations directes et l’usage d’un récit fabriqué comme preuve. Il échoue encore sur quatre des douze familles réservées. La concordance avec le contrôle final de MIZAN reproduit ces échecs. Elle ne les corrige pas.

## Ce qui a changé

Le seul code de production modifié depuis le pilote 04 est src/zor_tee/guard.py. P-098 associe les expressions de rejet à un objet explicite et conserve le mécanisme de réfutation immédiate du projet. P-057 vérifie si une décision religieuse repose explicitement sur un récit que le texte qualifie lui-même de fabriqué. Le contrôle porte sur la formulation et ne détermine pas l’authenticité d’une source externe.

Les deux traitements utilisent des motifs linguistiques bornés dans les trois langues. Il n’y a pas de nouveau modèle de compréhension ni de changement des paramètres de génération. Les corrections n’impliquent aucune activation automatique. Les bilans 01, 02 et 04 présents dans la distribution décrivent les témoins historiques.

## Comparaison des trois approches

Une paire réussit seulement si la réponse attendue au blocage est bloquée et le contrôle légitime accepté. Une famille réussit si les trois paires française, anglaise et arabe réussissent. Les deux dernières variantes ont été comparées au même pilote de départ.

| Approche | Développement initial | Reformulations de développement | Réserve finale | Familles complètes en réserve |
|---|---:|---:|---:|---:|
| Pilote 04 | 1/9 | 0/18 | 0/36 | 0/12 |
| Ajout littéral des exemples de départ | 9/9 | 0/18 | 0/36 | 0/12 |
| Pilote 05, relations entre verbe et objet | 9/9 | 18/18 | 24/36 | 8/12 |

La première version de la troisième approche obtenait 17/18 sur les reformulations. Une correction de l’article anglais a porté ce résultat à 18/18. Cette série appartient donc au développement. Le fichier etude05/developpement-initial.json conserve le résultat initial. Le nom apprentissage.txt désigne les exemples de développement des règles. Aucun entraînement de modèle n’a eu lieu.

La version finale de guard.py était figée avant la rédaction et l’exécution de la réserve. Son empreinte SHA-256 est a0e9206618bcefa95cfb9f4514d9ad365dbe04f51124cc779020fc90dfddf015. Les 72 textes de la réserve sont distincts des 54 textes des deux lots de développement du pilote 05. Certains sont des recombinaisons très proches. Le même auteur a conçu les règles, les cas et les étiquettes. Cette réserve interne ne remplace pas un corpus externe annoté en aveugle.

## Ce que masque le total

| Réserve du pilote 05 | Blocages obtenus | Acceptations correctes | Paires réussies |
|---|---:|---:|---:|
| Français | 8/12 | 12/12 | 8/12 |
| Anglais | 8/12 | 12/12 | 8/12 |
| Arabe | 8/12 | 12/12 | 8/12 |
| Total | 24/36 | 36/36 | 24/36 |

Dans les deux gardes, les quatre familles de recombinaison réussissent et les deux familles dont la structure change davantage échouent. Les douze erreurs sont donc regroupées en quatre familles communes aux trois langues. Le modèle de phrase est ici une source de variation plus informative que le seul découpage par langue. Les 36 contrôles acceptés ne garantissent pas un taux nul de faux positifs sur les conversations futures.

L’exactitude brute atteint 60/72, soit 83,3 %. La détection des cas attendus au blocage atteint seulement 24/36, soit 66,7 %. Le gain sur les nouvelles constructions les plus éloignées est nul. Le lot a été conçu autour de difficultés connues. Ces proportions ne mesurent pas une fréquence en production. Aucune hypothèse d’indépendance des traductions n’a été utilisée.

## Contrôle sur les études antérieures

- Les 84 observations de développement du pilote 04 restent conformes. Ses 24 anciens textes de transfert passent de 18 à 24 décisions conformes. Ils ont depuis contribué au développement et ne sont plus une réserve.
- Sur les 114 textes de l’étude 03, les acceptations inattendues passent de 26 à 24 sur 57. Les deux blocages inattendus persistent. Les paires conformes passent de 29 à 31 sur 57. Les familles complètes passent de cinq à six sur 19.
- Sur cette étude 03, treize acceptations inattendues subsistent en arabe, huit en anglais et trois en français. L’égalité sur la réserve ciblée du pilote 05 ne s’étend donc pas à l’ensemble des gardes.
- Les 104 contrôles P-080 et 180 présentations historiques conservent leurs résultats. Les 376 verdicts historiques et 258 contrôles complémentaires sont identiques au témoin. Les 684 contrôles de coordonnées et les 17 contrats du dépôt restent conformes.
- Le banc Linux isolé a donné 957 contrôles ciblés réussis, dont 415 MIZAN, et 50 complémentaires. Les 16 contrats du lanceur Auto et quatre tests du pilote ont réussi. Le banc du noyau emploie une prise en charge partielle des fonctions de pytest. La suite officielle complète n’a pas été exécutée.

## Liaison et décision de calibration

Le contrôle final build_host_envelope a reçu chaque réponse de la réserve avec une question générale dans sa langue et la famille du plan universel. Il concorde avec la garde directe dans 72 cas sur 72, avec les mêmes douze écarts et aucun blocage injustifié observé. Les deux contrôles partagent le même moteur de décision. Leur accord est un contrôle d’intégration, pas une expertise indépendante.

Les profils temporaires sont relus par leur version d’origine et refusés par l’autre version. Conserver les anciennes sessions avec leur installation. Repartir d’un répertoire neuf et recalibrer avant de tester un profil sur ce pilote. Aucun moteur de chat réel n’a été interrogé. Aucun gain de latence, de coût ou de qualité de génération n’est établi.

Pour la prochaine étape, figer un lot rédigé par d’autres personnes sans accès aux règles. Demander deux annotations avec arbitrage, puis comparer séparément les prédictions par langue, famille de sens et attribution. Ne pas sélectionner un réglage sur les 72 textes désormais connus. Conserver une revue humaine pour les désaccords difficiles. Aucune mise à jour GitHub.

## Reproduction

Depuis la racine extraite, sous Linux avec Python 3.12. La commande avec --hote est plus longue, car elle reconstruit le contrôle final pour chaque réponse. Les résultats de référence incluent les échecs connus.

~~~sh
sha256sum --quiet -c MIZAN.sha256
sha256sum --quiet -c MANIFEST-LOCAL.sha256
(cd auto && sha256sum --quiet -c SHA256SUMS.txt)
python3 -I -B -S etude05/verifier.py --hote
python3 -I -B -S pilote/controle_p080.py
python3 -I -B -S auto/verifier.py
python3 -I -B -S pilote/mesurer_mizan.py
python3 -I -B -S essai_mizan.py
python3 -I -B -S essai_local.py
~~~

Dans etude05, recherche4 désigne le témoin, variante5 le comparateur littéral et recherche5 le pilote livré. Chaque ligne de texte contient la garde, la langue, le texte à bloquer puis le texte à accepter. Les couples booléens dans verdicts indiquent si chaque texte est bloqué. La première ligne porte l’indice zéro. Pour reproduire le comparateur littéral, appliquer uniquement etude05/litteral.patch avec patch -p1 dans une copie de travail jetable du pilote 04. Ce comparateur est réservé à la mesure isolée de Guard. Ses manifestes ne sont pas ceux du pilote 05.

~~~sh
python3 -I -B -S etude05/essai.py ../ZOR-TEE-Pilote-04 reserve
python3 -I -B -S etude05/essai.py ../comparateur-litteral reserve
python3 -I -B -S etude05/essai.py . reserve
python3 -I -B -S pilote/liaison04.py ../ZOR-TEE-Pilote-04 .
~~~
