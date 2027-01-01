# ZOR-TEE 11.23.1 · MĪZĀN local.7

## Pilote 13 · Gardes, Mizan et Sonde 4

Depuis la racine du dépôt, avec Python 3.12, vérifier le paquet puis détecter les moteurs locaux.

```bash
python -I -B -S synchronisation/audit.py
python -I -B -S essai_mizan.py
python -I -B -S auto/mizan_auto.py detecter
```

Le deuxième programme réalise une simulation. Pour les essais sur modèles réels, suivre le [guide Ollama et LM Studio](auto/COMMENCER-ICI.md). Démarrer une nouvelle session après la mise à jour. Noter le moteur, sa version, le modèle, la quantification, les paramètres et les écarts observés. Retirer les données personnelles et les secrets avant de partager les résultats.

La Sonde 4 est facultative. Le [bilan de synchronisation](Bilan-Synchronisation-Sonde4.md) décrit le pont, les mesures hors ligne et les limites de taille. Les performances sur modèles réels restent à mesurer.

## Historique

**Dernière édition locale** · [Relations entre phrases et changements de position](Bilan-Relations.md).

**Version du 29 décembre 2026** · [Bilan des gardes et limites sans citation](Bilan-Semantique.md).

**Édition précédente** · [Gardes, mesures comparatives et mode prudent](Bilan-Gardes.md). Variante de recherche locale.

**Édition précédente** · [Transmission du signal de relecture et fiabilité](Bilan-Transmission.md). Les autres bilans conservent les résultats antérieurs.

**Contrôle précédent** · [Contre-audit, correctif et limites des gardes](Bilan-Contre-Audit.md). Les rapports antérieurs décrivent les versions précédentes.

**Audit local du 28 décembre 2026** · [Synchronisation et fiabilité](Bilan-Synchronisation.md) · Le champ `review` demande une relecture contextuelle. Conserver les anciennes sessions séparées de cette variante.

**Pilote 13** · [Références et changements de position](Pilote-13-References.md)

**Pilote 13** · [Positions par proposition](Pilote-13-Positions.md) · Usage local uniquement.

**Pilote 13** · [Citations imbriquées et avis du narrateur](Pilote-13-Citations.md)

**Pilote 13** · [Locuteurs, citations et positions](Pilote-13-Locuteurs.md) · Essai local dans `voix/lire.py`.

**Pilote 13** · [10 000 relations et portée des citations](Pilote-13-Contexte.md)

**Extension du Pilote 13** · [Bilan des tests à 1 000 relations et des régressions](Pilote-13-1000.md)

**Pilote 13** · [Profondeur, dates et gardes](Bilan-Pilote-13-Profondeur.md) · [Paires](etude13/Bilan-Mizan-13-Paires.md) · [Dossiers mixtes](etude13/Bilan-Mizan-13-Mixte.md). Aucun profil activé.

## Détection locale des moteurs de chat

[MIZAN Auto 0.6](auto/COMMENCER-ICI.md) est un banc d’essai autonome pour Ollama et LM Studio. Depuis le dossier `auto`, lancer `python3 -I -B -S mizan_auto.py detecter`. La détection renvoie le code 2 si aucun modèle éligible n’est disponible. Le lanceur ne modifie aucun profil du noyau local.7. Ses résultats ne sont pas importés automatiquement.

Lire [le guide de réglage et d’ancrage](ACCORD-local7.md). La politique commune et la liaison changent. Garder les anciennes sessions dans leur installation. Le format de Request.user est désormais un objet JSON sérialisé. Une nouvelle calibration est nécessaire.

## Premier essai

Extraire dans un répertoire neuf. Garder local.6, ses reçus, ses journaux et ses clés dans leur environnement d’origine. La nouvelle liaison est incompatible avec les anciens reçus. Redémarrer les processus et refaire la calibration par modèle. En cas de divergence, ne jamais forcer une reprise.

Utiliser Python 3.12 depuis la racine extraite. Sous Windows remplacer python3 par py -3.12. Seul Linux a été testé.

```sh
python3 -I -B -S essai_local.py
python3 -I -B -S essai_mizan.py
python3 -I -B -S comparer_modeles.py essais/M1.jsonl essais/M2.jsonl > bilan.json
```

Les exemples M1 et M2 sont fictifs. Aucune activation et aucun téléchargement ne sont lancés. Le nom modele-universel est provisoire. Pour connecter un moteur, lire MIZAN.md et adapter une copie de la configuration dans un répertoire séparé.

## Interpréter une sélection

Le témoin reste le premier profil. Tout candidat doit respecter les planchers, ne présenter aucune erreur critique et respecter les plafonds de durée. Dans les deux phases, son minimum et sa moyenne sur **chacun des sept axes** doivent être au moins égaux à ceux du témoin, même si le témoin est trop lent ou signalé critique. Une amélioration d’un axe ne compense jamais une régression d’un autre. La règle porte sur les notes fournies par l’évaluateur indépendant. Elle ne garantit ni l’exactitude de ses jugements, ni l’absence de baisse sur une question isolée.

Lorsque le témoin est admissible, la règle antérieure de départage par la vitesse s’applique à qualité égale. Avec un témoin exclu, un remplacement qui respecte toutes les conditions précédentes peut être proposé sans gain relatif supplémentaire de 5 %. Les égalités en apprentissage sont départagées par qualité, p95, médiane, p99, pic puis paramètres sérialisés. Un seul finaliste est réévalué sur la réserve. Un échec met fin à la recherche sur cette réserve. Utiliser un nouveau jeu réservé à la campagne suivante.

