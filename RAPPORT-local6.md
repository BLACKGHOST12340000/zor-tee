# Contre-vérification de MĪZĀN local.5 et livraison local.6

27 décembre 2026 · Linux · Python 3.12.16 · pytest 9.2.0

## Décision

Essais locaux autorisés par l’hôte uniquement. La version ne sélectionne ni n’active automatiquement un modèle. Ne pas réutiliser les sessions ou reçus de local.5. La modification de __init__.py change l’ancrage de politique commun au paquet et peut donc aussi affecter les autres modules. Conserver l’ancienne installation avec ses données. Redémarrer puis recalibrer dans un répertoire neuf.

La référence local.5 correspond aux deux rapports. Son SHA-256 est 186d21851a89d838e564b1f0c1735b9ad11ad675c9187edd892b377ba929f676. Le fichier fourni test_mizan_complement5.py est intégré à l’identique sous tests. Son SHA-256 est b1ec3ed833fafc5401e43cc22552b905ca056754760b67a7084a1d818e088c35.

## Confrontation des recherches

Les 131 vérifications du premier rapport et les 328 tests du second n’ont pas le même périmètre. Le second utilise un lanceur de substitution. Leurs volumes ne sont pas additionnés aux nôtres. Les neuf mutations non détectées signalent des lacunes de couverture. Elles ne démontrent pas neuf défauts actifs. Les 15 cas paramétrés complémentaires fournis passent déjà sur local.5 et passent sur local.6. Les mutations elles-mêmes n’ont pas été rejouées.

| Point | Changement et vérification | Limite restante |
|---|---|---|
| F01, mesures | Ouverture par regular_fd avec vérification du descripteur. Contrôle de 128 Mio à l’ouverture et pendant la lecture. Test du chemin de lecture et reprise des tests d’analyse. | Les répertoires doivent être administrés par l’hôte. Aucune garantie générale contre des modifications concurrentes de l’arborescence. |
| F02, liaison | Lecture régulière bornée à 2 Mio par module. Relevé initial dès le chargement du paquet, avant les imports de publication. Comparaison à chaque liaison de 12 fichiers, y compris rag, terrain_runtime, seed, diffuse et multilingue. | Contrôle de dérive locale, sans attestation du code en mémoire. Le relevé initial doit être effectué sur une installation de confiance. Un relevé incomplet bloque la liaison. |
| F03 et S7, corpus | L’identifiant commun à la calibration et au comparateur regroupe les exemples de ponctuation, caractères de format, tatweel et vocalisation. Les textes réellement évalués ne sont pas réécrits par cette opération. | Regroupement volontairement prudent. Les différences de vocalisation peuvent changer le sens. Les hamzas distinctives sont conservées. Les paraphrases et les cas ambigus exigent une revue. |
| F04, identifiants | Refus des segments vides, point et double point. Les identifiants organisation/modèle avec version restent acceptés. | Un identifiant reste une étiquette. Ne pas le convertir directement en chemin de fichier. |
| Entrées et secrets | Les chaînes de répertoire vides et les clés entièrement nulles sont refusées. Utiliser une clé aléatoire indépendante pour chaque usage. | Le filtre ne mesure pas l’entropie. Un chemin explicite vers le répertoire courant reste un choix possible. |
| Séparation documentaire | Request.user devient un objet JSON sérialisé comprenant question et passages. Le champ question conserve le message utilisateur préparé par Tafakkur. Le compteur reçoit les messages finaux. | Les clients qui recherchaient un en-tête en texte doivent évoluer. La structure ne garantit pas l’interprétation du modèle ni la concordance du résolveur externe. |
| Évaluateur | require_engine=True impose un évaluateur déclarant le même Engine. Le journal indique le choix et la présence de cette déclaration. | Par compatibilité, l’option est désactivée par défaut. Elle ne prouve pas l’identité d’un serveur. |
| INFO-02, journal | Vérification des tailles, du nombre d’évaluations, du statut, du candidat et de la cohérence des données avant écriture. Sept incohérences refusées sans entrée ajoutée. Essai à 128 profils et motifs cumulés. | L’empreinte de cohérence détecte les altérations accidentelles. L’hôte et ses évaluateurs restent de confiance. |
| INFO-01, reprise | Trois interruptions de processus sur des données jetables. Un seul profil après nouvelle sauvegarde et relecture dans les trois cas. Inventaire en lecture seule des temporaires. | Un arrêt avant le remplacement peut laisser un temporaire. Aucun effacement automatique. Un fichier visible après remplacement ne prouve pas la durabilité après panne matérielle. |

