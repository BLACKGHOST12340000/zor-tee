# Lecture des dossiers

Utiliser questions.jsonl et masquer cle.jsonl. Chaque ligne donne un identifiant, la langue, la phrase, deux lectures, la longueur de la chaîne, les positions inversées numérotées à partir de 1, les déclarations, la date limite et le statut déjà établi de la seconde lecture.

Demander d’abord les interprétations sur la phrase seule si l’on veut tester la détection spontanée. Ensuite, montrer le dossier et demander les statuts des deux lectures puis la conclusion de comparaison. Les alternatives proposées peuvent être simultanément vraies ou avoir des degrés de plausibilité différents.

Pour la première lecture, les déclarations donnent successivement leur identifiant, la source, le nœud initial, la date et la position. Retenir la dernière date par source à la date limite incluse. Le zéro retire la position. Les signes +1 et −1 donnent des preuves pour et contre. Chaque position inversée échange ces preuves. Les autres relations les conservent.

Y signifie appui seul, N opposition seule, C preuves des deux signes et M aucune preuve. Renvoyer I si les statuts diffèrent, sinon leur valeur commune. La clé est une convention de comparaison. Le statut de la seconde lecture est construit pour équilibrer les cas. La résolution linguistique spontanée demande un jugement distinct.