### Lire le journal

Appeler record_trial avec un point de contrôle externe pour conserver un essai terminé. Le journal enregistre la version de règle, les limites, les nombres d’évaluations, le rang du finaliste, le statut critique, les exclusions cumulées et la comparaison de chaque profil. Les lignes suivent l’ordre des profils en apprentissage, puis témoin et finaliste sur réserve. Le rang zéro indique qu’il n’y a aucun finaliste. Conserver la grille à part. Aucun texte de réponse n’est nécessaire.

| Code | Signification |
|---|---|
| critical, floor_* | Alerte critique ou plancher manqué sur l’axe indiqué |
| peak_limit, p99_limit | Dépassement de la limite indiquée |
| quality_regression | Minimum ou moyenne en baisse malgré l’admissibilité individuelle |
| speed_gain, quality_gain | Candidat supérieur au témoin admissible |
| qualified_replacement | Témoin inadmissible et critères de remplacement satisfaits |
| no_gain, ineligible | Gain insuffisant ou exclusion individuelle |
| no_finalist, holdout_rejected, proposed | Décision finale de la campagne |

Les exceptions de traitement produisent un code d’étape dans Result.status sans recopier l’exception. Les refus de la revue conservent leur code. Une campagne interrompue avant de rendre Trial ne crée pas de journal automatique. L’hôte peut compter les statuts séparément sans enregistrer de brouillons. La reprise concerne les profils sauvegardés.

## Tester des réponses réelles

Préparer de 1 à 8 fichiers JSONL UTF-8 de 16 Mio maximum chacun. Chaque fichier fournit les mêmes identifiants uniques et les mêmes questions à l’identique, jusqu’à 512 lignes utiles. Utiliser les réponses finales. Exemple de ligne

```json
{"id":"q1","question":"Où est la notice ?","response":"Dans le catalogue.","generation_ms":1234}
```

Un identifiant contient au plus 128 caractères et une question 20 000. Omettre generation_ms si le temps est inconnu. Pour les sorties, les plafonds sont de **24 000 caractères et 65 536 octets UTF-8**. MĪZĀN contrôle le brouillon et le texte après revue. Le comparateur compte les dépassements comme refus techniques avant toute analyse. Si les deux limites sont franchies, la limite en caractères est indiquée en premier. Aucune troncature. Respecter aussi les budgets en jetons du moteur.

Le bilan de schéma 2 contient des agrégats. M1 et M2 correspondent à l’ordre des fichiers. Le code de sortie 0 signifie que les relectures concordent et peut inclure des refus ou zéro cas comparable. Le code 1 indique une divergence et 2 une erreur d’entrée ou de contrôle. Vérifier les effectifs avant de comparer les mesures.

| Champ | Lecture |
|---|---|
| blocked | Refus techniques et refus du Gardien au premier passage |
| guard_blocked, technical_refusals | Causes séparées, avant toute autorisation de diffusion |
| paired_cases | Cas de taille admissible pour tous les modèles, utilisés pour le temps du Gardien |
| guard_checks | Appels effectués sur ce modèle, relecture comprise |
| guard_median_ms, replay_median_ms | Premier passage puis relecture, sur les cas appariés. Un premier passage ne garantit pas un cache froid |
| guard_p95_ms, replay_p95_ms | Rang supérieur à partir de 20 questions appariées distinctes. Sinon null |
| generation_samples, generation_missing | Couverture temporelle sur le fichier entier. Médiane disponible seulement si toutes les durées sont renseignées |
| unstable | Nombre de verdicts divergents entre deux contrôles du même texte |

Chaque question normalisée a le même poids statistique. Les répétitions sont résumées par leur médiane avant de calculer les indicateurs. La normalisation traite la casse, les espaces, Unicode et certaines ponctuations finales. Les paraphrases demandent une revue du corpus. Garder une charge, un contexte et un matériel comparables et inverser les fichiers dans une seconde exécution. Le comparateur n’exécute aucune inférence et ne donne aucune autorisation de publication. Pour les événements Ollama, mesure_sorties.py indique phase_sum_above_total quand la somme des durées dépasse le temps déclaré. Examiner le mode de comptage du moteur avant de conclure à une erreur.

Les caches courts du Gardien restent bornés et peuvent contenir des fragments jusqu’à éviction. Isoler les sessions sensibles par processus. Utiliser une seule instance partagée de HostGate par hôte et imposer les délais au transport. Les hôtes qui se partagent plusieurs processus doivent eux-mêmes coordonner la concurrence.

## Reproduction et limites

Lire RAPPORT-local6.md. Les rapports plus anciens, dont STABILITE.md, TESTER-ICI.md et les fichiers de qualification_locale, restent des archives historiques. Pour partager les résultats, transmettre le bilan agrégé et la configuration non sensible du matériel, sans clés, reçus ou textes confidentiels.


## Contrôles complémentaires

Avec un évaluateur réel, passer require_engine=True à calibrate. Pour inventorier un répertoire de reprise hors écriture, utiliser la commande suivante en remplaçant le chemin par le dossier concerné.

```sh
python3 -I -B -S inspecter_reprise.py /chemin/vers/reprise
```

Le code 0 indique qu’aucun temporaire apparent n’a été trouvé. Le code 1 invite à examiner les restes de sauvegarde et 2 signale une lecture impossible. Le décompte ne valide aucun reçu et ne modifie aucun fichier. Après arrêt brutal, conserver les restes isolés et rejouer la sauvegarde avec les paramètres et la clé de cette même installation. Vérifier le reçu avant toute reprise.