# Pilote 06 · Ancrage documentaire et qualité des réponses MIZAN

**Décision proposée — séparer la preuve, la couverture de la question et la précision de la réponse avant de comparer la vitesse de deux profils.** Sur des inventaires fictifs, un contrôle peut parfaitement valider la vérité d’une phrase sans détecter qu’elle n’apprend rien au lecteur.

Le dossier etude06 ajoute un banc expérimental au pilote 05. Aucun fichier de src, des gardes ou de MIZAN Auto n’a changé. Aucun profil n’a été activé. Les douze écarts de la réserve du pilote 05 restent présents. Les résultats portent sur des fiches de stock multilingues à grammaire limitée. Ils ne mesurent ni la fidélité doctrinale ni la performance d’un moteur réel.

## 1. Comparaison de cinq méthodes

Chaque fiche indique un site, une date, un type d’objet et une contrainte entière non négative. Le support d’une affirmation exige que tous les nombres autorisés par la source le soient aussi par l’affirmation. Deux ensembles disjoints indiquent une contradiction. Un chevauchement partiel appelle une abstention. Une réponse complète doit couvrir chaque objet demandé une seule fois. La portée est fournie au banc par l’hôte, elle n’est pas inférée librement de la question.

Les quatre premières lignes sont des comparateurs expérimentaux. Elles ne décrivent pas le comportement par défaut du pilote 05. Les trois premiers ne distinguent pas contradiction et absence de preuve. Le tableau compare seulement la décision de laisser passer ou de retenir la réponse.

| Méthode | Acceptations indues sur 16 728 | Refus de réponses étayées sur 5 772 |
|---|---:|---:|
| Référence présente | 16 608 | 0 |
| Même nombre | 1 632 | 4 884 |
| Texte identique | 240 | 5 352 |
| Sens de la fiche citée et couverture | 120 | 0 |
| Contrôle précédent et cohérence du dossier | 0 | 0 |

Les 22 500 cas comprennent 21 600 comparaisons de bornes, 600 contrôles de portée et 300 contrôles de cohérence. Pour les bornes, une seconde implémentation énumère les quantités de 0 à 15 avec les opérateurs arithmétiques usuels. Les seuils ne dépassent pas 12. Toutes les valeurs au-delà de 15 donnent donc les mêmes résultats que 15. Les autres attentes sont programmées scénario par scénario. Les formulations du générateur partagent le lexique du lecteur de fiches. Ces essais de correction fonctionnelle ne constituent pas 22 500 observations indépendantes de langage naturel.

**Contre-épreuve.** Deux fiches du même inventaire indiquent exactement 12 et exactement 13 cartes. Citer la première suffit au contrôle local pour accepter 12. Le contrôle croisé constate que les deux fiches du même site, jour et type ne peuvent pas être vraies ensemble. Il retient les 120 dossiers incompatibles et accepte les 180 témoins compatibles ou hors périmètre. Il suppose une même édition et des sources de même autorité. Il ne sait pas arbitrer deux versions successives. Une fiche illisible fait suspendre l’ensemble du dossier par prudence.

## 2. Contrôle du circuit MIZAN

Le script hote.py appelle réellement mizan.respond avec le plan universel local. Les réponses et le comptage des jetons sont simulés. L’hôte de test fournit le registre fictif, les références, la langue et les éléments attendus. La revue utilise les interfaces existantes de MIZAN. Le statut authentifié est celui de la fixture locale et ne prouve rien sur un document externe.

| Action | Par langue | Total |
|---|---:|---:|
| Réponse conservée | 4 | 12 |
| Correction acceptée après une deuxième revue | 1 | 3 |
| Réponse non affichée | 10 | 30 |

Les 45 résultats correspondent au scénario prévu. Les motifs incluent les sources absentes, les contradictions, les réponses partielles, les propositions insuffisantes et le changement de référence durant une correction. Six contradictions sans proposition de remplacement remontent sous le statut technique invalid_replacement. Le journal conserve aussi le diagnostic de l’affirmation. Cette distinction évite de confondre une erreur de génération avec l’absence de correction. Les décisions ne sont pas des taux de qualité d’un modèle.

## 3. Réserve en français, anglais et arabe

