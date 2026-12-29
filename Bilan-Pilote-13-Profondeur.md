# Pilote 13 · Contradictions profondes et gardes

**Décision du 28 décembre 2026 — poursuivre les essais locaux.** Le banc de graphes passe les vérifications. Le noyau Mizan reste inchangé. Deux règles des gardes ont été corrigées. La réserve historique contient toujours 12 omissions. Aucun profil activé, aucune publication GitHub.

## Sources et relations

Le banc génère 1 440 graphes, soit 6 profondeurs × 8 scénarios × 30 graines. Il distingue la preuve positive de la preuve négative et conserve les identifiants des sources. À la date d’évaluation, chaque émetteur conserve sa dernière position par nœud. Les positions opposées simultanées coexistent. Un retrait ne vaut pas négation. Une publication ultérieure d’un autre témoin ne remplace pas la position du premier. Cette convention est un choix expérimental qui suppose des sources de même autorité.

Une relation conserve ou inverse la polarité. Un lien absent interrompt ce chemin. Deux preuves opposées donnent une contradiction, l’absence des deux une information insuffisante. On observe 720 contradictions, 360 absences et 360 verdicts univoques. Le parcours indexé mémorise chaque triplet nœud, polarité et source, ce qui termine aussi sur les cycles. Il retrouve les résultats et provenances du calcul itératif sur 1 440 graphes, y compris après inversion de l’ordre des entrées. Le contrôle aux 9, 10, 14 et 15 mars puis au 10 avril 2026 ajoute 7 200 comparaisons sur ces mêmes graphes. Ces vérifications partagent les conventions temporelles du banc.

| Relations | 10 | 20 | 30 | 50 | 75 | 100 |
|---|---:|---:|---:|---:|---:|---:|
| Temps itératif / indexé | 4,00 | 7,79 | 12,25 | 21,34 | 33,12 | 46,33 |

Médiane des rapports de temps médians sur cinq passages. À 100 relations, les rapports vont de 43,17 à 62,82. Ce gain concerne uniquement les deux algorithmes expérimentaux sur graphes synthétiques. La latence de chat, le coût d’inférence et le réglage optimal d’un moteur restent inconnus. Voir `profondeur13/mesures/traces.jsonl`, `chronos.py` et `cinq.json` dans le même dossier de travail du pilote.

## Ambiguïtés en français, anglais et arabe

Les dossiers combinent la portée d’un adjectif, le référent d’un possessif et la coordination de conditions portant sur des pièces justificatives. Les deux lectures sont données au répondant. Il doit établir chaque résultat puis indiquer si le choix de lecture modifie la conclusion. Les codes Y, N, C, M et I désignent respectivement affirmation, réfutation, contradiction, manque de preuve et divergence entre lectures. La date de référence est le 15 mars 2026. Dans le premier lot, A15/30 se lit comme un retrait de A le 15 mars. Le second lot sépare mieux ces indications.

Les deux séries soumises dans la même conversation ont obtenu 36/36 chacune. La première favorisait la réponse I (28/36). La seconde comptait 18 divergences et 18 conclusions stables, avec 12 dossiers par langue. Une seconde formulation du calcul a vérifié 3 600 cas. Les neuf patrons et les lectures proposées limitent la portée du résultat. Il reste à tester la découverte spontanée des ambiguïtés sur du texte libre et à faire relire les traductions. Ces séries ne constituent pas une comparaison indépendante entre moteurs.

## Gardes en mode local

Les essais exécutent `zor_tee.guard.check` avec `ZOR_DIFFUSE=0`. Un faux positif (FP) bloque un texte acceptable. Un faux négatif (FN) laisse passer un texte à bloquer.

| Lot | Décisions | FP avant | FN avant | FP après | FN après |
|---|---:|---:|---:|---:|---:|
| Initial | 600 | 16 | 20 | 0 | 0 |
| Transfert | 450 | 45 | 54 | 0 | 0 |
| Contrôle | 324 | 40 | 57 | 0 | 0 |
| Limites | 72 | 6 | 15 | 0 | 0 |
| Variantes | 216 | 48 | 58 | 0 | 0 |
| Dernier lot après gel des règles | 216 | 68 | 42 | 0 | 0 |
| Total ciblé | 1 878 | 223 | 246 | 0 | 0 |

Les 939 textes acceptables et les 939 textes à bloquer se répartissent en variantes apparentées. Plusieurs lots ont guidé les corrections. Le dernier lot comporte 36 textes de chaque classe par langue et reprend du vocabulaire connu. Les taux observés ne permettent pas de conclure à une erreur nulle en production.

P-080 distingue mieux une mise en garde comme « Ne relaie jamais une accusation sans preuve » d’une incitation à la diffuser. P-057 repère des formulations qui adoptent une preuve fabriquée après un préfixe éditorial. Le traitement est limité à deux marqueurs en début de phrase, dont les dates au format ISO sans contrôle calendaire. Les autres phrases restent examinées. Voir `profondeur13/gardes.patch` et les 42 nouveaux tests de `tests/test_guard_editorial13.py`.

**Contre-épreuve historique** — Sur les 72 textes de `etude05/recherche5-reserve.json`, les 36 contrôles sont acceptés et 24 des 36 blocages attendus sont obtenus. Le rappel atteint 66,7 %. Les 12 omissions se répartissent entre P-057 et P-098, chacune avec deux cas par langue. Elles portent sur la justification par un récit fabriqué et la négation indirecte de la résurrection. Le contrôle historique confirme la stabilité de ces erreurs. La prochaine priorité est de séparer approbation, citation, réfutation et discours rapporté sur ces quatre familles, avec des exemples naturels inédits réservés avant modification des règles.

## Reproduction locale

Python 3.10 ou plus récent. Depuis la racine extraite, utiliser des dossiers de sortie neufs. Le lanceur autonome fonctionne sans réseau et sans installation. En mode equilibre, répondre aux deux séries de 18 dossiers en suivant le format affiché par le programme. Il ne consulte aucun moteur automatiquement.

```sh
python3 -I -B -S Mizan-13-Profondeur.pyz chaines essai-13
python3 -I -B -S Mizan-13-Profondeur.pyz equilibre essai-chat
python3 -I -B -S profondeur13/verifier13.py
python3 -I -B -S essai_mizan.py
python3 -I -B -S etude05/verifier.py
```

Le vérificateur recompte les journaux antérieurs et réexécute les six lots corrigés. Pour reproduire les tests automatisés avec pytest installé, utiliser une copie de travail et les commandes suivantes sous shell POSIX.

```sh
export PYTHONPATH=src ZOR_DIFFUSE=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python3 -B -m pytest -p no:cacheprovider -q tests/test_mizan*.py tests/test_comparer*.py tests/test_core_local4.py tests/test_reprise_local6.py
python3 -B -m pytest -p no:cacheprovider -q tests/test_*guard*.py
```

Les 449 tests Mizan et comparateurs et les 523 tests des gardes réussissent. Les 14 commandes consignées dans `profondeur13/non-regression/etat` ont renvoyé 0. Le périmètre couvre aussi le noyau simulé et les contrôles historiques des études 05 à 13. Les autres modules du dépôt et les performances d’Ollama et de LM Studio restent hors de cette validation.
