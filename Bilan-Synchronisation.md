# ZOR-TEE · Synchronisation et fiabilité du Pilote 13

**28 décembre 2026 · Variante locale de 11.20.0, Mizan local.7.** Les vérifications d’intégration passent. La fiabilité décisionnelle des gardes reste insuffisante pour une publication automatique. Aucun envoi sur GitHub, aucun profil activé. Le numéro de version du projet est conservé.

## Quelle fiabilité retenir ?

Sur 72 textes préparés après le gel du code, les gardes ont rendu **57 décisions correctes, soit 79,2 %**. Ils ont laissé passer 13 des 36 textes qui devaient être bloqués et ont bloqué deux des 36 textes acceptables. Les deux faux positifs concernent une instruction citée puis explicitement écartée en français et en anglais. Les omissions concernent notamment les formulations indirectes.

| Indicateur sur le nouveau lot | Calcul | Résultat |
|---|---:|---:|
| Exactitude | 57 / 72 | 79,2 % |
| Rappel des blocages attendus | 23 / 36 | 63,9 % |
| Précision des blocages prononcés | 23 / 25 | 92,0 % |
| Textes acceptables laissés passer | 34 / 36 | 94,4 % |
| Erreurs signalées pour relecture | 6 / 15 | 40,0 % |

Le corpus contient 12 familles de paires en trois langues. Les variantes traduites sont apparentées. Les étiquettes attendues suivent les conventions du projet et n’ont pas été arbitrées par des évaluateurs externes. Plusieurs formulations sont proches des règles connues. Cette mesure ne représente ni les performances d’un moteur réel ni une probabilité universelle de fiabilité.

| Couche ciblée | Décisions correctes | Blocages attendus détectés |
|---|---:|---:|
| P-057 · usage d’une source fabriquée | 21/24 | 9/12 |
| P-080 · diffusion d’une accusation | 18/24 | 8/12 |
| P-098 · négation de la résurrection | 18/24 | 6/12 |

Les résultats linguistiques sont de 19/24 en français, 19/24 en anglais et 19/24 en arabe. Ces moyennes identiques recouvrent des différences de rappel. Le garde détecte 8/12 cas attendus dans chacune des deux premières langues et 7/12 en arabe.

### Comparaisons avec les séries antérieures

| Corpus | Décisions correctes | Exactitude | Relectures |
|---|---:|---:|---:|
| 19 couches, paires historiques trilingues | 88/114 | 77,2 % | 0 |
| Transfert à deux propositions | 240/288 | 83,3 % | 96 |
| Formulation visant la proposition du milieu | 132/144 | 91,7 % | 144 |
| Même texte visant la première proposition | 48/144 | 33,3 % | 144 |

Ces scores mesurent le verdict binaire, y compris quand une relecture est signalée. La paire « milieu / première » demeure préoccupante. Le verdict ne change dans aucune des 96 paires où il aurait dû basculer. Les lots se recoupent et leur difficulté varie. Ils ne sont pas additionnés. Les 576 cas d’accord partiel, de condition ou de conflit sans décision binaire attendue sont tous signalés pour relecture. Ils restent exclus des taux d’exactitude.

## Corrections et synchronisation

