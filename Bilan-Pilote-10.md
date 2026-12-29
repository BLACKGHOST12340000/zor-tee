# Mizan · Pilote 10

**Décision** — Aucun nouveau réglage par défaut. La grille de température élargie améliore la confiance sur certaines reformulations mais dégrade le score sur le vocabulaire usuel. Les deux serveurs locaux ont refusé la connexion (etude10/detection.json). Aucun résultat ci-dessous ne provient d’un modèle de chat.

## Réserve commune aux 600 comparaisons CPU

Sur 225 structures synthétiques, 60 ont été exclues de tous les entraînements et sélections de ce pilote. Les 165 autres ont été réparties 100 fois entre entraînement (117) et sélection (48). Régression logistique et réseau neuronal, poids en flottant ou arrondis sur 8 ou 4 bits puis reconvertis en flottant. Le parseur identifie la source. Seule la relation numérique est prédite. Les choix ont été écrits dans mesures/choices.json avant les évaluations. La réserve est commune, donc ces comparaisons sont corrélées. Les structures ont pu apparaître dans les anciens pilotes.

Chaque configuration reçoit les mêmes 180 questions en français, anglais et arabe, puis les mêmes questions avec 15 expressions alternatives absentes de l’entraînement. Les deux séries ne sont pas indépendantes. Le score sur 100 vaut 100 moins 50 fois la somme des carrés des écarts entre probabilités et cible. Plus il est élevé, mieux c’est.

| Vocabulaire | Exactitude | Température 1 | Grille du pilote 09 | Grille élargie |
|---|---:|---:|---:|---:|
| Usuel | 78 937 / 108 000 | 82,198 | 82,393 | 82,254 |
| Alternatif | 31 308 / 108 000 | 52,175 | 58,639 | 58,746 |

La grille initiale contient 0,4, 0,7, 1, 1,4, 2 et 3. L’ajout de 4, 6, 9 et 12 change 100 choix, tous en régression logistique. Les 100 perdent en score sur la première série et gagnent sur la seconde. Aucun gain ne franchit à la fois un point et le seuil du test des signes unilatéral par famille de trois langues, corrigé à 0,05 / 1 200. Les 500 autres profils sont identiques. La transformation des probabilités conserve le classement et ne répare donc aucune erreur de classe. Ces températures de post-traitement ne sont pas des recommandations pour la génération de texte.

Sur les 36 000 décisions par niveau de précision et formulation, l’arrondi à 8 et 4 bits change respectivement 299 et 3 665 choix usuels, 432 et 5 298 choix sur vocabulaire alternatif, face aux poids flottants. Ces changements ne sont pas nécessairement des erreurs. Il ne s’agit pas d’une exécution native GGUF.

## Dérive et bruit

Deux passages préliminaires de 72 questions fixent le coût de référence. Au plus deux désaccords entraînent 4 passages frais, de 3 à 18 désaccords en entraînent 8 et au-delà 16. Le passage après modification reprend le même budget. La première moitié mesure pour chaque sortie sa différence de fréquence entre versions. La seconde teste si ces écarts se reproduisent sur de nouvelles réponses. On somme par groupe de trois traductions et par répétition appariée avant un test des signes unilatéral à 0,005. Les égalités sont exclues. Un autre test à 0,005 suit l’exactitude sur le premier passage. Les seuils valent pour une comparaison avant/après, sous hypothèses d’échangeabilité et d’indépendance des groupes et répétitions. Les seuils de budget sont heuristiques.

14 scénarios de 1 000 simulations chacun, graines 0 à 999 réutilisées. Chaque réponse binaire est inversée avec la probabilité de bruit indiquée. La modification inverse aussi la cible de certaines familles. Le budget accru explique une partie du gain, sans comparaison à coût constant.

| Bruit | Familles modifiées sur 24 | Alertes 09 | Alertes 10 |
|---|---:|---:|---:|
| 10 % | 5 | 362 | 784 |
| 30 % | 12 | 93 | 994 |
| 30 %, bruit partagé entre traductions | 12 | 15 | 848 |
| 40 % | 12 | 6 | 240 |
| 30 % | 0 | 3 | 2 |

Sur les quatre scénarios binaires sans changement (0, 10, 30 et 50 %), 12 alertes sur 4 000 contre 6 avant. À bruit nul, le contrôle conservateur décrit les différences constantes sans leur attribuer de probabilité statistique. Lire changed_tasks même si alert vaut false. Si les réponses sont toujours uniques, le test manque d’information. Une absence d’alerte ne prouve pas la stabilité.

