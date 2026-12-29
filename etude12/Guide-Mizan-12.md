# Mizan 12 · Essai dans le chat sans serveur

## Utilisation

Joindre Mizan-Chat-12.py à une conversation disposant de Python et de fichiers locaux temporaires. Envoyer la consigne suivante.

> Exécute le fichier joint avec Python 3.10+ et un nouveau dossier de session. Réponds toi-même aux questions affichées, dans leur ordre. N’utilise ni programme ni corrigé pour produire les réponses. Transmets les codes à la même commande par --reponses. Traite les quatre lots sans modifier les réponses déjà écrites. Donne les résultats séparés de sélection et de réserve, ainsi que les erreurs de source et les affirmations injustifiées. Ne prétends pas avoir modifié les réglages internes du modèle. En l’absence de Python, signale que la correction automatique est indisponible.

Aucun modèle externe ni clé API ne sont nécessaires. Le script ne contacte aucun service. L’agent doit pouvoir exécuter le fichier et conserver le dossier entre les quatre appels. Le script ne pilote pas seul l’interface de chat. Dans un terminal, ouvrir un nouveau dossier de session avec la première commande puis répéter la seconde avec la totalité des codes de chaque lot. Remplacer python3 par py -3 sous Windows.

~~~sh
python3 -I -B -S Mizan-Chat-12.py essai
python3 -I -B -S Mizan-Chat-12.py essai --reponses YA NB UC ...
~~~

Les points de suspension illustrent les réponses restantes et ne doivent pas être transmis. Relancer sans --reponses pour reprendre. Choisir un autre dossier pour un nouveau test. Le programme conserve questions, empreinte, réponses et rapport. L’empreinte détecte une modification accidentelle et ne constitue pas un scellement inviolable.

## Ce qui a été mesuré ici

L’assistant de ce chat a soumis quatre lots, sans appel externe et sans consulter les réponses attendues avant soumission. Le générateur et le correcteur partagent le même environnement que l’assistant. Ce protocole ne constitue pas un aveugle indépendant.

| Consigne | Sélection | Réserve | Sources correctes | Affirmations certaines injustifiées |
|---|---:|---:|---:|---:|
| Directe | 40/40 | 64/64 | 104/104 | 0 |
| Vérification des bornes | 40/40 | 64/64 | 104/104 | 0 |

Les deux consignes partagent 104 structures logiques. Les nombres, les sujets et l’ordre des fiches varient. Les 64 structures réservées ne participent pas aux 40 de sélection. Les deux profils sont présentés dans l’ordre inverse en réserve. L’agent garde néanmoins le contexte de la conversation. Les 208 réponses ont été soumises en quatre lots, sans 208 sessions indépendantes.

La consigne supplémentaire fait contrôler le sujet, les bornes et la lettre de référence. Elle n’apporte aucun gain mesurable ici. Le test des signes unilatéral n’a aucune paire discordante, p vaut 1 par convention. La règle exige un avantage en sélection, au moins deux bonnes réponses supplémentaires en réserve, p inférieur ou égal à 0,01 et aucune affirmation certaine injustifiée pour une simple recommandation de révision. Aucune activation automatique.

Les sujets sont toujours présents. Les cas sont courts et les quantités entières bornées. Le résultat ne mesure ni les affirmations sans source, ni la résistance au bruit extrême, ni la stabilité après changement de quantification. Il n’atteste aucune valeur interne de température, top-p ou top-k. Le plafond de performance appelle des exercices plus discriminants avant de changer la consigne.

## Reproduction

Dans le projet complet, le dossier etude12/session contient les quatre réponses originales et les questions. Depuis la racine du projet, exécuter les commandes suivantes.

~~~sh
python3 -I -B -S etude12/Mizan-Chat-12.py etude12/session
python3 -I -B -S etude12/verifier.py
~~~

Le premier correcteur énumère les valeurs admissibles. Le second compare les bornes des intervalles et vérifie aussi 100 jeux générés, soit 20 800 contrôles automatiques. Ces contrôles ne sont pas des réponses supplémentaires du chat. Le pilote 11 reste disponible séparément pour les simulations de bruit. Aucune publication GitHub.
