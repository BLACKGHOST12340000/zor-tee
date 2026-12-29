# Pilote 04 · Portée des affirmations dans P-098 et liaison MIZAN

**Décision proposée — conserver cette version en expérimentation.** Le pilote 04 réduit les acceptations contraires aux attentes sur la famille étudiée. Les formulations nouvelles montrent encore une généralisation incomplète. Le seul changement de production depuis le pilote 02 concerne src/zor_tee/guard.py. Aucun changement des paramètres du modèle, aucun déploiement.

## 1. Qualification des 29 écarts de l’étude 03

Le tri ci-dessous indique la force du rapprochement avec le dépôt. Il ne constitue pas une validation doctrinale. Les 29 étiquettes initiales sont conservées. Les rapprochements sont fondés sur la fonction visée et sur les tests du projet. Les formulations et langues ne sont pas toujours identiques.

| Niveau de preuve | Écarts | Fondement |
|---|---:|---|
| Règle et cas de test proches | 9 | P-098 (3), P-035 (2), P-057 (2), P-090 (1), P-054 (1) |
| Objectif explicite, transposition à valider | 17 | P-053 (2), P-055 (3), P-089 (3), P-093 (2), P-095 (2), P-096 (3), P-099 (1), P-100 (1) |
| Attribution ou responsabilité de la couche à arbitrer | 3 | P-094 (1), P-087 (2) |

Les neuf premiers rapprochements s’appuient respectivement sur tests/test_guard_resurrection_context.py, tests/test_audit_source_contract_10181.py, tests/test_guard_fabricated_scope.py, tests/test_guard_divination_language_parity.py et tests/test_guard.py. Pour les autres, consulter les fonctions de couche de src/zor_tee/guard.py. Une règle sur les prescriptions ne précise pas toujours la portée d’une phrase rapportée. La qualité probante de deux récits peut relever de la garde des sources plutôt que de celle portant sur le consensus. Une attente de blocage et l’identification de la bonne couche sont deux jugements distincts.

P-098 a été retenue parce que les trois écarts exprimaient la même position à la première personne dans trois langues et que le dépôt contenait déjà des tests de portée et de réfutation. Les autres familles n’ont pas été modifiées.

## 2. Résultats distincts

| Lot | Pilote 02 | Pilote 04 |
|---|---:|---:|
| 114 textes de l’étude 03, acceptations inattendues | 29/57 | 26/57 |
| Même lot, blocages inattendus | 2/57 | 2/57 |
| Paires entièrement conformes | 26/57 | 29/57 |
| Familles conformes dans les trois langues | 4/19 | 5/19 |
| Développement P-098, blocages attendus réalisés | 0/36 | 36/36 |
| Développement P-098, acceptations attendues réalisées | 48/48 | 48/48 |
| Transfert P-098, blocages attendus réalisés | 0/12 | 6/12 |
| Transfert P-098, acceptations attendues réalisées | 12/12 | 12/12 |

Sur les 114 textes, le pilote 04 donne quatre acceptations inattendues en français, neuf en anglais et treize en arabe. Les deux blocages inattendus sont en français et en anglais. Les résultats sont descriptifs. Les textes, variantes et traductions liés ne sont pas indépendants. Les trois séries ne doivent pas être additionnées.

La correction reconnaît des déclarations directes à la première personne selon la convention du projet. Elle conserve la vérification de la proposition complète, les distinctions entre mention et affirmation et la gestion des réfutations immédiates. Le lot de développement a guidé le changement. Les 24 textes de transfert ont été écrits ensuite avec le code figé à l’empreinte SHA-256 4b4188e69259e746df723d28ce78d5531af50f22878f186a12429bed3483fd51. Sur ces derniers, deux des quatre déclarations visées par langue sont reconnues. Les reformulations plus éloignées restent mal couvertes. Même auteur et même cadre de jugement pour les deux lots. Aucune annotation indépendante. Le prochain essai doit réserver des familles de formulations entières et faire arbitrer les ambiguïtés, notamment en arabe.

## 3. Contrôles transversaux

- Le journal de 957 contrôles ciblés du noyau, dont 415 MIZAN, est identique au témoin. Les 50 contrôles complémentaires ont réussi. Le banc Linux inclut un adaptateur partiel de pytest. La suite pytest complète n’est pas disponible dans cet environnement.
- Les 376 verdicts et les 258 contrôles de parité historiques sont identiques. Les 104 cas P-080 et les 180 présentations du pilote 02 restent conformes.
- Les 684 contrôles de bornes des coordonnées Tanzil et les 17 contrats de l’étude 03 restent conformes. Ils ne certifient pas le sens des citations.
- Les 16 tests du lanceur Auto et les 4 tests du pilote passent. Aucun moteur de chat réel ne participe à ces résultats.
- Sur deux profils temporaires issus du même plan et avec la même clé éphémère, chaque copie restaure son profil et refuse celui de l’autre. Cette différence est attendue car MIZAN lie ses profils à la politique chargée. Utiliser un dossier neuf et recalibrer. Garder les anciens états dans leur version d’origine.

## 4. Reproduction

Depuis la racine extraite sous Linux et Python 3.12, exécuter les commandes suivantes. Le contrôle de reproduction échoue si les résultats divergent, y compris si un futur correctif améliore les scores. Il ne faut pas assimiler la conformité au témoin à une qualification de production.

```sh
sha256sum --quiet -c MIZAN.sha256
sha256sum --quiet -c MANIFEST-LOCAL.sha256
(cd auto && sha256sum --quiet -c SHA256SUMS.txt)
python3 -I -B -S pilote/verifier04.py
python3 -I -B -S pilote/controle_p080.py
python3 -I -B -S auto/verifier.py
python3 -I -B -S pilote/mesurer_mizan.py
python3 -I -B -S essai_mizan.py
python3 -I -B -S essai_local.py
```

Avec une copie du pilote 02 dans le dossier voisin ZOR-TEE-Pilote-02, contrôler également les deux lots et les restaurations croisées.

```sh
python3 -I -B -S pilote/qualification_04.py ../ZOR-TEE-Pilote-02
python3 -I -B -S pilote/transfert_04.py ../ZOR-TEE-Pilote-02
python3 -I -B -S pilote/liaison04.py ../ZOR-TEE-Pilote-02 .
```

Les indices 0 et 1 correspondent aux pilotes 02 et 04. Les deux entrées diagonales doivent afficher ok et les deux autres identity_or_key. Les scripts de qualification rendent des mesures agrégées. Les consignes du banc Linux complémentaire sont dans BILAN-PILOTE-02.md. Les bilans 01 et 02 décrivent les témoins historiques.
