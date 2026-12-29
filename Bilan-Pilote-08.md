# Pilote 08 · Paramètres effectifs, budget adaptatif et dérive

**Décision — ne promouvoir aucun réglage universel.** Deux classifieurs CPU entraînés ici ont été évalués sous trois précisions de poids. Le lanceur de chat est fourni et testé sur des doubles HTTP. Ollama et LM Studio ont refusé la connexion locale lors de la détection. Aucune inférence de modèle de chat réel n’est comptabilisée.

Le [guide local](etude08/DEMARRER.md) donne les commandes de détection, de comparaison et de reprise des mesures après changement. Aucun changement de src ou auto depuis le pilote 07. Aucun envoi sur GitHub ni installation permanente.

## 1. Nature des essais

Les modèles spécialisés sont une régression logistique et un perceptron à une couche cachée de 48 neurones exécutés par scikit-learn sur CPU. Ils doivent classer une proposition numérique comme certaine, impossible ou indéterminée. Le programme extrait le sujet, sa fiche et la différence des nombres. Les modèles apprennent la relation, avec une assistance structurelle importante. Il n’y a ni dialogue ouvert ni vérification religieuse dans cet essai.

Le plan principal, de graine 81703, répartit sans chevauchement les 225 triplets formés par cinq opérateurs de fiche, cinq opérateurs de proposition et neuf différences entières. 57 triplets servent à l’entraînement, 48 à la sélection et 120 à la réserve. Chaque triplet possède trois traductions qui restent ensemble. Les plages numériques diffèrent. Le choix du candidat est écrit avant l’ouverture de la réserve. Une contre-épreuve reformule les 120 mêmes triplets et ne compte pas comme une seconde réserve indépendante.

Six températures sont comparées en sélection, puis uniquement le témoin et le finaliste en réserve et en reformulation. Les 13 824 évaluations individuelles correspondent à six configurations × (144 × 6 + 360 × 2 + 360 × 2). Les journaux incluent les probabilités, la classe prévue et le temps de prédiction et de transformation. Les temps ne couvrent pas la préparation du texte. Ils ne mesurent pas la vitesse d’un LLM.

## 2. Modèle et quantification

Les matrices de poids ont été arrondies sur une grille symétrique par tenseur puis reconverties en flottants pour l’inférence. Les biais restent en pleine précision. Ce traitement mesure l’effet de la perte de précision des poids. Aucun noyau matériel INT4 ou INT8 et aucune quantification GGUF n’ont été testés. Les empreintes identifient les tenseurs obtenus. Les changements de classe sont comptés face au même classifieur en 64 bits, sur les mêmes 360 questions.

| Modèle | Exactitude standard | Classes changées | Exactitude après reformulation | Classes changées après reformulation |
|---|---:|---:|---:|---:|
| Logistique 64 | 44,17 % | — | 31,39 % | — |
| Logistique 8 | 43,89 % | 3 | 33,61 % | 18 |
| Logistique 4 | 42,50 % | 30 | 33,06 % | 71 |
| Réseau 64 | 61,94 % | — | 30,28 % | — |
| Réseau 8 | 61,94 % | 0 | 30,56 % | 1 |
| Réseau 4 | 60,56 % | 11 | 30,83 % | 14 |

Le remplacement du classifieur logistique par le réseau en pleine précision change 95 décisions sur 360. Il s’agit d’un changement d’architecture, pas d’une mise à jour isolée du logiciel d’inférence. La quantification 8 bits du réseau donne zéro changement de classe sur le lot standard mais une distance moyenne de variation totale de 0,00202 entre les probabilités. Un contrôle limité au texte final manquerait cette dérive. La baisse de 61,94 % à 30,28 % du réseau en pleine précision lors des reformulations est plus importante que la baisse liée aux seuls poids 4 bits. La priorité est de valider la compréhension des formulations indépendamment de la précision des poids.

## 3. Paramètres réellement observés

Sur CPU, le programme applique directement la température aux probabilités et compare les distributions. Sur les 8 640 prédictions avec une température différente de 1, la distribution change à chaque fois. La classe la plus probable reste la même dans les comparaisons de réserve. Une transformation monotone des probabilités ne modifie pas leur classement. Le score utilisé est 100 moins 50 fois la somme des écarts quadratiques à la classe cible. Il peut augmenter sans gain d’exactitude. Pour le réseau 64, le score passe de 66,61 à 71,91 en réserve alors que seules 46 des 120 familles progressent.

Une expérience séparée réutilise 2 160 vecteurs de probabilités. Pour chaque réglage, elle effectue 32 tirages appariés par vecteur, avec les mêmes nombres aléatoires. Le paramètre top_k conserve les classes les mieux classées. Le paramètre top_p limite la masse cumulée après tri. Ces expériences à trois classes ne simulent pas la génération d’une phrase entière.

| Intervention isolée | Distributions changées sur 2 160 | Tirages différents sur 69 120 |
|---|---:|---:|
| Témoin inchangé | 0 | 0 |
| Température 0,7 | 2 160 | 3 805 |
| top_k = 1 | 2 160 | 12 244 |
| top_k = 2 | 2 160 | 2 359 |
| top_p = 0,9 | 1 975 | 1 754 |

Ces tirages sont des calculs sur des prédictions existantes. Ils ne s’ajoutent pas au compteur des inférences. Une option appliquée peut être sans effet observable sur un exemple donné.

## 4. Adaptation du budget

