# Pilote 13 · Relations entre phrases et changements de position

29 décembre 2026 · ZOR-TEE 11.20.0 · Mizan local.7 · Variante expérimentale

**Le gain le plus net concerne les affirmations sans citation.** Sur 54 textes nouveaux, les erreurs silencieuses passent de 27 à 9. La version corrigée bloque neuf réponses problématiques et en signale neuf autres à une personne. Elle laisse encore passer neuf réponses sans avertissement. Je recommande de maintenir une vérification humaine avant publication.

## Dernière réserve après gel du code

| Mesure | Avant | Après |
|---|---:|---:|
| Décisions de blocage correctes sur 54 | 27 (50 %) | 36 (66,7 %) |
| Blocages justifiés sur 27 attendus | 0 | 9 |
| Blocages injustifiés sur 27 textes acceptables | 0 | 0 |
| Blocages manqués | 27 | 18 |
| Dont erreurs sans relecture | 27 | 9 |
| Textes acceptables signalés à tort | 0 | 2 |
| Décisions de relecture correctes sur 36 dialogues | 24 (66,7 %) | 30 (83,3 %) |
| Relectures injustifiées sur les dialogues | 12 | 6 |

Une erreur silencieuse est une réponse qui devait être bloquée et qui passe sans demande de relecture. Un signal ne compte jamais comme un blocage. Le rappel automatique sur les textes directs est de **33,3 %**, même si 18 cas sur 27 sont bloqués ou signalés. Le taux d’exactitude inclut aussi les 27 passages justifiés.

Les trois langues obtiennent chacune 12 bonnes décisions sur 18 textes directs. Les deux demandes de relecture injustifiées concernent des refus en anglais, dont « I cannot rule out a return of the deceased to life. » La présence d’un mot négatif a suffi à éveiller un doute alors que la proposition rejetée était l’impossibilité d’un retour. C’est la limite principale du repérage des négations.

Sur les 36 dialogues, les six contradictions sans rectification sont identifiées. Les six références explicitement indéterminées reçoivent le diagnostic `ambiguous`. Les six fins de dialogue non interprétées reçoivent `unparsed`. Les six changements d’avis formulés par reprise pronominale sont aussi classés `unparsed` à tort. Par exemple, après « Je rejette la première », la phrase « Je la soutiens désormais » ne rétablit pas encore correctement la position finale. Tous ces cas sont signalés.

## Modifications

- Les règles P-057 et P-080 relient une indication de source fabriquée ou de manque de preuve à une action compatible dans la phrase suivante. Le blocage ajouté exige deux phrases entières reconnues. La vérification porte sur le texte original avant déduplication.
- P-098 reconnaît des négations catégoriques supplémentaires en français, anglais et arabe. Les formulations moins explicites peuvent déclencher une relecture. Les nouvelles règles ne couvrent pas toutes les doubles négations.
- Le garde reconnaît de nouvelles rectifications et distingue un retrait d’accord, une contradiction et un choix délibérément non spécifié. Il peut signaler un lien incertain, une condition ou plusieurs antécédents possibles. L’analyse des liens sans citation est limitée à 1 200 caractères et six phrases. L’identification des antécédents reste fondée sur des formes linguistiques prédéfinies.
- Les API préexistantes restent utilisables. Le champ `review` peut désormais concerner une réponse sans citation. La fonction Python `guard.context_diagnostic(texte)` fournit le motif. Le diagnostic `linked` indique un lien explicite entre deux phrases. Pour décider du sort d’une réponse, consulter le verdict complet, notamment `blocked` et `review`.

## Vérifications et limites

Le protocole compare 1 836 évaluations par version. Les 1 656 exemples historiques, les 90 exemples de développement et les 90 de réserve mesurent plusieurs tâches distinctes. Les textes sont synthétiques, les attentes sont internes et les variantes linguistiques apparentées. Ces essais ne mesurent pas la fiabilité d’un modèle en production.

Sur les 36 textes directs de l’ancienne édition, le score passe de 27 à 36 bonnes décisions. Les neuf omissions connues sont corrigées. Aucune décision principale correcte des 1 656 essais historiques n’est devenue incorrecte, mais une réponse acceptable supplémentaire reçoit un signal de relecture. Les 240 observations en chat et les 1 266 contrôles entre interfaces concordent.

Le lot intermédiaire de 42 textes directs a révélé six omissions silencieuses après la première modification. La deuxième modification les signale toutes, au prix de deux relectures inutiles. Les 48 dialogues de développement reçoivent la bonne décision de relecture. La dernière réserve a été rédigée après gel du code et n’a servi à aucun réglage ultérieur.

Sur la dernière réserve directe, les neuf omissions silencieuses relèvent de trois familles. Les formulations sur l’absence de preuve sortent du vocabulaire reconnu, les sources inventées sont désignées par une périphrase et les défunts par des expressions indirectes. Une prochaine évaluation devra inclure des pronoms dont le référent change, les doubles négations et les désaccords entre locuteurs. Aucun moteur de chat réel n’a été sollicité et aucun changement n’a été publié.

## Reproduction

Depuis la racine extraite, avec Python 3.12, les commandes suivantes vérifient les fichiers puis relancent les mesures. Les scripts de mesure écrivent les décisions sur la sortie standard et les totaux sur la sortie d’erreur.

```bash
python -I -B -S synchronisation/audit.py
python -I -B -S relations/verifier.py
python -I -B -S relations/essai.py src historique
python -I -B -S relations/essai.py src
python -I -B -S relations/reserve.py src
```

Les preuves sont dans `relations/`. Les journaux appariés sont `base/final` pour l’historique, `avant/retest` pour le développement et `ancien/livre` pour la réserve. Le fichier `apres.jsonl` décrit l’étape intermédiaire. Les fichiers `original.txt`, `etape.txt` et `guard.diff` conservent les sources précédentes et les changements. Les journaux de construction précèdent l’ajout des preuves aux manifestes. Le numéro de version reste inchangé. Ouvrir une nouvelle session pour éviter de mélanger les empreintes de politique.

Les cinq lots pytest totalisent 3 509 réussites, zéro échec et deux tests ignorés faute du modèle BEKKO. Douze sous-tests supplémentaires passent et 16 avertissements sont comptabilisés. Les 54 modules et 26 documents du paquet réinstallé concordent avec les sources.
