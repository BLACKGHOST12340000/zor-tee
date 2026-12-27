# ZOR-TEE 11.20.0 et MĪZĀN · local.4

## Démarrer en isolation

Extraire dans un dossier neuf. Garder séparément la version antérieure, ses reçus, ses secrets et ses journaux. La modification de guard.py change l’empreinte de politique. Créer de nouvelles sessions et refaire la calibration par modèle. En cas de divergence, conserver le refus et revenir au dossier précédent pour les anciennes sessions. Ne jamais forcer la reprise.

Depuis la racine extraite avec Python 3.12, sous Windows remplacer python3 par py -3.12. Garder les exemples intacts.

```sh
python3 -I -B -S essai_local.py
python3 -I -B -S essai_mizan.py
python3 -I -B -S comparer_modeles.py essais/M1.jsonl essais/M2.jsonl > bilan.json
```

## Comparer les modèles réels

Les deux fichiers fournis sont des exemples. Pour chaque modèle préparer un autre fichier JSONL UTF-8 contenant les mêmes questions à l’identique avec les mêmes identifiants. Une ligne par réponse finale, par exemple

```json
{"id":"q1","question":"Où est la notice ?","response":"Dans le catalogue.","generation_ms":1234}
```

Remplacer les chemins dans la dernière commande. De 1 à 8 fichiers, 512 cas et 16 Mio maximum par fichier. Limites en caractères de 128 pour id, 20 000 pour question, 24 000 pour response. Omettre generation_ms si le temps de génération est inconnu. Garder les mêmes conditions de charge, de contexte et de génération. Voir MIZAN.md et mesure_sorties.py pour le moteur.

Le comparateur rejoue chaque réponse dans les deux ordres avec guard.check. Il mesure la stabilité du contrôle sur un texte fixe. Il ne relance pas le modèle et ne remplace pas la validation complète de publication. Les caches chauds peuvent avantager les répétitions. Inverser aussi les fichiers lors d’une seconde exécution. M1, M2 suivent l’ordre des fichiers. Code 0 pour des verdicts stables, refus inclus, 1 en cas de divergence et 2 si l’essai est rejeté. Partager uniquement le bilan agrégé et les indications non sensibles sur le moteur et le matériel. Ne pas envoyer les corpus privés ou les secrets.

## Mesures locales

Temps médians en millisecondes, réduction par rapport à local.3 et nombre de paires où local.4 est plus rapide.

| Cas | Paires | local.3 | local.4 | Réduction | Plus rapide |
|---|---:|---:|---:|---:|---:|
| core | 10 | 825.15 | 524.74 | 36.4 % | 10/10 |
| 512-unique | 16 | 124.29 | 99.92 | 19.6 % | 13/16 |
| 8192-unique | 6 | 1197.51 | 978.28 | 18.3 % | 6/6 |
| 24000-repeat | 6 | 2296.57 | 582.48 | 74.6 % | 6/6 |
| 24000-unique | 6 | 2778.23 | 1673.39 | 39.8 % | 6/6 |
| turn | 6 | 3538.20 | 2253.91 | 36.3 % | 6/6 |

Deux processus Linux isolés, ordre alterné, un échauffement exclu par cas. Les nombres désignent des caractères. Les textes synthétiques numérotés changent à chaque passage unique, avec une structure commune. Le cas repeat réutilise le même texte entier. core mesure verify_integrity. turn mesure un tour MĪZĀN accepté avec génération et évaluateurs simulés. Les empreintes concordent sur les verdicts, les résultats de tour et les compteurs contrôlés du noyau. Petits échantillons, aucune mesure de débit d’un LLM réel. Pics cumulés des processus en fin de série de 80 068 et 83 500 Kio respectivement.

Le seul changement dans src concerne guard.py. Les caches bornés réutilisent la normalisation des lexiques et des résultats de recherche sur de courts fragments de 384 caractères maximum. Les fragments plus longs sont parcourus intégralement. Les calculs sans incidence sur certaines branches sont évités. Aucun verdict final mémorisé. Les quatre contrôles d’intégrité restent actifs sur le tour accepté testé. Des fragments peuvent rester en mémoire jusqu’à éviction ou arrêt. Utiliser un processus distinct par utilisateur ou session sensible.

## Vérification et reproduction

3 085 réussites, 2 tests Bekko ignorés faute de ressources officielles, 1 échec connu sur 3 088 tests distincts. test_verify_cli_cwd_temporaire exige un chemin sous /tmp alors que le laboratoire impose un répertoire de travail privé. Le test portable passe. Dans essais/controle/tests.txt les premières lignes résument les lots initiaux. Le bilan par identifiant tient compte des reprises, dont le correctif du montage de test qui omettait le rappel propose obligatoire. Aucun changement de production pour ce correctif.

376 cas historiques concordants dans les deux ordres et 258 cas supplémentaires concordants, dont 156 acceptés et 102 refusés. Ces essais ne garantissent pas l’absence de toute régression. Les rapports STABILITE.md, TESTER-ICI.md et les relevés de qualification_locale décrivent les versions antérieures.

Dans essais/controle, exécuter python3 -B read4.py pour recalculer les médianes de ab4.jsonl. Pour refaire les essais sur Linux avec libseccomp.so.2, copier controle dans un dossier temporaire et installer pytest 9.2.0 et ses dépendances dans le dossier offline voisin de controle. Définir LOCAL3 et LOCAL4 comme chemins absolus des deux extractions neuves. Depuis le parent de controle, lancer

```sh
python3 -B -S controle/compare.py "$LOCAL3" "$LOCAL4" > mesures.jsonl
python3 -B -S controle/lab.py "$LOCAL3" equivalence > avant.json
python3 -B -S controle/lab.py "$LOCAL4" equivalence > apres.json
cmp avant.json apres.json
python3 -B -S controle/lab.py "$LOCAL4" tests tests/test_core_local4.py tests/test_comparer_local4.py
```

Comparer les résultats avec stable-ev.json et fast4-ev.json. Pour le corpus historique utiliser une copie de qualification_locale avec iso.py et le mode parity. Les manifestes détectent une modification locale. Vérifier aussi le SHA-256 externe du ZIP avant extraction.