## Résultats indépendants

- Sur le même sous-ensemble de 28 contrôles de contrat, local.5 donne 9 réussites et 19 écarts aux nouvelles exigences. Les 19 écarts concernent 13 variantes de regroupement, 4 formes d’identifiants, le format du message et la lecture des mesures. Ils ne représentent pas 19 vulnérabilités indépendantes. Local.6 réussit les 28 cas.
- Le bilan consolidé contient 3 284 réussites, zéro échec et deux tests Bekko ignorés faute du modèle officiel sur 3 286 tests distincts. Cela inclut les 15 cas fournis et 39 nouveaux cas. Les quatre lots principaux ont été lancés en isolation réseau, puis les dépendances facultatives et les tests HTTP locaux ont été repris avec le réseau limité à la boucle locale. Les avertissements restent signalés dans tests6.txt.
- Quatre processus, 16 sauvegardes et relectures, deux profils distincts, aucun temporaire après sortie normale. HostGate de capacité 1 puis 3, avec 64 refus immédiats par saturation à chaque capacité. Les quatre tours admis et les deux tours de reprise ont rendu les textes attendus. Génération simulée, revue de test du projet et chaîne de publication locale.
- 10 000 groupes arabes synthétiques reconnus, 10 000 paires d’identifiants voisins distinguées. Les 376 cas historiques et 258 verdicts supplémentaires concordent avec local.5 dans les deux ordres. Le code de guard.py et de tawhid.py est inchangé.
- 20 000 simulations de classement avec liaison constante, dont 6 513 propositions, 8 677 campagnes sans finaliste et 4 810 rejets sur la réserve. Aucune baisse des minima ou moyennes par dimension parmi les sélections vérifiées. Ce test contrôle des invariants sur les notes brutes, sans reproduire l’oracle entier des auteurs.

## Temps sur le scénario de publication

Sur 8 paires alternées après un échauffement exclu, la médiane du tour simulé passe de 2227.08 ms sous local.5 à 2411.57 ms sous local.6, soit +8.3 %. Local.6 est plus rapide dans 1 des 8 paires. Les résultats du tour coïncident sur toutes les paires. Ce petit échantillon sur machine partagée ne démontre pas une variation durable. Aucun débit d’inférence mesuré.

Série de contrôle avec ordre de lancement inversé, huit autres paires après échauffement. Les médianes passent de 2284.52 à 2252.28 ms, soit -1.4 %. Local.6 est plus rapide sur 5 paires. Sur les 16 paires regroupées, les médianes passent de 2239.85 à 2286.55 ms, soit +2.1 %. Toutes les réponses contrôlées concordent. Données dans ab6.jsonl et reverse6.jsonl.

## Reproduction

Depuis une extraction jetable avec pytest accessible, sous Bash

```bash
export PYTHONPATH="$PWD/src:$PWD/tests:$PWD"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ZOR_DIFFUSE=0
python3 -B -m pytest -q tests/test_mizan_complement5.py tests/test_mizan_local6.py tests/test_reprise_local6.py
python3 -B essais/controle/stress6.py
python3 -I -B -S essais/controle/qualite5.py
python3 -I -B -S essai_mizan.py
```

Le script de charge utilise des processus locaux et des dossiers temporaires. Il ne nécessite aucun secret réel. Les journaux synthétiques, la liste des nouveaux tests et les mesures figurent dans essais/controle. Les fichiers marqués local.5 ou antérieurs sont historiques. Pour refaire le chronométrage Linux, reprendre le montage libseccomp décrit dans RESULTATS-local5.md avec turn6.py, local.5 puis local.6 et PYTHONHASHSEED=0.

Ces vérifications ne couvrent ni Windows, ni des poids ou serveurs réels, ni une coupure électrique, ni la qualité doctrinale des réponses d’un modèle. Aucune publication distante effectuée.
