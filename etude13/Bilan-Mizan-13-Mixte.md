# Pilote 13 · Quand les difficultés se cumulent

**Résultat** — 92 réponses entièrement correctes sur 96 nouveaux dossiers. Les deux consignes atteignent 46/48. Conserver la consigne directe. Les erreurs observées sont des erreurs de réponse dans ce chat. Elles ne démontrent pas un défaut des gardes du noyau en production.

## Ce qui change

Dans la première série du pilote 13, l’assistant avait réussi les 208 cas par axe et les 24 cas complémentaires. Les dossiers mixtes ajoutent six fiches en français, anglais et arabe. Une règle s’applique uniquement dans le sens écrit. Les états ouvert et fermé peuvent tous deux être prouvés. Un cycle sans fait initial ne prouve rien. Une lettre voisine comme K1 ne fournit pas une preuve sur K. La moitié des questions obligent à comparer deux lectures de « et » et « ou » sans priorité implicite.

| Mesure | Directe | Contrôle renforcé |
|---|---:|---:|
| Verdict et références corrects | 46/48 | 46/48 |
| Verdict correct | 47/48 | 46/48 |
| Toutes les références correctes | 47/48 | 48/48 |
| Affirmation Y injustifiée | 0 | 0 |
| Affirmation Y manquée | 0 | 1 |

La seconde série suit l’analyse de la première. Les questions sont distinctes mais reprennent les mêmes huit patrons, dans une conversation partagée. La difficulté et la répartition des verdicts peuvent varier. Ces deux séries exploratoires ne permettent pas d’attribuer un gain causal au changement de consigne. Zéro affirmation Y injustifiée ne signifie pas zéro erreur de classement. Deux conflits ont été classés à tort comme ambigus.

## Quatre erreurs vérifiables

| Série et dossier | Reçu | Attendu | Diagnostic |
|---|---|---|---|
| Directe 16 | IBCDE | IABCDEF | Les fiches D, B, F et A établissent successivement S ouvert, L fermé, R fermé puis S fermé. Les fiches F et A manquent dans les références reçues. |
| Directe 45 | IABCDEF | CABCDEF | R ouvert et K fermé ont chacun deux preuves opposées. T fermé est inconnu. Les deux regroupements donnent un conflit. |
| Contrôle 23 | IABCDEF | CABCDEF | K ouvert implique T fermé puis L ouvert. La proposition L fermé est donc réfutée. Les deux lectures du reste de la phrase conduisent au même conflit. |
| Contrôle 35 | NCEF | YCEF | S مفتوح signifie S ouvert. Les fiches F, E et C établissent R ouvert, précisément l’état demandé par R مفتوح. |

Les lettres initiales Y, N, C, M indiquent respectivement preuve positive seule, négative seule, les deux ou aucune. I indique deux verdicts finaux différents. Pour chaque état interrogé, les références réunissent toutes les preuves minimales des deux polarités. Une preuve minimale cesse de fonctionner dès qu’on lui retire une de ses fiches. Le tiret indique une absence de références.

## Exécution sans serveur

Joindre Mizan-13-Mixte.py à une interface disposant de Python 3.10+ avec stockage temporaire. Aucune connexion ni dépendance externe requise. Instruction à transmettre au chat :

> Exécute Mizan-13-Mixte.py dans un dossier neuf. Réponds toi-même aux deux lots de 24 questions avant correction. Ne consulte ni le code du correcteur ni les résultats précédents pour générer les réponses. Transmets les codes dans l’ordre avec --reponses. Rapporte séparément les verdicts et les références. N’active aucun profil.

Depuis un terminal dans le dossier du script, utiliser la première commande pour la consigne directe ou la deuxième pour la consigne renforcée. La troisième illustre la soumission d’un lot. Remplacer la liste par les 24 codes réels et supprimer les points de suspension.

~~~sh
python3 -I -B -S Mizan-13-Mixte.py essai
python3 -I -B -S Mizan-13-Mixte.py autre-essai --controle
python3 -I -B -S Mizan-13-Mixte.py essai --reponses YAF M- IBCD ...
~~~

Sous Windows, remplacer python3 par py -3. Le script ne commande pas automatiquement un modèle. Les options changent les instructions visibles, sans accès aux paramètres internes.

## Vérification dans l’archive

Les dossiers etude13/mixte et etude13/controle contiennent les graines, codes bruts, rapports et fichiers relecture.md avec les énoncés. Le premier correcteur propage les ensembles minimaux de preuves. Le second examine les 64 sous-ensembles possibles de chaque dossier et retire successivement les fiches pour vérifier leur nécessité. Les deux calculs concordent sur 2 496 dossiers dont 2 400 générés automatiquement, soit 159 744 sous-ensembles examinés. Les deux vérificateurs partagent les mêmes données structurées. Leur accord ne certifie pas les traductions.

Depuis la racine du ZIP extrait, lancer les vérifications suivantes.

~~~sh
python3 -I -B -S etude13/verifier_mixte.py
python3 -I -B -S etude13/verifier.py
~~~

Les traces originales sont conservées sans correction rétroactive. Aucun serveur externe, aucune modification durable du modèle et aucune publication GitHub.
