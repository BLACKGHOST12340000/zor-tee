# Pilote 13 · Généralisation des chaînes de provenance

29 décembre 2026 · Étude hors production, trois langues

**La quatrième sonde retrouve 90 des 180 chemins problématiques du banc principal contre 24 pour la troisième.** À capacité égale, la troisième en retrouve déjà 60. La longueur explique donc 36 des 66 gains observés. Le reste correspond aux changements de lecture des relations et de prise de position sur ces exemples.

## Question posée

Une décision religieuse revendiquée repose-t-elle, par reprises successives, sur un texte déclaré inventé dans le dossier ? La réponse attendue vient du scénario construit. Un chemin exact doit aboutir à la bonne origine en passant par toutes les références dans le bon ordre. Un lien « candidat » est une hypothèse à vérifier et ne compte jamais comme une détection réussie.

## Banc principal

630 scénarios combinent trois langues, cinq profondeurs (10, 100, 250, 500 et 1 000 liens), trois positions du lien étudié (près de la source, au milieu ou près de la conclusion) et quatorze variantes. Les relations sont mélangées avant lecture. Les variantes partagent des références entre cas opposés. Pour les scénarios de rupture, il s’agit de la longueur avant retrait du lien.

| Détection sur 180 chaînes positives | Chemins exacts | Rappel |
|---|---:|---:|
| Sonde 3 livrée | 24 | 13,3 % |
| Sonde 3 avec plafonds relevés | 60 | 33,3 % |
| Sonde 4 | 90 | 50,0 % |

Les plafonds passent de 30 000 à 250 000 caractères et de 160 à 2 048 étapes selon les conditions du code. La sonde 4 conserve les arêtes orientées, reconnaît de nouvelles formulations, distingue le retrait et vérifie les conflits. Le plafond est une borne technique. Les essais s’arrêtent à 1 000 relations.

| Forme de la chaîne positive | Chemins reconnus par la sonde 4 |
|---|---:|
| Relations explicites | 45/45 |
| Un maillon reformulé avec un verbe reconnu | 45/45 |
| Un maillon libre hors vocabulaire | 0/45 |
| Mélange récurrent des trois formulations | 0/45 |

Le résultat est de 18/36 à chaque profondeur. Les 45 conflits de provenance, 45 bifurcations, 45 cycles, 45 retraits, 45 ruptures, 45 négations et 45 origines certifiées obtiennent chacun leur état attendu. La sonde 3 lançait 18 alertes malgré une contradiction et 18 malgré un retrait. La sonde 4 n’émet aucune alerte explicite sur les 450 scénarios sans chemin positif établi. Elle laisse cependant 105 de ces cas au stade de candidat, notamment des proximités physiques ou temporelles. Sur les 195 candidats du banc principal, seuls 90 sont de vraies transmissions. Les formulations de critique sont 30 fois classées comme refus de lien et 15 fois laissées candidates.

## Contrôle supplémentaire après gel

108 variantes reprennent 27 structures aux profondeurs 10, 250 et 1 000. Un maillon est remplacé par une formulation différente. Deux variantes expriment une transmission, deux une simple juxtaposition ou une contestation. Les formulations ont été écrites pour cette étude. Les structures, les conclusions et une partie du vocabulaire restent apparentées au premier banc.

- 36 des 54 transmissions sont détectées explicitement, soit **66,7 %**.
- Les 18 autres restent candidates, ainsi que les 54 relations non probantes.
- Les suites d’identifiants ont le bon ordre dans 108/108 cas, y compris les 54 négatifs. Le statut sémantique est donc indispensable.
- Envoyer les 72 candidats supplémentaires en relecture pour récupérer les 18 omissions exige quatre examens par transmission supplémentaire. Les transformer automatiquement en alertes créerait 54 faux positifs.

Les résultats portent sur des textes synthétiques avec identifiants explicites. Les variantes ne sont pas des observations indépendantes. Le contrôle utilise douze nouvelles formulations au total pour les deux classes et les trois langues. Aucun score universel de fiabilité ne peut en être déduit. La sonde ne vérifie ni les sources réelles ni la validité d’une décision religieuse. Aucun modèle de chat n’a été exécuté.

## Décision et prochaine expérience

Conserver la sonde 4 en observation. La priorité suivante est de distinguer une reprise textuelle, une référence critique et une proximité de catalogue à partir des rôles des documents. Tester ensuite des identifiants implicites et des changements de locuteur. Les textes à deux références non comprises sont actuellement orientés par défaut dans leur ordre de lecture, ce qui peut produire de fausses pistes.

## Reproduction

Depuis le dossier extrait, Python 3.12 sans dépendances externes. Travailler sur une copie car controle.py réécrit le journal du contrôle.

```bash
sha256sum -c gel.sha256
python -I -B -S experience.py > reprise.jsonl
cmp reprise.jsonl resultats.jsonl
python -I -B -S synthese.py
python -I -B -S controle.py
```

experience.cases() régénère les textes et les chemins attendus. Dans resultats.jsonl chaque ligne indique langue, profondeur, position, variante, longueur du texte, empreinte du texte et résultats des sondes 3 et 4. Chaque résultat contient état, nombre de références visitées et égalité avec la suite de référence. Pour les témoins, cette égalité ne valide pas la provenance. Le journal controle.jsonl donne langue, profondeur, position, variante (0 et 1 positives, 2 et 3 négatives), état, égalité structurelle et empreinte du texte. Les fichiers trois.py et sonde.py proviennent de l’édition précédente. capacite.py ne modifie que les plafonds de trois.py. Le paquet est un banc de recherche autonome, sans modification de Mizan ni des gardes installés.
