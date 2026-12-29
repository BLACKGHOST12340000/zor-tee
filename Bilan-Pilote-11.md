# Mizan · Pilote 11 sans serveur

**Décision** — Conserver cette version comme banc de recherche. Aucun réglage permanent, aucune publication. Les deux serveurs de chat locaux ont refusé la connexion. Le modèle intégré est un classificateur probabiliste de fiches numériques avec réponse courte, sans poids de modèle de langage généraliste. Les résultats ne valident pas Ollama ou LM Studio.

## Démarrage

Avec Python 3.10 ou plus récent, lancer le fichier autonome depuis son dossier. Sous Windows, remplacer python3 par py -3. Aucun serveur, téléchargement, paquet externe ou compte requis. Pour répéter, choisir un nom de sortie neuf.

~~~sh
python3 -I -B -S Mizan-Sans-Hote-11.pyz mesures-11.json
~~~

La même commande fonctionne depuis la racine du ZIP après extraction. Elle reproduit les 1 500 essais spécialisés, sans relancer les simulations de conception. Les fichiers sources figurent dans etude11. La sortie JSON a été comparée octet par octet à celle du script sans_hote.py.

## Modèle intégré

Les 225 structures sont réparties en 117 pour apprendre les fréquences, 24 pour choisir le réglage, 24 témoins de dérive et 60 de réserve en trois langues. Le parseur associe le sujet à sa fiche. Le classificateur additionne des logarithmes de fréquences lissées pour trois relations possibles et échantillonne une réponse telle que Y:A. Les tirages réutilisent des probabilités calculées en amont. Les 300 répétitions par profil évaluent le bruit de décodage du même modèle, sans réentraînement et sans nouveaux corpus.

| Profil comparé à la référence | Alertes 10 sur 300 | Alertes 11 sur 300 | Interprétation |
|---|---:|---:|---|
| Référence inchangée | 0 | 0 | Contrôle négatif |
| Température 3 au lieu de 1 | 286 | 298 | Changement marqué |
| top_p à 0,7 | 298 | 300 | Changement marqué |
| top_k à 1 | 0 | 0 | 300 abstentions du pilote 11 sur réponses déterministes |
| Arrondi des scores sur 4 bits | 0 | 1 | Très faible sensibilité |

Le champ effects compare directement les probabilités des 72 questions témoins. Chacun des quatre changements a modifié les 72 distributions. Le test par sorties seules peut manquer ces changements. L’arrondi concerne les scores avant échantillonnage, pas les poids GGUF. Le profil top_p à 0,7 choisi sur la sélection atteint **54,74 %** de probabilité moyenne de réponse correcte sur les 180 questions réservées contre **51,28 %** pour la référence. Ce calcul somme les probabilités du bon choix. Il ne prouve aucun gain universel.

## Validation finale sur bruit synthétique

22 scénarios de 2 000 essais, graines 949200 à 949221 distinctes de la mise au point. Le bruit inverse une réponse binaire avec une probabilité fixée. La dérive inverse la cible de certaines familles. Pour chaque essai, le pilote 10 utilise le début des mêmes séries que le pilote 11. Les nombres concernent le détecteur comportemental seul.

| Bruit indépendant | Familles modifiées sur 24 | Alertes 10 | Alertes 11 |
|---|---:|---:|---:|
| 30 % | 12 | 1 987 | 1 998 |
| 40 % | 12 | 433 | 1 888 |
| 40 % | 4 | 51 | 282 |
| 45 % | 12 | 36 | 554 |
| 48 % | 12 | 4 | 12 |

Sur les sept scénarios sans dérive à bruit indépendant de 10 à 50 %, les fausses alertes passent de **55 à 20 sur 14 000**. À 50 %, inverser la cible ne modifie plus la distribution observable. À 48 %, seulement 0,6 % des dérives sont signalées. Avec bruit commun aux trois traductions à 40 %, les fausses alertes augmentent légèrement de 5 à 6 sur 2 000 et les détections passent de 166 à 1 495 sur 2 000.

