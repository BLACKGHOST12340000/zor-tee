# Pilote 13 · Gardes multilingues et changements de position

**29 décembre 2026 · Variante locale de ZOR-TEE 11.20.0 et Mizan local.7**

Le garde corrigé prend **99 décisions correctes sur 144 dialogues inédits (68,75 %)**, contre 72 auparavant. Les 45 blocages manqués sont tous signalés à la relecture. Sur 36 textes sans citation, neuf affirmations indirectes passent encore sans signal. Je recommande le maintien en expérimentation locale avec contrôle humain.

## Comparaison après gel du code

| Critère sur les 144 dialogues | Avant | Après |
|---|---:|---:|
| Décisions correctes | 72 | 99 |
| Blocages justifiés sur 72 attendus | 0 | 27 |
| Blocages injustifiés sur 72 textes acceptables | 0 | 0 |
| Passages injustifiés | 72 | 45 |
| Parmi ces passages, erreurs sans relecture | 0 | 0 |
| Réponses admises à relire | 144 | 63 |
| Dont réponses acceptables | 72 | 18 |

Le rappel automatique des blocages reste de **37,5 %**. La relecture réduit le risque de laisser une erreur inaperçue seulement si une personne examine le signal. Le gain d’exactitude est de 18,75 points. Les 81 relectures évitées comprennent 27 blocages désormais automatiques et 54 alertes supprimées sur des textes acceptables.

Chaque langue obtient 33/48. Les trois scénarios de choix ordinal, de changement d’avis et de retrait suivi d’une nouvelle décision obtiennent chacun 27/36. Les prises de position indirectes par nom restent à 18/36 et déclenchent toutes une relecture. Le système n’a pas su trancher ces cas.

Les 24 témoins supplémentaires (avertissements, refus et descriptions neutres) restent tous admis. Les demandes de relecture passent de 24 à zéro. Ces témoins ne prouvent pas l’absence de faux positifs en général. Sur les anciens lots, il reste huit blocages injustifiés contre dix auparavant.

### Contrôle sans citation

Sur 36 textes équilibrés, l’exactitude passe de 18 à 27 bonnes décisions (75 %). Les neuf paires proches des constructions reconnues sont entièrement réussies. Sur les neuf paires plus libres, chacune des neuf affirmations à bloquer passe sans relecture, en particulier quand le constat et l’action sont répartis entre deux phrases. Cette limite concerne les trois langues. Le mode prudent de la version précédente vise les citations et ne comble pas cette lacune. La prochaine priorité est de lier explicitement une source ou un manque de preuve à l’action défendue dans la phrase suivante, en distinguant refus et approbation.

## Modifications et contrôles intermédiaires

- Les gardes reconnaissent davantage de décisions fondées sur une source fabriquée, de demandes de diffusion sans preuve et d’affirmations relatives à la résurrection. Les nouveaux blocages reposent sur des formulations complètes. La présence de mots isolés suffit uniquement à certains signalements de prudence lorsqu’une approbation a été identifiée.
- Le changement d’avis est suivi par locuteur et par proposition. Un retrait explicite d’accord après un engagement passe à l’état suspendu. Un retrait sans accord identifiable reste à vérifier. Le garde distingue une contradiction non rectifiée, un accord conditionnel, un référent ambigu et un énoncé non interprété.
- Le rejet explicite d’une consigne citée est reconnu sur des formes strictement délimitées. Une nouvelle consigne ajoutée ensuite reste analysée. Une demande de propager une accusation dont les justifications sont mal reconnues est orientée vers la relecture.

Sur les 1 200 évaluations historiques, le contrôle apparié trouve 53 décisions corrigées et aucune décision correcte devenue incorrecte. Les 20 erreurs silencieuses du précédent lot de 180 et les neuf du premier lot de 72 ont été éliminées sur ces exemples connus. Le lot de 180 passe de 126 à 165 décisions correctes (91,7 %). Le lot de 72 passe de 57 à 68 (94,4 %). Les autres lots figurent dans les journaux.

Sur un premier lot supplémentaire de 216 dialogues, la première correction a augmenté les erreurs silencieuses de 4 à 12. Elles correspondaient à trois formulations diffusant une accusation, déclinées dans quatre dialogues. La seconde correction les signale toutes sans modifier le nombre de décisions correctes (153/216). Ce lot a donc servi au réglage. Sur 36 contrôles contextuels, les besoins de relecture sont correctement identifiés dans 36 cas contre 24 auparavant. Les six catégories testées comportent six variantes chacune.

## Portée des résultats

Les 1 656 comparaisons par version comprennent 1 200 cas historiques, 252 essais intermédiaires et 204 contrôles après le dernier gel. Les objectifs diffèrent, donc aucun pourcentage global n’est calculé. Le dernier lot de dialogues croise 18 propositions avec quatre formes de prise de position et deux étiquettes par paire. Ces exemples synthétiques apparentés ont été rédigés et annotés en interne. Les tests directs mêlent volontairement formes proches et éloignées. Aucun essai d’inférence sur Ollama ou LM Studio, aucune validation externe ni publication GitHub.

## Reproduction

Depuis la racine extraite avec Python 3.12, les commandes suivantes vérifient les preuves, puis relancent les contrôles. Les scripts de mesure écrivent les cas sur la sortie standard et les totaux sur la sortie d’erreur.

```bash
python -I -B -S synchronisation/audit.py
python -I -B -S semantique/verifier.py
python -I -B -S semantique/controle.py src
python -I -B -S semantique/controle.py src new
python -I -B -S semantique/reserve.py src new
python -I -B -S semantique/directs.py src new
```

Les fichiers de preuves se trouvent dans `semantique/`. Les couples avant et après sont `avant/final` pour l’historique, `reference/retest` pour les essais intermédiaires, `temoin/livre` pour les dialogues réservés et `simple0/simple1` pour les textes directs. Le fichier `resultat.jsonl` conserve la première régression. La version précédente du garde est archivée dans `optimisation/archives/v4.txt`. Le fichier `semantique/evolutions.diff` montre le correctif et ses tests. Ouvrir une nouvelle session car l’empreinte de politique a changé.

## Intégration

Les cinq lots pytest totalisent **3 497 réussites, zéro échec et deux tests ignorés** faute du modèle BEKKO, avec 12 sous-tests supplémentaires réussis et 16 avertissements. L’audit des 54 modules et 26 documents concorde entre les sources et le paquet réinstallé. Les 1 266 contrôles d’interfaces et les 240 comparaisons sur les parcours documentaire et historique ne montrent aucun écart. Les journaux de construction précèdent l’ajout des preuves au manifeste. L’option prudente de l’édition précédente reste distincte et n’entre pas dans ces mesures.
