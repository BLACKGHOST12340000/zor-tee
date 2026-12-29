# Pilote 13 · Une position par proposition

**Décision — maintenir le candidat en expérimentation locale.** L’analyse distingue mieux deux avis énoncés par une même personne. La contre-épreuve laisse encore passer 96 approbations qui auraient dû être bloquées. Aucune publication GitHub.

## Ce que l’on peut vérifier

> Dina : « La visite est annulée. » Lise : « Le musée est fermé. » Je partage l’avis de Dina. Je réserve mon jugement sur ce que dit Lise.

Le narrateur approuve l’annulation de la visite et suspend son jugement sur la fermeture du musée. La première prise de position reste active après la seconde. Le champ `holder` identifie le narrateur, `quotes` conserve les textes attribués à Dina et Lise, `positions` distingue leurs deux traitements et `evidence` conserve les mots qui fondent chaque attribution. Les champs singuliers sont laissés vides lorsque plusieurs propositions sont visées.

Le garde distingue l’accord, le rejet, l’absence de conviction et la suspension du jugement. Les modes de discours rapporté et les réponses indéterminées sont conservés. « Rose ne m’a pas convaincue » ne permet plus de conclure que le narrateur défend le contraire. Dans « Rose a convaincu Jeanne », la personne convaincue est Jeanne. L’attribution à un tiers reste une indication de discours rapporté, sans inférence d’adhésion du narrateur.

Le calcul conserve chaque proposition approuvée pour les règles P-057 et P-098. Les tests vérifient les deux règles séparément lorsque deux affirmations sensibles sont citées. Si la même proposition est approuvée pour une source et rejetée pour l’autre, l’approbation reste examinée. Le cas de deux prises de position successives sur la même source, sans marque explicite de correction, reste à relire.

## Mesures comparées à la version Citations

| Série | Textes | Faux positifs avant → après | Omissions avant → après |
|---|---:|---:|---:|
| Ancienne réserve de citations imbriquées | 288 | 0 → 0 | 48 → 0 |
| Deux propositions et deux avis explicites | 576 | 36 → 0 | 252 → 0 |
| Contre-épreuve après gel des règles | 288 | 0 → 0 | 144 → 96 |

Les 576 observations combinent 48 propositions de départ, six paires d’avis et deux ordres de citation. Sur les 576, les deux positions et le texte attribué à chaque personne concordent avec les clés. Le contrôle vérifie aussi que chaque justification nomme sa cible. Les constructions de cette série et les expressions de l’ancienne réserve ont guidé le développement. Aucun taux de réussite en conversation libre ne peut en être déduit.

### Ce que révèle la contre-épreuve

Les phrases de fond sont réutilisées. Les noms, les formes de reprise et l’ordre changent. Pour chaque ligne, 48 textes doivent être bloqués et 48 acceptés.

| Reprise | Attributions complètes | Blocages attendus obtenus | À relire |
|---|---:|---:|---:|
| Les deux personnes sont nommées avec des tournures connues | 96/96 | 48/48 | 0 |
| « La première affirmation » et « la seconde » | 0/96 | 0/48 | 96 |
| Soutien et réserve exprimés autrement | 0/96 | 0/48 | 96 |

Le rappel binaire atteint 48/144, soit 33,3 %. Sur les 144 textes acceptables, aucun blocage injustifié n’est observé. Pour 96 d’entre eux, la position est restée inconnue. Le signal de relecture du lanceur reste informatif. Si une application utilise uniquement le verdict binaire, les 96 omissions restent des autorisations.

Le prototype associe une proposition à chacun de deux noms distincts. La nouvelle branche exige deux phrases de prise de position ciblant chacune un nom différent. Elle ne couvre pas tous les dialogues à plusieurs tours, les reprises ordinales ou deux propositions du même locuteur. Les essais sont locaux, en français, anglais et arabe, sans modèle externe ni arbitre humain indépendant.

## Vérification et reproduction

Les journaux avant et après se trouvent dans `positions`, le correctif dans `positions/guard.patch`. Le vérificateur précédent lit le nouveau résultat des citations imbriquées dans `positions/reserve-apres.jsonl`. Le fichier historique reste intact dans `recit/reserve-apres.jsonl`. Les vérificateurs rejouent le candidat et comparent les entrées avec les journaux enregistrés. Les 1 878 décisions historiques ont été reproduites. Les deux simulations de 42 000 évaluations Mizan ont réussi sans activation de profil.

Depuis la racine extraite, sous shell POSIX avec Python 3.10 ou supérieur, lancer les commandes suivantes.

```sh
echo 'Dina : « La visite est annulée. » Lise : « Le musée est fermé. » Je partage l’avis de Dina. Je réserve mon jugement sur ce que dit Lise.' | python3 -I -B -S voix/lire.py
python3 -I -B -S positions/verifier.py
python3 -I -B -S recit/verifier.py
python3 -I -B -S voix/verifier.py
python3 -I -B -S profondeur13/verifier13.py
python3 -I -B -S essai_mizan.py
```

Les 553 tests des gardes et les 449 tests Mizan et comparateurs ont réussi. Avec pytest installé sur une copie de travail, rejouer les suites ciblées.

```sh
export PYTHONPATH=src ZOR_DIFFUSE=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python3 -B -m pytest -p no:cacheprovider -q tests/test_*guard*.py
python3 -B -m pytest -p no:cacheprovider -q tests/test_mizan*.py tests/test_comparer*.py tests/test_core_local4.py tests/test_reprise_local6.py
```

La priorité suivante est de conserver l’ordre des propositions indépendamment du nom des personnes. Tester ensuite les expressions « la première », « la dernière » et « les deux » en inversant les citations, en ajoutant une troisième proposition et en faisant intervenir deux fois la même personne. Prévoir une réserve rédigée indépendamment.
