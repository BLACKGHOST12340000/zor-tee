# Mizan · Pilote 09

**Décision** — Conserver les réglages actuels. Évaluer la normalisation comme candidate. La température change la confiance du classificateur sans améliorer son classement. Aucun moteur de chat n’a été mesuré ici. Les tentatives sur les deux ports ont échoué, voir etude09/detection.json. Les doubles HTTP testent le lanceur uniquement.

## Exécuter sur Ollama et LM Studio

Depuis le dossier extrait, démarrer les serveurs locaux de confiance, sans relais distant. Charger les instances LM Studio et utiliser les modèles déjà installés d’Ollama. Python 3.10+ suffit. Sous Windows remplacer python3 par py -3. Détection seule, puis comparaison complète dans un nouveau dossier.

~~~sh
python3 -I -B -S etude09/local.py
python3 -I -B -S etude09/local.py --tous --sortie mesures-09
~~~

Ports par défaut 11434 et 1234 sur 127.0.0.1. Options --ollama-port et --lmstudio-port. Si nécessaire fournir MIZAN_LM_TOKEN dans l’environnement. Aucun téléchargement ni réglage permanent. Prévoir jusqu’à **2 516 générations par modèle** en série, sans reprise automatique. Ce maximum inclut 4 contrôles, 512 sondes, 144 témoins, 1 008 sélections, 128 vérifications du finaliste et 720 demandes en réserve. Les erreurs interrompent le modèle concerné. Ne tirer aucune conclusion d’un dossier incomplet.

Pour mesurer une modification, remplacer les noms par les identifiants de choices et conserver le même matériel et gabarit. Faire aussi un passage sans modification pour estimer la variation normale.

~~~sh
python3 -I -B -S etude09/local.py --modele "ollama/NOM" --sortie avant
python3 -I -B -S etude09/local.py --modele "ollama/NOUVEAU" --precedent avant/ancre.json --sortie apres
~~~

### Interpréter les mesures

- capacites.json sépare acceptation de la requête, rejet et effet observable. La limite est testée via le nombre de jetons, les autres axes via la diversité de deux réponses. Ordre aléatoire, 12, 20 ou 32 paires, seuil de 1 % divisé par 4 axes, 3 lectures et le nombre de modèles. Une absence de différence peut provenir d’un plafond, du cache ou d’une faible sensibilité.
- plan.json fixe les profils et le partage. Le profil canonical remplace uniquement 15 expressions connues sur les fiches structurées. Le profil joint demande une température de 0,5 et top_p de 0,65. Les autres candidats changent une seule option. choix.json fige le meilleur candidat sans erreur critique sur 48 groupes, selon l’exactitude puis la latence médiane.
- verification.json répète le contraste aux valeurs exactes du finaliste face à la référence. Un test directionnel de diversité peut manquer un effet inverse ou une interaction. Un effet conjoint ne prouve pas l’application de chaque paramètre. Les valeurs internes non attestées restent dans une liste native_verified vide. Un changement local du texte est distingué des options du moteur.
- comparaison.json fournit common40 pour comparer les finalistes admissibles sur les **mêmes 120 questions**. Comparer les écarts à leur référence. Les résultats reserve peuvent porter sur des tailles différentes. Les 24 structures témoins fixes, les 48 de sélection et les 120 de réserve sont disjointes au sein du lancement. Cette séparation corrige un chevauchement possible du pilote 08. Les trois traductions restent groupées. Les exécutions successives peuvent réutiliser les mêmes structures.
- Sur la réserve, lectures à 40, 80 et 120 groupes, test des signes unilatéral au seuil de 1 % divisé par trois et par le nombre de modèles. Arrêt si erreur critique, signal avec gain moyen d’au moins deux points ou impossibilité de franchir le seuil même avec toutes les victoires restantes. Une égalité persistante reste incertaine. Le statut review exige 90 % d’exactitude, aucune baisse par langue ou type de formulation, et au plus 25 % de hausse de la latence p95, du temps et des jetons par bonne réponse. unconfirmed indique une preuve comportementale insuffisante malgré les autres critères. Aucune activation automatique. Les jetons ne mesurent pas une facture.
- derive.json distingue métadonnées, paramètres, écart d’exactitude et changement des sorties à exactitude constante ou variable. Deux passages de 72 questions par version. Pour chaque famille, le test compare les désaccords entre versions aux désaccords internes et énumère par convolution les trois appariements possibles des quatre réponses. Hypothèses d’échangeabilité sous stabilité et d’indépendance entre familles. Seuil de 0,5 % par test de qualité et de comportement pour une comparaison avant/après. Une ancienne ancre sans répétition ne permet pas le second test. Changer plusieurs facteurs empêche l’attribution causale. Si les métadonnées sont incomplètes, la version exacte du moteur peut rester inconnue.
- Les journaux gardent les empreintes des questions initiales et envoyées, les empreintes des sorties, les métriques et les identifiants de modèles. Examiner les métadonnées avant partage.

