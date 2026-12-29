# Pilote 13 · Qui parle, que cite-t-on et qui approuve ?

**Décision du 28 décembre 2026 — garder cette variante en expérimentation locale.** Les nouvelles règles corrigent les erreurs connues sur les citations attribuées à Samira. Les formulations indirectes inédites restent le principal point faible. Aucun envoi sur GitHub, aucun modèle externe sollicité.

## Lire une décision

> Maya : « Le dossier est clos. » Lina : « Le dossier reste ouvert. » Nora partage l’avis de Maya.

Le prototype attribue « Le dossier est clos » à Maya. Il identifie Nora comme la personne qui partage cet avis. La position du narrateur demeure non établie. Si la dernière phrase devient « Je partage l’avis de Lina », le narrateur prend position pour la deuxième affirmation. Avec « Je suis de son avis », la référence reste ouverte.

La fonction `speech_context` dans `src/zor_tee/guard.py` conserve les citations originales, leur auteur, la proposition extraite, la personne visée par la reprise, le porteur de la position et le passage justificatif. Le champ `stance` exprime le rapport du narrateur à la proposition. Il peut indiquer un accord, un rejet, une prise de position rapportée ou une indétermination. Le champ `holder` permet notamment de distinguer un accord attribué à un tiers d’un accord du narrateur.

L’analyse reconnaît des constructions ciblées en français, anglais et arabe, avec au maximum deux citations nommées. La limite est de 1 200 caractères pour ce nouvel analyseur. Une citation composée de plusieurs phrases requiert une introduction reconnue. Une structure non reconnue ne procure aucune nouvelle exception. Les contrôles de fond P-057 et P-098 continuent à examiner les propositions. Le code ne prouve ni la véracité des citations ni les convictions réelles de leurs auteurs.

## Comparaison avec le Pilote 13 précédent

| Série | Décisions évaluables | Faux positifs avant → après | Omissions avant → après |
|---|---:|---:|---:|
| Reprise du lot Samira | 288 | 18 → 0 | 42 → 0 |
| Deux personnes citées, ordre inversé | 384 | 36 → 0 | 84 → 0 |
| Changement d’avis et contraste explicite | 192 | 0 → 0 | 96 → 0 |
| Paraphrases inédites | 96 | 0 → 0 | 48 → 48 |

Les séries réemploient 48 propositions connues et des formulations apparentées. Les résultats ne sont pas des estimations de fréquence en production. Les journaux conservent les entrées appariées et les mesures des deux versions. Le premier lot et plusieurs patrons ont servi à la mise au point. La dernière épreuve emploie trois formulations nouvelles, une par langue, avec permutation de la cible.

**Attribution et fidélité.** Sur les 480 dialogues à deux voix, 384 ont une réponse binaire attendue. Les 96 autres laissent deux antécédents possibles au pronom. Les 480 sorties conservent les citations complètes et identifient correctement le porteur, la cible et la position attendus, y compris les valeurs indéterminées. La comparaison littérale de la proposition extraite à toute la citation donne 444/480. Dans les 36 écarts, l’extraction écarte une introduction, par exemple « Voici ma conclusion ». Le champ `quote` garde la version intégrale. La distinction entre introduction et contenu n’a pas été arbitrée par un évaluateur indépendant.

**Cas ambigus.** Sur les 96 reprises pronominales ambiguës, le module laisse la cible ouverte. La décision binaire du garde bloque néanmoins 12 textes et en accepte 84. Aucune de ces décisions n’est comptée comme correcte ou incorrecte. Le champ `review` du lanceur signale ces cas pour relecture. Il ne remplace pas automatiquement le verdict du garde.

**Limite de généralisation.** Les 192 sélections et révisions explicites obtiennent la cible attendue. Pour les 96 paraphrases inédites, dont « Après réflexion, c’est Aïcha qui me convainc », aucune attribution complète n’est obtenue. Le garde laisse tout passer. Les 48 textes acceptables sont donc autorisés sans que leur sens ait été établi. Les 48 autres sont des omissions. Les séries historiques conservent aussi leurs limites, notamment 60 faux positifs dans les dialogues ciblés du précédent pilote.

## Reproduction locale

Depuis la racine extraite avec Python 3.10 ou supérieur, en shell POSIX, essayer un dialogue puis rejouer les trois campagnes.

```sh
echo 'Maya : « Le dossier est clos. » Lina : « Le dossier reste ouvert. » Nora partage l’avis de Maya.' | python3 -I -B -S voix/lire.py
python3 -I -B -S voix/verifier.py
python3 -I -B -S contexte13/verifier.py
python3 -I -B -S extension13/verifier.py
python3 -I -B -S profondeur13/verifier13.py
```

Le vérificateur rejoue le candidat et compare les textes aux anciennes traces. Dans le vérificateur de contexte, seul le chemin de la nouvelle mesure Samira change. La trace antérieure reste disponible dans `contexte13/fin.jsonl`. Les changements du garde figurent dans `voix/guard.patch`. Le dossier `voix/logs` contient les résultats de vérification.

Les 537 tests des gardes et les 449 tests de Mizan et de ses comparateurs passent. Le rejeu des 1 878 décisions historiques est conforme. Avec pytest installé sur une copie de travail, reproduire les suites ciblées.

```sh
export PYTHONPATH=src ZOR_DIFFUSE=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python3 -B -m pytest -p no:cacheprovider -q tests/test_*guard*.py
python3 -B -m pytest -p no:cacheprovider -q tests/test_mizan*.py tests/test_comparer*.py tests/test_core_local4.py tests/test_reprise_local6.py
```

**Priorité suivante.** Faire annoter séparément le locuteur, les limites de la citation, le porteur de l’avis et le degré de certitude sur des échanges libres. Séparer les familles de paraphrases avant le développement. Mesurer le taux de cas à relire avec les erreurs de blocage et les omissions. La validation courante reste limitée à des essais locaux sur textes construits.