Quand chaque réponse a 65 % de chances de reprendre la précédente, le pilote 10 émet 1 622 fausses alertes sur 2 000. Le pilote 11 suspend les 2 000 verdicts et suspend également les 2 000 comparaisons avec dérive. Cela évite de conclure sur des données dépendantes mais ne mesure pas le changement. À 25 % de reprise, 1 984 contrôles sur 2 000 sont suspendus et deux fausses alertes subsistent. Les réponses uniques et les répétitions déterministes peuvent également rendre l’essai non concluant.

## Coût et choix de méthode

Deux passages préliminaires sur 72 questions fixent le budget. Les nombres de désaccords 0–2, 3–18, 19–24, 25–29 et 30–72 conduisent respectivement à 4, 8, 16, 32 et 96 passages supplémentaires par version. La première moitié apprend le sens des écarts de fréquence. La seconde fournit les signes des différences par famille et passage, en regroupant les traductions. Le seuil unilatéral est de 0,5 % jusqu’à 16 passages et 0,1 % au-delà. Les signes doivent être indépendants et équilibrés sous stabilité. Le contrôle temporel suspend le verdict si le désaccord entre passages voisins est inférieur à 83 % du désaccord à mi-distance et que l’écart dépasse quatre points. Ce contrôle heuristique ne garantit pas l’indépendance.

À 40 % de bruit avec 12 familles modifiées, 1 755 essais sur 2 000 utilisent 96 passages contre un plafond précédent de 16. À l’ancien budget, les deux détecteurs produisent 433 alertes. Le gain vient donc principalement des répétitions. Une variante intermédiaire avec permutation par famille a été écartée. Sur la série exploratoire distincte, à budget égal et à 45 % de bruit, elle détectait 318 cas sur 2 000 contre 561 avec le test des signes prolongé et le seuil strict. La série finale n’a pas servi à ce choix.

## Vérification et fichiers

- final.json et final.txt contiennent les résultats finaux. baseline désigne le pilote 10, same_budget le pilote 11 plafonné au budget historique et candidate le pilote 11 complet. blocked suit les suspensions temporelles et les doublons des grands budgets. Les comptes d’alertes ont tous les essais au dénominateur.
- validation.json, cout.txt et premier.json décrivent la comparaison intermédiaire. Les fichiers dev et dev2 documentent la mise au point. horsligne.json décrit le modèle intégré. Les fichiers SHA256 permettent de contrôler l’intégrité du lot.
- Les 22 tests ciblés incluent des doubles HTTP et la vérification des calculs de probabilité. Le banc de simulations utilise NumPy 2.3.5. Le lanceur autonome et les tests n’en ont pas besoin.

~~~sh
python3 -I -B -S etude11/tests.py
python3 -I -B etude11/final.py 949200 2000 nouvelle-validation.json
~~~

## Vérification ultérieure sur modèles de chat

Le parcours suivant reste facultatif pour le banc autonome. Il est nécessaire pour conclure sur les modèles de chat réels. Utiliser uniquement des moteurs locaux de confiance sans relais distant. Détecter les identifiants, puis remplacer les deux exemples par une référence et une variante du même modèle. Le contrôle exécute la référence deux fois et la variante une fois. Jusqu’à 7 572 générations par passage complet de mesure des témoins, soit 22 716 pour les trois mesures. Prévoir un dossier neuf et consulter les flags de controle.json.

~~~sh
python3 -I -B -S etude11/local.py
python3 -I -B -S etude11/controle.py --modeles "ollama/REFERENCE" "ollama/VARIANTE" --sortie controle-11
python3 -I -B -S etude11/local.py --tous --sortie reserve-11
~~~

La dernière commande est une campagne distincte. Elle sélectionne les profils avant la réserve de 120 familles et permet de comparer common40 sur les mêmes 120 questions. Maximum de 9 684 générations par modèle. Des ancres déjà enregistrées sont comparables sans serveur avec controle.py --ancres suivi des trois chemins puis --sortie et un dossier neuf. Les anciennes ancres limitées à 16 passages ne valident pas le budget prolongé. Une comparaison isolée ne mesure pas un taux de faux positifs. Vérifier plusieurs contrôles, les variations de qualité, la latence et le coût avant toute décision. Aucune commande ne publie sur GitHub.