## Expérience CPU

100 partitions de 225 structures synthétiques, graines 91000 à 91099. Chaque partition contient 57 familles d’entraînement, 48 de sélection et 120 de réserve, chacune en français, anglais et arabe. Les mêmes structures reviennent d’une partition à l’autre. Les 600 comparaisons ne sont donc pas 600 réplications indépendantes. Deux modèles entraînés par partition, régression logistique et réseau neuronal. Poids flottants ou arrondis symétriquement sur 8 ou 4 bits puis reconvertis en flottant, biais inchangés. Aucun calcul natif GGUF. Le parseur résout la référence, les modèles prédisent la relation numérique.

La sélection choisit la température parmi 1, 0,4, 0,7, 1,4, 2 et 3 sur texte normalisé. La référence reçoit la reformulation brute à température 1. Le score vaut 100 moins 50 fois la somme des erreurs quadratiques des trois probabilités. Un gain de sélection inférieur à un point exclut le candidat. Les 600 ont été admis. Le maximum de grille a été choisi 509 fois, ce qui ne prouve aucun optimum à 3.

**478 signaux et 122 résultats incertains** au seuil nominal 0,05 / 1 800 avec gain moyen d’au moins un point. Le test porte sur les signes des différences par famille hors égalités, pas sur la moyenne. L’interprétation du seuil suppose des signes indépendants et équilibrés sous l’hypothèse nulle. Ce corpus fini ne garantit pas ces hypothèses. 186 arrêts à 40 groupes, 167 à 80 et 247 à 120. Au total 50 440 groupes sur 72 000, soit 29,94 % économisés sur la réserve adaptative uniquement. La vérification à budget fixe ajoute du calcul.

### Contrôle des effets séparés

Nouveau calcul sur les 40 premiers groupes de réserve de chaque comparaison, avec contrôle des empreintes des poids, du choix de température et du premier écart de score. Ce contrôle réutilise la réserve et ne constitue pas une confirmation externe.

| Variante | Score moyen sur 100 | Décisions correctes sur 72 000 | Exactitude |
|---|---:|---:|---:|
| Brute | 52,24 | 21 501 | 29,86 % |
| Température seule | 61,71 | 21 501 | 29,86 % |
| Normalisation seule | 64,66 | 37 730 | 52,40 % |
| Ensemble | 70,44 | 37 730 | 52,40 % |

La normalisation réduit l’exactitude dans 29 comparaisons et la laisse inchangée dans 4. La pire baisse atteint 14 réponses sur 120. Le dictionnaire rétablit exactement la formulation d’entraînement. Cette expérience ne démontre aucune généralisation à des synonymes inconnus. La température positive conserve mathématiquement la classe dominante dans ce calcul, contrairement à un tirage aléatoire de jetons.

Sur les 14 400 décisions de sélection normalisées par architecture et niveau, le passage de 64 à 8 puis à 4 bits change respectivement 104 et 1 296 décisions pour la régression, 16 et 441 pour le réseau, chaque niveau étant comparé à 64 bits. Ce sont des changements, pas nécessairement des erreurs.

## Limites du détecteur

10 000 scénarios simulés, sorties binaires inversées indépendamment avec probabilité fixe. Sous stabilité, 6 alertes sur 4 000 scénarios répartis entre quatre niveaux de bruit. Sans bruit, une modification de quatre familles sur 24 échappe au seuil, cinq sont détectées dans tous les cas. Avec 10 % de bruit et 12 familles modifiées, 1 000 détections sur 1 000. Avec 30 % de bruit et 12 familles modifiées, seulement 93 sur 1 000. Même un changement des 24 familles ne donne alors que 502 détections. Ne pas conclure à la stabilité sur la seule absence d’alerte. Ces fréquences ne décrivent pas les moteurs de chat.

## Reproduction

Depuis la racine extraite, les deux derniers scripts exigent NumPy 2.3.5 et scikit-learn 1.8.0 dans l’environnement de référence. Les empreintes des poids peuvent varier selon les bibliothèques numériques. Les scripts écrivent leurs résultats dans les chemins indiqués. Comparer avec les fichiers de même nature sous etude09. Les détails par groupe sont dans essais.json, les quatre variantes à budget fixe dans ablation.json et les scénarios dans bruit.txt.

~~~sh
python3 -I -B -S etude09/tests.py
python3 -I -B -S etude09/bruit.py
python3 -I -B etude09/campagne.py nouvelle-campagne.json
python3 -I -B etude09/ablation.py nouveau-controle.json
~~~

Les 13 tests ciblés couvrent notamment les deux serveurs simulés, les partitions, la transformation, les changements d’identité et les règles d’arrêt. Le noyau et les anciens pilotes sont conservés. Le rapport du pilote 08 décrit l’expérience antérieure.