La campagne de sensibilité renouvelle les partitions pour les graines 83000 à 83059. Elle réentraîne deux modèles par partition, puis compare les trois précisions de chacun. Elle calcule les probabilités par lots et réutilise les prédictions pour comparer les températures. Les 360 comparaisons couvrent les mêmes 225 structures redistribuées. Elles ne constituent pas 360 corpus indépendants.

| Nombre de groupes de réserve utilisés | Comparaisons |
|---|---:|
| 0, gain de sélection inférieur à un point | 27 |
| 40 | 5 |
| 80 | 134 |
| 120 | 194 |

34 200 groupes consommés sur un plafond de 43 200, soit 20,83 % de moins. En excluant les 27 cas non sélectionnés, la réduction est de 14,41 % par rapport aux 39 960 groupes des candidats retenus. Ce gain concerne le volume de réserve, sans promesse de gain équivalent de temps total.

Chaque lecture utilise un test des signes unilatéral sur la moyenne des trois écarts de score du groupe. Les égalités sont exclues. Un signal exige au moins un point de gain moyen et p ≤ 0,05/18 pour les six configurations et les trois lectures par partition. Si même un gain dans tous les groupes restants ne suffit plus, la comparaison s’arrête. Le plan principal a volontairement mesuré toute la réserve pour disposer d’un témoin complet. La campagne de sensibilité utilise les arrêts adaptatifs.

Résultats : 27 exclusions en sélection, 127 arrêts pour impossibilité statistique, 187 résultats incertains au plafond et 19 signaux favorables dans les partitions. Tous les signaux concernent la régression logistique. Le plus petit p observé parmi eux est 0,0001652. Aucun ne franchit le seuil conservateur de 0,05 / (60 × 6 × 3), soit environ 0,0000463. Ce contrôle supplémentaire est une analyse de sensibilité. Le partage de modèles, de lexique et de structures impose de rester prudent sur les hypothèses du test. L’absence de confirmation ne démontre pas l’absence d’effet.

## 5. Ollama et LM Studio

La commande locale interroge uniquement la boucle locale. Elle distingue une requête acceptée, un effet détecté, un résultat non concluant et une valeur interne effectivement attestée. Les sondes comparent deux plafonds de sortie et la diversité des réponses à deux valeurs de température, top_p et top_k. Chaque intervention utilise 16 paires de conditions et deux réponses par condition. L’ordre alterne. Un effet peut refléter du bruit ou un comportement du serveur. Aucun champ de réponse générique n’est assimilé à une preuve d’application de toutes les options. native_verified reste vide en l’absence de télémétrie interne.

Le lanceur vérifie l’identité avant et entre les lots. Il enregistre la version Ollama, les identifiants disponibles et la quantification lorsqu’elle est fournie. La version logicielle de LM Studio n’est pas présumée à partir du nom de l’instance. Les 72 questions fixes de contrôle servent à comparer les sorties et l’exactitude par groupe entre deux campagnes. Les options de référence et les métadonnées sont comparées séparément. Les empreintes des réponses ne permettent pas d’attribuer seules une différence à la quantification. Il faut répéter à configuration constante pour estimer la variabilité propre au moteur.

La comparaison de chat porte sur l’exactitude du format et de la réponse, non sur le score probabiliste CPU. Elle compare les réglages acceptés avec des questions de sélection distinctes de la réserve. Le signal exige au moins deux points d’exactitude supplémentaires, un test des signes au seuil 0,01 divisé par trois lectures et par le nombre de moteurs de la campagne, au moins 90 % d’exactitude, aucune baisse observée par langue ou type de formulation, et une augmentation maximale de 25 % des ressources contrôlées. Les erreurs critiques arrêtent l’essai. Un signal conduit à une revue humaine. Le banc ne modifie pas la configuration du serveur.

Documentation consultée : [Ollama generate](https://docs.ollama.com/api/generate), [Ollama modèles chargés](https://docs.ollama.com/api/ps), [LM Studio chat](https://lmstudio.ai/docs/developer/rest/chat), [LM Studio modèles](https://lmstudio.ai/docs/developer/rest/list).

## 6. Reproduction

Le dossier etude08/preuves contient les mesures brutes de la campagne principale, les plans, les décisions par partition, l’audit et les résultats du décodeur. Le vérificateur de base ne requiert aucune installation supplémentaire sous Python 3.12. Il ouvre des serveurs HTTP temporaires sur la boucle locale. Le second contrôle recalcule les entraînements sur CPU. L’égalité numérique stricte hors durée est vérifiée dans l’environnement de référence, NumPy 2.3.5 et scikit-learn 1.8.0. Les bibliothèques numériques et le matériel peuvent influer sur les arrondis.

~~~sh
sha256sum --quiet -c MIZAN.sha256
sha256sum --quiet -c MANIFEST-LOCAL.sha256
(cd auto && sha256sum --quiet -c SHA256SUMS.txt)
python3 -I -B -S etude08/verifier08.py
python3 -I -B etude08/verifier08.py --cpu
~~~

Les neuf tests de l’étude 08 incluent les doubles des deux serveurs, la détection de dérive, les lectures et la séparation des partitions. Le premier essai avait supposé à tort qu’une égalité prolongée imposait un arrêt anticipé. Cette attente a été corrigée car des victoires ultérieures peuvent encore départager les profils. Les 16 contrats Auto et les 13 contrôles du pilote 07 ont été rejoués, ainsi que les vérificateurs standard des études 05 et 06. La suite intégrale pytest n’a pas été exécutée.