Une fois le lecteur de fiches figé, 15 intentions ont été formulées dans les trois langues. Le site Orion détient au moins 27 cartes selon D1 et au plus 28 selon D2. Le test distingue deux lectures du même texte.

| Critère | Réponses étayées acceptées | Réponses étayées retenues | Acceptations indues |
|---|---:|---:|---:|
| Selon toutes les fiches du dossier | 12/18 | 6/18 | 0/27 |
| Selon la seule référence citée | 12/15 | 3/15 | 0/30 |

L’étiquette initiale fondée sur le dossier reste disponible. L’analyse par citation a été ajoutée après observation. La cinquième famille indique 27 ou 28 cartes. Les deux fiches ensemble le démontrent, D1 seule ne le démontre pas. Pour les trois autres refus d’énoncés étayés, le lecteur ne comprend pas une formulation plus libre. Trois contradictions sont classées inconnues au lieu de contradictoires. Elles ne sont pas affichées mais le diagnostic est incomplet. Les trois langues donnent les mêmes comptes sur ces traductions liées. Aucun évaluateur externe n’a encore arbitré les textes. Ce lot ne doit plus servir de réserve vierge.

## 4. Quand deux sources sont nécessaires

Le module séparé preuves.py combine uniquement les sources explicitement sélectionnées et vérifie au préalable la cohérence du dossier. Les deux ordres de citation sont contrôlés. Sur 5 145 combinaisons abstraites, 861 conclusions sont étayées, 1 176 contredites et 3 108 indéterminées, dont 2 205 combinaisons de prémisses incompatibles. Les 21 cas nécessitant les deux références sont des sous-ensembles des 861 conclusions étayées. Exemple : au moins 5 et au plus 5 permettent d’affirmer exactement 5. Les références dupliquées et absentes sont également testées. Cette fonction ne publie rien et ne modifie pas le circuit MIZAN.

## 5. Ce que perd une réponse vraie

Pour une demande de restitution précise, 11 520 comparaisons formelles ont été classées par precision.py. Parmi les 3 060 conclusions étayées, 321 conservent exactement l’information, 2 559 la réduisent et 180 sont vraies pour tout stock non négatif. Les 8 460 autres ne sont pas démontrées. Ce décompte est propre à la grille choisie.

Si le stock est exactement 17 livres, « au moins 10 » perd une partie de l’information. « Au moins 0 » n’apporte rien. À l’inverse, si la question demande seulement si un seuil de 10 est atteint, la réponse moins précise peut suffire. Le diagnostic reste donc consultatif. Il ne déclenche pas de rejet automatique.

**Conséquence pour la calibration.** Séparer les erreurs d’appui documentaire, les refus injustifiés, les omissions et la précision demandée. Comptabiliser brouillons, corrections, abstentions et sorties conservées. Mesurer ensuite les jetons et la latence par réponse utile. Ne récompenser ni une réponse systématiquement vague ni un moteur qui refuse tout. Avant tout réglage réel, une autre personne devrait rédiger des documents et des questions indépendants sans accès au lexique. Prévoir des cas où les éditions, dates et autorités diffèrent.

## 6. Reproduction et limites

Depuis la racine extraite, Python 3.12 sous Linux. Les scripts utilisent la bibliothèque standard. Le premier vérificateur rejoue quatre études et contrôle le journal. Avec --hote, il réexécute les 45 passages dans MIZAN. Cette option est plus lente. Aucun serveur de chat n’est requis.

~~~sh
sha256sum --quiet -c MIZAN.sha256
sha256sum --quiet -c MANIFEST-LOCAL.sha256
(cd auto && sha256sum --quiet -c SHA256SUMS.txt)
python3 -I -B -S etude06/verifier.py --hote
python3 -I -B -S etude06/limites.py
python3 -I -B -S etude05/verifier.py
python3 -I -B -S auto/verifier.py
python3 -I -B -S pilote/mesurer_mizan.py
~~~

Les dix contrôles de limites, les 75 tests ciblés de tests/test_mizan.py via le banc Linux, les 16 contrats du lanceur et les 4 tests du pilote passent. Les mesures du pilote 05 ont été reproduites avec son vérificateur standard. Il ne s’agit pas de la suite pytest complète. Le dossier etude06 est un prototype volontairement distinct du noyau. Aucun push GitHub ni installation permanente.
