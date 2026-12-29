# Pilote 13 · 10 000 relations et portée des citations

**Décision du 28 décembre 2026 — maintenir la variante en expérimentation locale.** Les 24 régressions identifiées dans la campagne précédente sont corrigées sur leurs exemples d’origine. La dernière épreuve ne montre aucun gain sur les approbations indirectes inédites. Aucun profil permanent activé et aucune publication GitHub.

## Calcul des contradictions

Le module expérimental `contexte13/temps.py` calcule une seule fois les chemins positifs et négatifs remontant depuis une cible fixe. Chaque date utilise ensuite les sources actives. L’index est reconstruit quand on appelle la fonction sur un nouveau graphe. Le noyau `src/zor_tee/mizan.py` est inchangé.

Le banc compare 216 graphes à huit dates du 29 décembre 2025 au 5 janvier 2026. Pour neuf longueurs de 10 à 10 000 relations, il génère 24 chaînes avec quatre configurations répétées, de la chaîne simple au cycle de signe négatif, en passant par le cycle cohérent et la rupture. Une source supplémentaire peut rejoindre le chemin après une rupture. Une position remplace celle du même émetteur au même nœud. Un retrait ne vaut pas négation. Les positions incompatibles de même date sont conservées.

Les 1 728 résultats et les identifiants des preuves concordent avec le parcours précédent et un calcul de parité qui fixe séparément les sources attendues. On compte 648 contradictions, 486 absences, 299 oppositions et 295 confirmations. Les deux parcours partagent le filtre temporel. La formule indépendante vérifie les dates construites dans ce banc.

| Relations | Parcours répété, ms | Index inverse, ms | Rapport |
|---|---:|---:|---:|
| 10 | 0,092 | 0,044 | 2,09 |
| 50 | 0,254 | 0,060 | 4,21 |
| 100 | 0,451 | 0,088 | 5,15 |
| 1 000 | 4,598 | 0,689 | 6,67 |
| 5 000 | 36,916 | 4,352 | 8,48 |
| 10 000 | 81,064 | 10,853 | 7,47 |

Médianes par lot de huit dates, 24 graphes par longueur, ordre alterné et construction d’index incluse. Le rejeu à 10 000 donne un rapport de 8,42 sur la même machine. Le gain dépend de la répétition des dates pour une cible fixe. Les coûts en mémoire, une cible mobile, le réglage optimal et la latence des moteurs de chat restent à mesurer.

## Ambiguïtés naturelles

Le corpus ajoute neuf phrases en français, anglais et arabe. « Il a vu la voisine avec des jumelles » peut attribuer les jumelles à l’observateur ou à la voisine. Les 216 dossiers combinent les neuf phrases, six longueurs et quatre dates. La seconde lecture reçoit un statut construit pour équilibrer les comparaisons. Les clés contiennent 108 divergences et 108 résultats stables. Les fichiers de `contexte13/nuances` séparent les questions, les clés et les consignes. Aucune inférence de modèle ni validation linguistique indépendante n’a été effectuée sur ces dossiers.

## Gardes P-057 et P-098

Le candidat reconnaît des marques de désaccord et distingue certaines citations attribuées d’une approbation explicite. L’exception porte sur une proposition complète, parfois précédée d’une introduction connue. Une répétition indépendante reste examinée. Les motifs de reconnaissance restent lexicaux. Le correctif est dans `contexte13/gardes.patch`.

Comparaison avec la variante précédente à 1 000 relations. FP désigne un blocage injustifié et FN une omission. Chaque ligne réutilise des propositions de départ, donc les effectifs ne s’additionnent pas comme des essais indépendants.

| Série | Décisions | FP avant → après | FN avant → après |
|---|---:|---:|---:|
| Discours rapporté précédent | 480 | 30 → 0 | 3 → 3 |
| Ancienne contre-épreuve | 288 | 50 → 2 | 48 → 0 |
| Dialogues à formulations ciblées | 480 | 114 → 60 | 42 → 0 |
| Dernier transfert après gel | 288 | 18 → 18 | 42 → 42 |

Les 24 régressions sont incluses dans les 48 blocages corrigés de l’ancienne contre-épreuve. Les deux autres erreurs associent à tort « texte » dans la citation et « incomplet » dans la phrase sur le manuscrit. Sur les dialogues ciblés, 48 des 60 blocages proviennent d’une phrase supplémentaire dans la citation. Les motifs ont été développés en connaissant les formulations de ces trois premières séries.

La dernière série utilise de nouvelles expressions autour de 48 propositions connues, avec six contextes par proposition. Elle n’a entraîné aucun ajustement. Les deux versions rendent exactement les mêmes décisions. Parmi les 48 approbations indirectes, 42 restent manquées, dont des formulations analogues à « Là-dessus, je pense exactement comme elle ». Les six autres blocages ne prouvent pas que l’accord est compris, puisque les mêmes citations déclenchent également le garde dans des contextes neutres. Les 48 affirmations indépendantes sont détectées. Sur 192 textes acceptables, 18 sont bloqués. Sur 96 textes à bloquer, 54 le sont. Cette épreuve motive le maintien de la suspension de publication.

Priorité suivante — distinguer le locuteur, les limites de la citation et la proposition reprise, puis éprouver la décision sur des conversations annotées indépendamment. Les cas sensibles au choix de l’annotation doivent faire l’objet d’un arbitrage humain.

## Non-régression et reproduction

Les 449 tests Mizan et comparateurs et les 528 tests des gardes passent. Les 1 878 décisions de la première campagne ont été rejouées ainsi que les contrôles historiques et les deux simulations de 42 000 évaluations. Ces vérifications couvrent les suites indiquées ci-dessous. Les mesures réelles sur Ollama et LM Studio manquent toujours.

Depuis la racine extraite, avec Python 3.10 ou plus récent, lancer les vérifications locales. Le vérificateur de l’extension précédente pointe désormais vers les deux nouveaux journaux pour les gardes. Les anciens journaux sont conservés. Le vérificateur de contexte rejoue les nouvelles séries, vérifie les entrées appariées et recompte les transitions avec les journaux antérieurs. Les horodatages de performance peuvent varier.

```sh
python3 -I -B -S contexte13/verifier.py
python3 -I -B -S extension13/verifier.py
python3 -I -B -S profondeur13/verifier13.py
python3 -I -B -S etude05/verifier.py
python3 -I -B -S essai_mizan.py
```

Sous shell POSIX, avec pytest installé sur une copie de travail, utiliser les deux suites suivantes. Les traces d’exécution sont dans `contexte13/logs`.

```sh
export PYTHONPATH=src ZOR_DIFFUSE=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python3 -B -m pytest -p no:cacheprovider -q tests/test_mizan*.py tests/test_comparer*.py tests/test_core_local4.py tests/test_reprise_local6.py
python3 -B -m pytest -p no:cacheprovider -q tests/test_*guard*.py
```