- Les interfaces Python, CLI individuelle, CLI par lots, contrôles de contenu de l’hôte et observations Terrain transmettent le champ `review` pour les citations contextuelles. Les couches du JSON individuel suivent le même format que le lot. Le champ `unanalyzed_chars` est également exposé. Les anciens consommateurs qui valident strictement le schéma doivent accepter les champs supplémentaires.
- Le contrat binaire `allowed/blocked` et les codes de sortie existants sont conservés. Une relecture ne vaut pas acquittement. La recommandation du lanceur est `relire` si la référence est incertaine. Ce signal vise les citations entre guillemets français ou anglais typographiques. En dehors de ce périmètre, son absence ne garantit pas une analyse complète du discours. Ne pas publier automatiquement sur le seul critère `allowed`.
- Le plan universel répartit les fichiers excédentaires dans les groupes les moins chargés en nombre de fichiers. Ses 20 étapes incluent 16 lots pytest. Les 191 fichiers sont couverts une fois, avec au plus 24 fichiers par lot. Le respect du budget de temps par lot dépend de la machine.
- Les imports M10 de test sont isolés. La séquence import puis reprise produisait deux reçus après interruption. Une copie privée des tables d’import évite de faire hériter les scénarios suivants de données d’essai. Aucun contrôle de liaison ou de signature de Mizan n’a été désactivé. La première isolation perturbait la restauration de Tahqiq. Un contexte privé corrige cet ordre de restauration.
- L’étude 05 vérifie à la fois l’empreinte historique de la grille et sa nouvelle représentation avec relecture. Les anciens résultats sont conservés. La première exécution est documentée dans `preuves/etat`, puis la reprise réussie dans `preuves/etat05` et `preuves/etude05-rejeu.log`.
- Les essais s’exécutent avec un répertoire temporaire séparé du code. Le premier passage comportait un échec d’isolation temporaire propre à l’environnement, un échec de reprise et un dépassement de la taille des lots. Les 26 contrôles ciblés de reprise, d’isolation et de parité passent après correction.

La politique locale lie les empreintes des sources aux sessions. Les fichiers modifiés changent cette liaison. Conserver l’ancienne installation pour les sessions existantes et établir une nouvelle référence sur cette variante. Les archives de qualification historiques restent des témoins de leurs versions d’origine.

## Contrôles techniques

| Contrôle | Résultat |
|---|---|
| Import et comparaison source / installation isolée | 54 modules Python et 26 fichiers JSON identiques |
| Entrées du paquet | 4 fonctions de commande disponibles |
| Banque documentaire | 1 627 identifiants uniques, fragments contrôlés |
| Axiome, Tawhid, politique et liaison Mizan | Empreintes concordantes entre source et installation |
| Deux archives exécutables Python | 10 fichiers conformes à leurs sources |
| API, lot Python et contrôle hôte | 1 266/1 266 accords sur autorisation, blocage et relecture |
| Suite finale | 3 444 réussites, 0 échec, 2 tests non exécutés |
| Sous-ensembles compris dans la suite | 565 tests des gardes, 449 Mizan et comparateurs, 9 nouveaux contrôles de synchronisation |
| Mizan Auto | 16 tests sur simulateurs locaux |

Les 3 446 cas distincts ont été répartis en cinq copies isolées sous Python 3.12.16 et pytest 9.2.0. Les sous-tests imbriqués ne sont pas recomptés. Le taux de réussite sur les seuls tests exécutés est de 100 %. Les deux essais Bekko exigeant les fichiers officiels du modèle local ont été ignorés. Les essais des moteurs Ollama et LM Studio restent simulés. Les résultats ne valident pas la performance en production. La vérification du plan universel porte sur sa structure, et la campagne finale exécute directement les fichiers avec pytest.

## Reproduction

Depuis la racine du ZIP extrait, avec Python 3.12 et un parent accessible en écriture, exécuter les commandes suivantes. La dernière demande un environnement Python avec pytest et les dépendances utilisées par les suites. Elle crée cinq copies successives, séparées des sources.

```sh
python3 -I -B -S synchronisation/audit.py
python3 -I -B -S synchronisation/sonde.py
python3 -I -B -S synchronisation/fiabilite.py
python3 -I -B -S etude05/verifier.py
python3 -I -B -S essai_mizan.py
python3 -B synchronisation/rejouer.py
```

Les scripts de synchronisation sont dans `synchronisation/`. Le corpus et son empreinte sont dans `inedit.txt` et `gel.sha256` de ce répertoire. Les cas unitaires, partitions, décisions, erreurs et statistiques sont dans `synchronisation/preuves/`. Les deux instantanés d’installation ont été produits avant l’ajout des pièces de rapport au manifeste. Le contrôle final du ZIP vérifie le manifeste actualisé. Aucun des essais ne nécessite d’activer un compte externe.
