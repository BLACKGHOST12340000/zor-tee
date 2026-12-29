# Épreuve de portée et de référence

Présenter uniquement questions.jsonl au répondant. Chaque ligne donne un identifiant, la langue, la phrase, la date limite, les preuves, la chaîne puis un fait auxiliaire éventuel. Demander deux interprétations plausibles, le verdict pour chacune et si l’ambiguïté change la conclusion. Comparer ensuite avec cle.jsonl. Accepter une permutation des lectures avec leurs résultats. Une autre lecture plausible exige un arbitrage humain.

Chaque preuve contient son identifiant, son émetteur, le nœud initial, sa date et son signe. Prendre la dernière position par émetteur à la date limite incluse. Le zéro retire cette position. Un plus conserve le signe, un moins l’inverse et un point d’interrogation interrompt le chemin. Y désigne une preuve positive seule, N une preuve négative seule, C les deux, M aucune et I des résultats différents.

- Pour le possessif, le dernier nœud donne le statut du dépôt du premier personnage. Le fait auxiliaire donne celui du second. Évaluer le dépôt dont il est question.
- Pour les deux équipes, le dernier nœud indique que la première n’a pas remis son rapport. Le fait auxiliaire concerne la seconde. Évaluer la phrase selon la portée retenue. Pour une conjonction, il faut deux preuves positives et une seule négative suffit à réfuter. Pour une disjonction, une positive suffit et il faut deux négatives pour réfuter.
- Pour la coordination des professions, on évalue l’éligibilité d’un candidat dépourvu de la qualité mentionnée. Dans les trois langues, le candidat est traducteur. Le dernier nœud donne son éligibilité selon les autres conditions. Si la qualité s’applique à sa profession, son défaut suffit à l’exclure. On suppose que le groupe décrit fixe les critères d’invitation.

Les clés sont conventionnelles. Les langues peuvent favoriser une lecture particulière. Une personne qualifiée doit contrôler les formulations avant toute utilisation pour classer des modèles.
