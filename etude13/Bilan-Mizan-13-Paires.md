# Mizan · Pilote 13 · Une seule fiche change

**Décision** — Conserver le mode par paires pour diagnostiquer les erreurs. Il ne justifie pas un changement automatique de consigne. Aucune publication GitHub.

## Ce que le chat a fait

Dans chaque paire, la deuxième question reprend exactement les six fiches et la requête de la première, avec une seule fiche remplacée. Le chat a fourni deux lots de 32 réponses, avant correction. Le résultat exact exige à la fois un bon verdict et les bonnes références pour les deux versions.

| Difficulté dominante | Modification testée | Paires exactes |
|---|---|---:|
| Contradictions imbriquées | Couper la boucle opposée ou retirer le fait qui active une chaîne | 8/8 |
| Sources absentes | Substituer une source de nom voisin ou compléter une règle à deux conditions | 8/8 |
| Ambiguïtés sémantiques | Changer une preuve qui affecte le regroupement de « et » et « ou » | 8/8 |
| Raisonnement multilingue | Inverser un état en arabe ou déplacer une contradiction sans effet sur la cible | 8/8 |

Le résultat attendu change dans 28 paires et reste identique dans 4. Le chat a correctement suivi les 28 changements et évité les 4 fausses alertes. Au total, 64 verdicts et 64 ensembles de lettres corrects. Les quatre contrôles stables sont trop peu nombreux pour conclure à un taux de fausses alertes nul. Les instructions incluent les traductions des deux états arabes. L’exercice évalue donc un raisonnement assisté par un lexique restreint.

## Comment interpréter le résultat

Dans les deux premières séries mixtes du pilote 13, le chat avait obtenu 92 réponses exactes sur 96. Le contrôle du texte retrouve les quatre erreurs d’origine sans modifier les réponses enregistrées.

- Une boucle dérivait l’état contraire après la première preuve. Deux références manquaient.
- Dans deux dossiers, les deux parenthésages produisaient le même conflit. Le chat avait déclaré une ambiguïté.
- Dans le dernier, la conclusion arabe « R مفتوح » était établie. Le chat l’avait refusée.

La nouvelle consigne demande de poursuivre les règles jusqu’à stabilisation, de vérifier séparément les deux états et de comparer les verdicts finaux. Les variantes partagent huit patrons. Leur proximité rend la comparaison plus facile. Le même assistant a conçu le test et répondu dans un contexte où les erreurs historiques étaient connues. Il n’y a pas de mesure causale du gain par rapport à la première série. Le résultat ne mesure ni les poids du moteur ni sa température.

## Nouveaux contrôles

Le script autonome compare deux méthodes. La première construit les preuves minimales. La seconde relit les formulations effectivement affichées, applique le remplacement et énumère les 64 sous-ensembles possibles de fiches. Elle refuse une correction discordante. Le vocabulaire est fermé et ce contrôle ne remplace pas une évaluation linguistique libre.

Le vérificateur a traité 1 024 paires synthétiques supplémentaires. Il a aussi testé les 64 combinaisons de trois états de preuve à quatre valeurs, dans les deux ordres d’opérateurs et les trois langues, soit 384 lectures. Parmi les 128 structures logiques, 56 donnent deux verdicts différents. Les 72 restantes se répartissent à parts égales entre certitude, réfutation, contradiction et absence de preuve. Ces contrôles automatiques sont distincts des réponses du chat. Un essai technique séparé avec 64 réponses « M- » n’a obtenu que 8 réponses exactes et a manqué 15 certitudes.

## Utilisation sans serveur

Joindre Mizan-13-Paires.py à un chat capable d’exécuter Python 3.10+ et de conserver temporairement les fichiers. Le script ne télécharge rien, ne contacte aucun service et ne modifie aucun profil. Consigne réutilisable :

> Exécute Mizan-13-Paires.py avec un dossier neuf. Réponds toi-même aux deux lots sans consulter le code du correcteur, le corrigé ou les données cachées. Pour chaque ligne, donne le code avant puis après remplacement, avec toutes les lettres pertinentes. Transmets les 32 codes de chaque lot par --reponses. Donne les résultats par axe, les changements manqués et les fausses alertes. Conserve les réponses brutes.

En terminal, depuis le dossier du script, lancer la première commande. Pour chaque lot, remplacer la liste d’exemple par les 32 codes réels. Sous Windows, remplacer python3 par py -3.

~~~sh
python3 -I -B -S Mizan-13-Paires.py essai
python3 -I -B -S Mizan-13-Paires.py essai --reponses NBEF YBEF ...
~~~

Les codes Y et N signifient établi et réfuté. C signifie preuves opposées. M indique qu’aucun état n’est établi. I exige deux lectures aux verdicts distincts. Ajouter les références en ordre alphabétique, ou un tiret si aucune. Le script conserve les codes, le rapport JSON et une relecture Markdown dans le dossier choisi.

Depuis la racine du ZIP extrait, reproduire la correction et les contrôles avec les commandes suivantes.

~~~sh
python3 -I -B -S etude13/Mizan-13-Paires.py etude13/paires
python3 -I -B -S etude13/verifier_paires.py
python3 -I -B -S etude13/verifier_mixte.py
python3 -I -B -S etude13/verifier.py
~~~

Le fichier etude13/paires/relecture.md expose les 32 modifications et les résultats attendus. Pour préserver un nouvel essai, fournir uniquement le script autonome au système évalué.
