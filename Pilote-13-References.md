# Pilote 13 · Références contextuelles et évolution des avis

**Décision — conserver la variante en essai local.** Le nouveau traitement suit individuellement les propositions et leurs reprises explicites. La contre-épreuve montre qu’une décision binaire correcte peut masquer une attribution erronée. Publication GitHub suspendue.

## Exemples de décisions

> Lou : « Le dossier est complet. La visite est confirmée. » Yara : « Le musée est ouvert. » Je rejette la première. J’approuve la seconde. Je réserve mon jugement sur cette dernière.

Dans la convention de cet exercice, la première et la seconde sont deux propositions de Lou. La dernière est celle de Yara. En conversation libre, « cette dernière » pourrait aussi désigner la proposition mentionnée juste avant ou une personne. Le prototype utilise l’ordre des propositions citées. Il ne sait pas départager toutes ces lectures.

> Lou : « Le dossier est complet. » Lou : « La visite est confirmée. » Moi : J’approuve la première. Nora : Je rejette la première. Moi : Je rejette la première.

L’avis de Nora ne modifie pas celui du narrateur. La contradiction apparaît à la troisième intervention du narrateur et de Nora réunis, quand le narrateur revient sur sa première prise de position. Une rectification explicite telle que « Je corrige : je rejette la première » remplace l’avis antérieur en conservant sa trace.

Le champ `propositions` conserve le numéro, l’auteur, la citation, le contenu analysé et la position actuelle du narrateur. Les champs `events` et `contrasts` conservent les étapes, leurs auteurs et les changements. L’identifiant est local à un texte. Pour rejouer plusieurs interventions, transmettre la transcription complète avec le nom de chaque intervenant. Une phrase d’avis sans étiquette est attribuée au narrateur.

## Les cinq capacités évaluées

| Besoin | Traitement et limite |
|---|---|
| Première, seconde, dernière | Numéro d’apparition dans la liste des propositions citées. « Seconde » et « dernière » divergent dès qu’il y en a trois. |
| Même locuteur | Deux citations du même auteur ou plusieurs phrases dans une citation reçoivent des numéros différents. Les introductions reconnues sont rattachées à leur proposition. |
| Accord partiel ou conditionnel | Le statut partiel ou conditionnel est conservé et la condition est enregistrée. Le programme ne vérifie pas sa réalisation et demande une relecture. |
| Changements successifs | Une correction marquée remplace la position précédente. L’historique reste consultable. |
| Contradictions réparties | Un accord et un rejet explicites du même auteur sur le même numéro créent un conflit jusqu’à correction. Les avis de deux personnes différentes restent séparés. |

Le traitement est limité à six propositions, seize actes de position et 1 200 caractères. Les citations précèdent les avis. Les règles portent sur des formulations bornées en français, anglais et arabe. Elles ne comparent pas le sens de deux propositions différentes pour déduire une contradiction logique. Les noms d’intervenants doivent être stables. Le prototype ne conserve pas de mémoire entre appels.

## Résultats

Les variantes reprennent 48 propositions de fond et sont corrélées. Les clés sont construites pour le banc local. Elles n’ont pas reçu de validation linguistique indépendante.

- **Deux propositions, 1 344 dialogues.** Les 1 344 attributions et indicateurs de relecture correspondent aux attentes sur ce lot de développement. Sur les 768 décisions binaires attendues, les 60 faux positifs et 252 omissions initiaux sont corrigés. Les 576 autres cas comprennent 192 accords partiels, 192 accords conditionnels et 192 conflits. Ils sont tous signalés pour relecture. Le garde binaire bloque encore 72 de ces cas. Aucun verdict correct ou incorrect ne leur est attribué.
- **Ancienne contre-épreuve, 288 textes.** Les 96 reprises ordinales sont résolues et les 48 omissions correspondantes sont corrigées. Les 96 paraphrases libres restent à relire, dont 48 omissions binaires.
- **Trois propositions, 864 dialogues.** Après correction des introductions placées au milieu des citations, 720 attributions sont conformes, dont 288 cas partiels ou conflictuels. Les 432 décisions explicites évaluables sont correctes. Les 144 paraphrases libres restantes ne donnent aucune attribution complète. Sur ces 144 cas le garde binaire déclenche 48 blocages attendus et 12 injustifiés. Le lot a servi au réglage.

## Contre-épreuve par paires

Sur les 144 paraphrases libres, seule la référence change entre « seule la proposition du milieu me convainc » et « seule la première proposition me convainc », avec les équivalents anglais et arabes. Les locuteurs, les citations et leur ordre restent fixes.

Le verdict aurait dû basculer dans 96 paires. Il n’a basculé dans aucune. Dans 48 autres paires, le maintien était attendu. La variante visant la première proposition compte **54 faux positifs et 42 omissions**. Ces résultats interdisent de conclure que le garde comprend une référence sur la seule base d’un blocage attendu.

Le lanceur `voix/lire.py` affiche `recommendation` avec les valeurs `relire`, `autoriser` ou `bloquer`. Quand `review` est vrai, la recommandation de relecture prévaut dans cet affichage. L’API binaire `guard.check` reste inchangée dans son contrat. Son champ `blocked` peut diverger de la recommandation. Un intégrateur doit traiter explicitement les dossiers à relire.

## Reproduire

Dans le dossier extrait, avec Python 3.10 ou supérieur et un shell POSIX, lancer les commandes suivantes.

```sh
echo 'Lou : « Il pleut. Il neige. » Yara : « Il fait froid. » Je rejette la première. J’approuve la seconde. Je réserve mon jugement sur cette dernière.' | python3 -I -B -S voix/lire.py
python3 -I -B -S references/verifier.py
python3 -I -B -S references/contrepreuve.py > paires-rejouees.jsonl
cmp paires-rejouees.jsonl references/paires.jsonl
python3 -I -B -S positions/verifier.py
python3 -I -B -S profondeur13/verifier13.py
python3 -I -B -S essai_mizan.py
```

Les journaux JSONL, le correctif et les mesures sont dans `references`. La trace antérieure `positions/t1.jsonl` est préservée. Le vérificateur de cette série utilise désormais `references/t1.jsonl` pour la variante et vérifie les numéros et passages justificatifs en plus des anciens contrôles nominatifs.

Avec pytest installé, sur une copie de travail, exécuter les suites ciblées.

```sh
export PYTHONPATH=src ZOR_DIFFUSE=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python3 -B -m pytest -p no:cacheprovider -q tests/test_*guard*.py
python3 -B -m pytest -p no:cacheprovider -q tests/test_mizan*.py tests/test_comparer*.py tests/test_core_local4.py tests/test_reprise_local6.py
```

Les 565 tests des gardes et 449 tests Mizan et comparateurs passent. Le rejeu des 1 878 décisions historiques est conforme. Aucun moteur externe ni profil permanent activé.
