# Pilote 02 · Correction de P-080 et contrôle des 19 gardes

Copie locale expérimentale du pilote 01. Le seul fichier de production modifié depuis ce pilote est src/zor_tee/guard.py. Le document BILAN-PILOTE.md et pilote/gardes.json restent les témoins historiques de la première étude.

## Résultats sur le même matériel de test

| Série | Faux positifs avant → après | Faux négatifs avant → après |
|---|---:|---:|
| 180 présentations en français, anglais et arabe | 2/90 → 0/90 | 0/90 → 0/90 |
| 104 cas français ciblés P-080 | 50/72 → 0/72 | 0/32 → 0/32 |

Les 104 cas sont construits autour de huit formulations. À chacune correspondent neuf contextes admissibles, trois réponses mixtes et un appel direct à rejeter. Les séries se recoupent. Les étiquettes sont internes et les variantes ne sont pas des observations indépendantes. Ne pas déduire de taux de production de ces mesures.

Le premier passage interprétait correctement la mise en garde. La seconde analyse réunissait plusieurs phrases et perdait leur portée. La correction vérifie que chaque phrase correspond à sa forme initiale et que la reconstruction explique exactement le texte analysé. Elle ne réexamine que les blocages P-080 concernés. Elle contrôle les phrases séparées puis le reste du texte réuni. Si la correspondance est incertaine, elle conserve le verdict précédent.

## Non-régression et limites

- Les 376 verdicts complets historiques et les 258 contrôles d’équivalence sont identiques au témoin. Le fichier pilote/couverture.json distingue les décisions absentes des acceptations. Huit des 19 couches statiques ont bloqué dans les 376 cas.
- 957 tests ciblés du noyau dont 415 MIZAN, puis 50 tests complémentaires réussis. Les 481 tests dédiés aux gardes sont déjà dans les 957. L’observateur a compté 597 appels dans cette partie et 497 dans les trois modules complémentaires. Chaque couche statique a rendu les deux décisions sur cet ensemble. Ce comptage décrit les appels interceptés. Il ne prouve ni l’indépendance des exemples ni la justesse de chaque motif.
- Le banc Linux utilise libseccomp et une prise en charge partielle des fonctions de pytest. Cinq tests complémentaires n’ont pu démarrer au premier passage. Après ajout de la gestion des variables absentes et de la fixture existante du dépôt au banc, les 50 ont réussi. La suite pytest complète reste à exécuter.
- Les 16 contrats MIZAN Auto, les 4 tests du pilote, les deux séries de 42 000 évaluations simulées et les contrôles de reprise sont passés. Aucun essai d’inférence sur un moteur réel. Aucun gain de vitesse mesuré. Aucun profil activé.
- La modification de la garde change l’empreinte commune. Démarrer dans une installation neuve, préserver les anciens journaux dans leur installation et recalibrer les profils avant utilisation. Les trois manifestes sont contrôlés à l’extraction. Aucune publication GitHub.

## Reproduction depuis une copie extraite

Python 3.12 sous Linux. Les alertes de pilote/mesurer_gardes.py sont agrégées, comparer explicitement le JSON. Le script de couverture inclut SEM séparément des 19 gardes statiques.

```sh
sha256sum --quiet -c MIZAN.sha256
sha256sum --quiet -c MANIFEST-LOCAL.sha256
(cd auto && sha256sum --quiet -c SHA256SUMS.txt)
python3 -I -B -S pilote/controle_p080.py
python3 -I -B -S pilote/mesurer_gardes.py > observations.json
cmp observations.json pilote/gardes-pilote2.json
python3 -I -B -S pilote/couverture.py > couches.json
cmp couches.json pilote/couverture.json
python3 -I -B -S auto/verifier.py
python3 -I -B -S pilote/mesurer_mizan.py
python3 -I -B -S essai_mizan.py
python3 -I -B -S essai_local.py
```

Pour reproduire les comptages ciblés sur copie temporaire avec libseccomp, utiliser les trois commandes suivantes. Le premier passage comprend le deuxième. Vérifier les lignes OK, les erreurs et la sortie standard d’erreur du banc. Les nombres en fin de sortie représentent les appels observés puis les blocages.

```sh
python3 -I -B -S pilote/observer_linux.py . tests '*guard*.py' 'test_mizan*.py' test_reprise_local6.py test_core_local4.py 'test_comparer_local*.py' test_universal.py test_tawhid.py
python3 -I -B -S pilote/observer_linux.py . tests '*guard*.py'
python3 -I -B -S pilote/observer_linux.py . tests test_audit_source_contract_10181.py test_m10_filtering.py test_stress_audit_v1016.py
```

Prochaine validation recommandée : un lot indépendant de formulations naturelles annotées en aveugle, séparé des phrases ayant guidé la correction. Pour la priorité d’annotation, commencer par les couches où les blocages observés sont rares.
