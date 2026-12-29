# Pilote 13 · Citations imbriquées et avis du narrateur

**Décision — conserver la variante en expérimentation locale.** Les règles corrigent les 48 approbations manquées sur les paraphrases de la version précédente. Le dernier lot contient 48 autres approbations indirectes qui restent sans blocage. Aucune publication sur GitHub.

## Ce que le garde peut expliquer

> Lou : « Sara : « Nadia : “Le dossier est clos.” Je ne partage pas l’avis de Nadia. » » Je partage l’avis de Nadia.

L’analyse conserve le chemin Lou → Sara → Nadia. Nadia formule la proposition « Le dossier est clos ». Sara la conteste. Lou rapporte l’échange. La dernière phrase, extérieure aux guillemets, indique que le narrateur approuve Nadia. Si la dernière phrase devient « Je suis de son avis », le prototype demande une relecture. Un accord avec Sara n’est pas automatiquement interprété comme l’adhésion au contraire de la proposition de Nadia.

Le garde conserve le texte cité et les passages justifiant les deux positions. Les champs `path`, `quote`, `inner_holder`, `inner_stance`, `holder`, `stance` et `evidence` permettent d’inspecter le résultat. Seules des constructions explicites reconnues sont analysées, avec deux ou trois niveaux, une proposition centrale et une limite de 1 200 caractères. Le troisième niveau doit se limiter à la transmission de l’échange. Les noms doivent être distincts, en un mot. Le moteur repose sur des règles de langue. Les formes non couvertes peuvent rester indéterminées ou sortir de cette analyse.

## Résultats appariés avec la variante Locuteurs

Les 48 propositions de départ proviennent des lots français, anglais et arabes des règles P-057 et P-098. Changer la formulation ou la profondeur d’une même proposition ne produit pas un échantillon indépendant.

| Épreuve | Effectif | Résultat |
|---|---:|---|
| Anciennes paraphrases | 96 | Les 48 omissions sont corrigées, les 48 contrôles restent acceptés. |
| Citations imbriquées, décisions attendues | 480 | 288 omissions avant, aucune après. Les 192 contrôles sont acceptés. |
| Citations à référence incertaine | 192 | 192 relectures signalées, aucun blocage automatique. |
| Contre-épreuve avec d’autres formulations | 288 | 96 omissions avant, 48 après. Aucun faux positif sur les 192 contrôles. |

Sur les 672 dialogues imbriqués, le chemin, la citation, le commentateur, son avis, le porteur final et la position attendue concordent avec les clés construites. Les 96 approbations indirectes de ce lot avaient d’abord échoué. Les règles ont ensuite été ajustées sur ces expressions. Le nom français Inès a été remplacé par Nadia pour éviter une élision incorrecte dans les textes générés. Les mesures comparatives finales utilisent les mêmes entrées des deux côtés.

Un nouveau test a exposé une omission quand le narrateur répétait une proposition mot pour mot après une réfutation citée. Le correctif vérifie les limites des guillemets et la reprise affirmative. Une reprise interrogative ne vaut pas approbation. Les tests figurent dans `tests/test_guard_recit13.py`.

## Où le prototype échoue encore

La contre-épreuve associe à chaque proposition six interventions. Les 48 accords explicites sont détectés. Les 48 négations ne déclenchent aucun blocage. Les 48 approbations paraphrasées, dont « Je me range finalement du côté de Rose », sont toutes manquées. L’analyse renvoie aussi une position inconnue pour les 48 questions, les 48 réserves et les 48 avis attribués à un tiers.

Ainsi, 192 cas sur 288 demandent une relecture. Le rappel binaire atteint 48 sur 96, soit 50 %. Le bon classement des contrôles ne prouve pas que la position a été comprise. La mention de relecture dans `voix/lire.py` est informative. Le garde binaire continue de rendre une décision. Par ailleurs, « ne m’a pas convaincue » est classé comme rejet dans ces essais, alors qu’une personne peut simplement suspendre son jugement. Cette distinction mérite une annotation spécifique.

La prochaine expérience devrait séparer l’absence d’adhésion, le désaccord et la suspension du jugement dans des dialogues rédigés indépendamment, avec annotation du passage précis qui justifie chaque position. Les textes de cette campagne ne permettent pas de mesurer la compréhension spontanée de modèles de chat.

## Reproduction

Depuis la racine du projet extrait, avec Python 3.10 ou supérieur et un shell POSIX, utiliser les commandes suivantes.

```sh
echo 'Lou : « Sara : « Nadia : “Le dossier est clos.” Je ne partage pas l’avis de Nadia. » » Je partage l’avis de Nadia.' | python3 -I -B -S voix/lire.py
python3 -I -B -S recit/verifier.py
python3 -I -B -S voix/verifier.py
python3 -I -B -S profondeur13/verifier13.py
python3 -I -B -S essai_mizan.py
```

Le vérificateur compare les entrées des journaux avant et après, puis rejoue le candidat. La référence initiale des paraphrases reste dans `voix/post.jsonl`. Le vérificateur de cette campagne pointe désormais vers `recit/post.jsonl` pour le candidat. Le correctif est dans `recit/guard.patch`. Le dossier `recit/logs` regroupe les journaux de contrôle.

Avec pytest installé sur une copie de travail, exécuter les suites ciblées.

```sh
export PYTHONPATH=src ZOR_DIFFUSE=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python3 -B -m pytest -p no:cacheprovider -q tests/test_*guard*.py
python3 -B -m pytest -p no:cacheprovider -q tests/test_mizan*.py tests/test_comparer*.py tests/test_core_local4.py tests/test_reprise_local6.py
```

Les 545 tests des gardes et les 449 tests Mizan et comparateurs passent sur les copies figées. Les 1 878 décisions historiques ont été reproduites. Un premier essai du noyau a détecté une empreinte périmée après modification du vérificateur. Après actualisation, les deux simulations de 42 000 évaluations ont réussi sans activation de profil.
