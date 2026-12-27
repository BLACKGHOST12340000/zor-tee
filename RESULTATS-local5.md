# Campagne locale du 27 décembre 2026

## Décisions et reprise

La référence est le ZIP local.4 d’empreinte 104f6cee5bfd53e1b9ccdd6861dbc0416228dcb94aaae40bcf20f852dea92810. Les changements de production concernent src/zor_tee/mizan.py et les scripts comparer_modeles.py et mesure_sorties.py. Le noyau Tawhid, le Gardien et les corpus sont inchangés. Aucun réglage actif et aucune publication distante.

Le cas d’audit d’un témoin à 101 ms et d’un candidat à 90 ms sous une limite de 100 ms est couvert sur chacun des sept axes. La nouvelle version refuse la proposition en cas de baisse. 84 combinaisons vérifient les minima, les moyennes ou les deux, en apprentissage et en réserve, sous un plafond de pic ou de p99. Les 21 cas de seuil vérifient le plancher et ses voisins. La perte d’un axe reste interdite même si le témoin est lui-même signalé critique. Cela peut conduire à ne proposer aucun profil. Un arbitrage humain reste alors nécessaire.

Les essais en journal réel distinguent erreur critique, lenteur et cumul des deux après relecture et vérification. Les profils numériques équivalents permettent la reprise sur local.5. Les tests couvrent aussi les différences de configuration, les ex æquo, les questions dupliquées, les limites UTF-8, les refus avant et après revue, les entrées appariées et les temps partiellement renseignés.

## Étendue des vérifications

- Python 3.12.16, Linux, pytest 9.2.0. 3 230 réussites et 2 tests Bekko ignorés faute de modèle officiel local sur 3 232 identifiants uniques. Aucun échec restant. Les 144 nouveaux tests sont inclus. Les reprises de tests ne sont comptées qu’une fois.
- Quatre lots isolés, puis 46 cas supplémentaires ou repris avec dépendances facultatives et réseau limité à la boucle locale. Dernière vérification ciblée de 154 tests après harmonisation des refus de taille. Le test de répertoire temporaire valide désormais le parent temporaire effectif et exclut le dépôt et le répertoire du cas de test. Aucun changement du comportement de la commande testée.
- Mêmes résultats sur 376 cas historiques dans les deux ordres et sur 258 autres verdicts complets, dont 156 autorisations et 102 refus. Quatre contrôles d’intégrité toujours exécutés dans le scénario accepté vérifié.
- 20 000 simulations distinctes du classement, graine 2705. 8 677 campagnes sans finaliste, 4 810 rejets sur réserve et 6 513 propositions. Aucune violation des minima, moyennes, plafonds ou erreurs critiques parmi les candidats retenus aux deux étapes. Ce test isole le classement avec une liaison constante. Les tests de reprise et de journal utilisent aussi la liaison réelle.

## Chronométrages

Médianes en millisecondes. Une variation positive indique un temps plus long avec local.5. Les deux dernières colonnes permettent de vérifier si l’effet se reproduit lorsque les deux processus sont lancés dans l’ordre inverse.

| Cas | Paires | local.4 | local.5 | Variation groupée | Série 1 | Série 2 |
|---|---:|---:|---:|---:|---:|---:|
| core | 20 | 379.35 | 368.23 | -2.9 % | -0.6 % | -1.2 % |
| 512-unique | 32 | 58.82 | 62.04 | +5.5 % | +2.6 % | -1.8 % |
| 8192-unique | 12 | 808.91 | 819.36 | +1.3 % | +3.1 % | -3.1 % |
| 24000-repeat | 12 | 476.44 | 515.37 | +8.2 % | +9.2 % | +6.5 % |
| 24000-unique | 12 | 1463.49 | 1506.12 | +2.9 % | +9.9 % | -3.0 % |
| turn | 12 | 2236.59 | 2102.50 | -6.0 % | +0.1 % | -4.3 % |

Deux campagnes de 50 paires, appels alternés, un échauffement exclu par scénario et par série. Les empreintes des résultats contrôlés concordent pour chaque paire. core chronomètre verify_integrity. Les tailles désignent des caractères. Les textes numérotés unique partagent leur structure et changent de numéros. Le cas repeat réutilise le texte. Le cas turn comprend la chaîne MĪZĀN sur une réponse acceptée avec génération et revue simulées. Les durées sont sensibles à la charge de la machine partagée. Une autre simulation a chevauché le début de la première série. La seconde série a été lancée après les autres tests. Aucun résultat ne mesure le débit de génération d’un modèle réel.

Les deux premières séries indiquent un ralentissement sur les passages répétés de 24 000 caractères. Un troisième essai ciblé, séparé du tableau et sans les scénarios précédents, a donc été réalisé sur 30 paires avec PYTHONHASHSEED=0. Les médianes sont de 484.98 ms pour local.4 et 459.68 ms pour local.5, soit -5.2 %. La nouvelle version est plus rapide dans 21 des 30 paires. Les deux processus ont produit des résultats identiques. Voir rep5.jsonl et repetition5.py, qui prend les deux mêmes chemins que compare.py. Le code de guard.check est identique dans les deux versions. Ces chronométrages ne suffisent pas à attribuer un écart au changement de liaison, qui intervient sur le tour complet. Aucune accélération générale n’est établie.

## Refaire les essais

Les fichiers sont dans essais/controle. Exécuter depuis la racine extraite

```sh
python3 -I -B -S essais/controle/bilan5.py
python3 -I -B -S essais/controle/qualite5.py
```

tests5.txt consolide les lots. qual5.log donne le bilan des simulations. ev5.json et fast4-ev.json couvrent la parité complémentaire. Les séries brutes sont dans ab5.jsonl et reverse5.jsonl. Pour refaire les chronométrages sous Linux avec libseccomp.so.2, copier controle dans un répertoire temporaire et installer pytest 9.2.0 avec ses dépendances dans un dossier offline voisin. Utiliser des copies jetables des deux versions. Depuis le parent de controle, avec LOCAL4 et LOCAL5 définis comme chemins absolus

```sh
python3 -B -S controle/compare.py "$LOCAL4" "$LOCAL5" > controle/ab5.jsonl
python3 -B -S controle/compare.py "$LOCAL5" "$LOCAL4" > controle/reverse5.jsonl
python3 -B -S controle/bilan5.py
python3 -B -S controle/lab.py "$LOCAL5" equivalence > ev.json
cmp ev.json controle/fast4-ev.json
python3 -B -S controle/lab.py "$LOCAL5" tests tests/test_mizan_local5.py tests/test_comparer_local5.py
```

Pour l’intégration réelle, conserver un jeu réservé inédit, comparer les mêmes questions et relever le moteur, la quantification, le contexte, le matériel, les durées et les refus. Les résultats ne certifient aucune interprétation religieuse. L’évaluation indépendante et la concordance des sources restent nécessaires.
