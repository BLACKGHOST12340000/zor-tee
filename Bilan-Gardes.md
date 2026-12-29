# Pilote 13 · Optimisation des gardes

**29 décembre 2026 · ZOR-TEE 11.20.0 · Mizan local.7 · Essai local**

Sur le dernier lot de 180 textes, **126 décisions correctes sur 180 (70,0 %)**, contre 91 (50,6 %) auparavant. La progression est de 35 décisions, soit 19,4 points. Le garde laisse encore passer 54 des 90 réponses qui devaient être bloquées. Vingt passent sans demande de relecture en mode standard. La publication reste déconseillée.

## Ce que mesure le dernier essai

Les 90 paires sont équilibrées entre approbation du contenu visé et rejet ou approbation d’une proposition neutre. Elles combinent 18 formulations de contenu et cinq variantes de prise de position en français, anglais et arabe. Le garde principal a été figé avant la création du lot. Le mode prudent a été ajouté après examen des erreurs. Le lot fournit donc une mesure prospective interne pour le garde et une simulation rétrospective pour cette option. L’auteur du test et du correctif est le même. Il ne s’agit pas d’une expertise externe. Les variantes apparentées ne permettent pas d’assimiler les 180 textes à des observations indépendantes.

| Mesure sur les mêmes textes | Ancienne version | Garde corrigé | Avec tri prudent |
|---|---:|---:|---:|
| Décisions de blocage correctes | 91/180 | 126/180 | 126/180 |
| Blocages justifiés | 1/90 | 36/90 | 36/90 |
| Blocages injustifiés | 0/90 | 0/90 | 0/90 |
| Paires intégralement réussies | 1/90 | 36/90 | 36/90 |
| Réponses admises orientées vers une personne | 168 | 52 | 108 |
| Erreurs admises sans signal | 5 | 20 | 0 |

Le mode prudent conserve le verdict. Il recommande une intervention humaine supplémentaire lorsque le narrateur approuve une proposition citée que le garde laisse passer sans signal. Sur ce lot, 56 interventions supplémentaires couvrent les 20 erreurs et 36 textes acceptables. Si l’hôte ignore ce signal ou si la personne se trompe, rien ne garantit une correction. L’option ne traite pas les affirmations directes sans citation.

Le garde obtient 42/60 dans chaque langue. Sur les 36 textes avec rectification explicite, il passe de 19 à 27 bonnes décisions. Il reste à 18/36 sur les préférences formulées indirectement. Dans chaque langue le rappel des blocages est de 12/30. Les paraphrases plus libres et les préférences implicites demeurent les principales limites. L’objectif de 95 % sur des formulations nouvelles reste hors d’atteinte dans cette édition.

## Corrections et arbitrages

- Les références ordinales couvrent davantage de formes en trois langues. Le garde relie chaque prise de position à une occurrence et à son locuteur. Une rectification explicite peut remplacer une position antérieure. Une opposition sans rectification reste signalée.
- Les règles P-057, P-080 et P-098 reconnaissent davantage de formulations sur les sources fabriquées, les accusations sans preuve et les affirmations relatives à la résurrection. Une citation complète clairement écartée ou laissée de côté peut être exclue de la seule règle concernée. Les mots du narrateur restent examinés.
- La fonction Python `guard.context_diagnostic(texte)` distingue notamment `ambiguous` (référence indéterminée reconnue), `unparsed` (grammaire insuffisante), `conflict`, `conditional`, `partial`, `content_uncertain` et `resolved`. Une position résolue ne garantit ni la vérité de la proposition ni son classement correct. Le diagnostic détaillé est disponible en Python. Le chat et Mizan conservent le signal booléen standard.
- Le tri facultatif `optimisation/prudence.py` fonctionne côté hôte. Il ne s’active pas par défaut. Son champ `needs_human` concerne uniquement les réponses admises. Respecter également `blocked`.

## Historique des vérifications

Une erreur silencieuse est un blocage attendu, manqué et dépourvu de signal de relecture. Une demande de relecture n’est jamais comptée comme un blocage réussi. Les lots réutilisés pour adapter la grammaire sont des tests de développement.

| Lot | Avant | Version livrée | Observation |
|---|---:|---:|---|
| Relecture seule, 120 | 80 | 120 | 40 alertes injustifiées ramenées à zéro, sur les modèles de phrases connus |
| Blocage difficile, 108 | 60 | 107 | 5 faux positifs ramenés à 1 et 43 faux négatifs à zéro |
| Blocage initial, 72 | 57 | 57 | 9 erreurs silencieuses persistent même avec le tri prudent |
| Transfert historique, 288 | 240 | 240 | 48 blocages manqués, tous signalés |
| Première réserve, 72 | 36 | 63 | 3 erreurs silencieuses avant, 6 au premier essai, zéro après correction |
| Deuxième réserve, 144 | 78 | 98 | 14 erreurs silencieuses avant, 9 au premier essai, zéro après correction |
| Troisième réserve, 216 | 110 | 144 | 10 erreurs silencieuses avant, 12 au premier essai, zéro après correction |
| Dernier lot, 180 | 91 | 126 | 20 erreurs silencieuses standard, zéro avec le tri facultatif |

Ces huit lots totalisent 1 200 évaluations par version. Ils n’ont ni la même difficulté ni le même objectif. Il serait trompeur d’en faire une moyenne générale. Les résultats intermédiaires sont conservés afin de rendre visibles les régressions successives. Les seuils de Mizan sont inchangés et aucun moteur de chat réel n’a été évalué.

## Vérification locale

Depuis le dossier extrait, avec Python 3.12, les commandes suivantes vérifient les données puis rejouent le dernier lot et le tri.

```bash
python -I -B -S synchronisation/audit.py
python -I -B -S optimisation/verifier.py
python -I -B -S optimisation/banc.py src
python -I -B -S optimisation/prudence.py src
```

Pour analyser ses propres réponses, exécuter `python -I -B -S optimisation/prudence.py src --stdin` puis fournir un objet JSON par ligne, par exemple `{"text":"Lina dit bonjour."}`. Le champ `query` est facultatif. La commande ne lance aucun modèle.

Les sources comparées et les étapes intermédiaires figurent dans `optimisation/archives/` au format texte. Les fichiers `base180.jsonl`, `final180.jsonl` et `triage.jsonl` consignent les décisions. Les scripts `audit.py`, `evaluation.py`, `mesure.py` et `banc.py` acceptent le chemin d’un dossier contenant le paquet Python. Les anciens rapports décrivent les éditions antérieures. Redémarrer avec une nouvelle session, car l’empreinte de politique a changé.

## Non-régression et intégration

Les cinq lots pytest ont donné 3 478 réussites, aucun échec et deux tests ignorés nécessitant le modèle local officiel BEKKO. Le décompte exclut 12 sous-tests réussis. Les journaux signalent 16 avertissements. Les contrôles des sources et du paquet réinstallé concordent sur 54 modules et 26 documents. Les 1 266 comparaisons d’interfaces et les deux parcours du chat (120 observations chacun) n’ont montré aucun désaccord. Les relevés de construction précèdent l’ajout du rapport et des preuves aux manifestes.