**Répétitions corrélées** — 5 000 simulations supplémentaires sans dérive avec des blocs de 1, 2, 4, 8 et 16 copies identiques. Sur 1 000 essais par taille, le test brut produit 5, 22, 107, 175 puis 1 000 alertes. Le contrôle final en conserve 5, 0, 0, 0 et 0. Il suspend le test si deux passages complets consécutifs sont identiques. Ce contrôle ne couvre pas les dépendances partielles et peut aussi suspendre une comparaison valide. Les chiffres concernent le détecteur comportemental seul.

## Lancer sur les moteurs locaux

Depuis la racine extraite, Python 3.10+ sans dépendance pour le chat. Sous Windows remplacer python3 par py -3. Utiliser uniquement des serveurs locaux de confiance sans relais distant. Démarrer les serveurs et charger les instances LM Studio. Ports 11434 et 1234 modifiables par --ollama-port et --lmstudio-port. Variable MIZAN_LM_TOKEN facultative. Première commande de détection seule, seconde pour tous les modèles admissibles.

~~~sh
python3 -I -B -S etude10/local.py
python3 -I -B -S etude10/local.py --tous --sortie mesures-10
~~~

Jusqu’à 3 924 générations par modèle en série, sans reprise automatique. Maximum de 516 sondes initiales, 1 296 témoins, 1 008 sélections, 384 vérifications et 720 demandes en réserve. Aucun téléchargement ni activation permanente. Dossier neuf exigé. Pour la dérive seule, remplacer les identifiants par les noms exacts affichés dans choices.

~~~sh
python3 -I -B -S etude10/local.py --modele "ollama/NOM" --ancre-seule --sortie avant
python3 -I -B -S etude10/local.py --modele "ollama/NOUVEAU" --ancre-seule --precedent avant/ancre.json --sortie apres
~~~

- Conserver matériel, gabarit et paramètres identiques et refaire aussi un passage sans changement. Vérifier changed et comparable_settings dans derive.json. Plusieurs changements simultanés empêchent d’isoler la cause. Une référence 09 ne permet que l’ancien contraste.
- capacites.json sépare refus, acceptation et effet observable pour la longueur, la température, top_p et top_k. La sonde de température est limitée à 1. verification.json teste le profil retenu et, pour un profil combiné, retire chaque changement séparément en conservant les autres. L’ordre est aléatoire. Lectures à 12, 20 et 32 paires avec correction par nombre de lectures, de contrastes et de modèles. La diversité sur deux réponses peut manquer certains effets. native_verified reste vide en l’absence de preuve interne. Le statut unconfirmed bloque une recommandation insuffisamment étayée.
- Les 24 familles témoins, 48 de sélection et 120 de réserve sont disjointes dans chaque campagne de chat. Le finaliste est figé avant réserve. Les lectures à 40, 80 et 120 groupes permettent un arrêt sur erreur critique, gain suffisant ou impossibilité de franchir le seuil. Le seuil statistique est 0,01 divisé par trois et par le nombre de modèles. Les critères complémentaires du pilote 09 sont conservés. Comparer common40 dans comparaison.json sur les mêmes 120 questions. Les totaux adaptatifs peuvent différer. Les journaux contiennent des identifiants de modèles et de configuration à vérifier avant partage.

## Reproduire et vérifier

Les 18 tests ciblés incluent des doubles HTTP. Le vérificateur recalcule les choix et les verdicts depuis les journaux. Le dernier script réentraîne les modèles avec NumPy 2.3.5 et scikit-learn 1.8.0 dans l’environnement de référence. Utiliser un dossier neuf. Les résultats par scénario et les mesures de référence se trouvent sous etude10.

~~~sh
python3 -I -B -S etude10/verifier10.py
python3 -I -B -S etude10/stress.py reprise.json
python3 -I -B -S etude10/cache.py
python3 -I -B etude10/verrou.py reprise-cpu
~~~

Les colonnes de stress.txt indiquent scénario, alertes 09, alertes 10 brutes, alertes 10 après contrôle puis répartition des budgets. cache.txt indique taille du bloc, alertes brutes et alertes conservées.

Références de conception — [Ollama generate](https://docs.ollama.com/api/generate), [LM Studio chat](https://lmstudio.ai/docs/developer/rest/chat), [Guo et al., ICML 2017, calibration probabiliste](https://proceedings.mlr.press/v70/guo17a.html). Les chiffres expérimentaux proviennent exclusivement des scripts joints.
