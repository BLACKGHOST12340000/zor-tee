# Qualification locale · 26 décembre 2026

**Cette version est destinée aux essais.** Les copies témoin et modifiée ont été exercées sous Linux avec Python 3.12.16. Les essais ont utilisé des entrées synthétiques, des répertoires temporaires et des secrets éphémères. Les appels réseau étaient bloqués avant import. Le dépôt distant reste inchangé.

## Version local.2

Le [contrôle avant envoi](Avant-envoi.md) présente le correctif de persistance, la nouvelle suite et les temps mesurés sur local.2. L’inventaire modules.csv correspond à local.2. Les résultats qui suivent retracent les essais antérieurs sur local.1. Les instructions de reproduction restent valables pour les deux versions.

## Historique de la version local.1

| Sélection | Sortie finale de pytest |
|---|---|
| Référence d’origine | 1 failed, 2821 passed, 41 skipped, 5 deselected, 7 warnings, 12 subtests passed in 379.21s (0:06:19) |
| Copie locale, sélection étendue | 1 failed, 2848 passed, 41 skipped, 5 deselected, 7 warnings, 12 subtests passed in 400.99s (0:06:40) |
| Seconde sélection ciblée, comprise dans la précédente | 96 passed, 1 skipped, 4 subtests passed in 123.58s (0:02:03) |

**Échec commun aux deux branches.** Dans tests/test_fix_v10915.py, ligne 265, le test test_verify_cli_cwd_temporaire exige que le chemin de travail commence par /tmp. Le banc crée ses temporaires dans l’espace de travail autorisé. Ce test d’origine reste inchangé et son échec reste comptabilisé. Le contrôle supplémentaire test_verify_cli_uses_configured_temp_directory vérifie que le dossier de travail appartient au répertoire temporaire configuré, est distinct des sources, est supprimé après usage et qu’aucun outbox n’apparaît dans le dépôt.

Le détail des exclusions est dans mesures/tests-complet.txt et runfull.sh. Les 41 tests ignorés concernent notamment aiohttp, MCP, NumPy ou le modèle local facultatif. Cinq scénarios ouvrant un serveur HTTP sur la boucle locale ont été retirés avant exécution pour respecter l’essai sans réseau. Les avertissements concernent notamment les magasins Hifz de test sans clé et la compatibilité de pytest.

**Reprise.** Les nouveaux tests couvrent les arrêts avant chaque écriture de progression et de reçu, la réparation interrompue à son tour, les ajouts concurrents et les reçus périmés. Au premier essai étendu, deux tests supplémentaires d’arrêt brutal ont été refusés pour dérive de politique entre le processus pytest et un interpréteur neuf. Leur montage a été repris pour isoler chaque phase dans un processus neuf. Les vérifications de politique restent actives et la dérive simulée doit toujours entraîner un refus.

**Équivalence.** Sur 376 couples question–réponse, rejoués dans l’ordre direct et inverse, les empreintes concordent pour les quatre sorties comparées, soit 1 504 comparaisons par ordre. Elles couvrent les verdicts Guard complets, le contrôle des chaînes simples, les motifs de validation Hifz et le diagnostic documentaire interne. Cette égalité conserve aussi les limites linguistiques de la référence. Les essais ne jugent pas la fidélité des sources.

## Mesures après la suite de tests

Médianes en millisecondes. Une réduction positive correspond à un gain. La dernière colonne donne le nombre de paires favorables à la copie locale.

| Travail | Référence | Copie locale | Réduction | Gains |
|---|---:|---:|---:|---:|
| M10 · 32 références | 41,02 | 1,88 | 95,4 % | 30/30 |
| Tanzil · 4 passages | 92,07 | 20,99 | 77,2 % | 30/30 |
| Diagnostic documentaire · 8 réponses | 66,65 | 23,63 | 64,5 % | 29/30 |
| Enveloppe · 8 chaînes simples | 50,05 | 24,24 | 51,6 % | 30/30 |
| Guard déjà chargé · 8 réponses | 19,15 | 18,42 | 3,8 % | 16/30 |
| Hifz · lot dans les deux versions | 50,86 | 30,04 | 40,9 % | 28/30 |
| Hifz · 8 écritures puis 1 lot | 193,95 | 28,25 | 85,4 % | 30/30 |
| Session · 4 réponses soumises | 361,66 | 280,36 | 22,5 % | 4/6 |
| Démarrage · 4 réponses | 2630,75 | 709,82 | 73,0 % | 6/6 |

La première série concomitante a notamment donné 73,0 % de réduction sur quatre démarrages et une hausse de 1,2 % pour les appels Guard déjà chargés. Le gain de lancement dépend donc du fonctionnement de l’hôte. Un programme déjà chargé doit conserver son processus et sa séparation des contextes. Les délais dépendent du matériel et de la charge. Les valeurs restent des mesures de laboratoire.

## Ce que les essais comparent

L’archive inclut les 387 chemins du dépôt à la révision ed30e717f61089b6367a78e79e8ced9aef1abf46. Le fichier source.sha256 porte sur la référence inchangée. Le manifeste à la racine porte sur les fichiers livrés. Les sources d’origine ont été contrôlées par rapport aux identifiants d’objets de l’arborescence Git. Les 53 modules sont répertoriés dans modules.csv, y compris les 38 conservés. Seuls les changements de code retenus figurent dans src. Les autres ajouts sont les tests, l’exemple, le programme d’essai et le dossier de qualification.

Le banc emploie deux interpréteurs isolés et alterne l’ordre A/B puis B/A. Il écarte une première paire de préparation. Les scénarios utilisent des entrées synthétiques. Les empreintes portent sur les résultats fonctionnels déterministes et non sur les horodatages, les secrets ou les empreintes de politiques différentes. Le scénario de lancement compare directement les objets décodés. Les deux séries de mesures sont conservées. La première s’est déroulée pendant d’autres tests. La seconde a été exécutée après leur fin. Les résultats ne sont ni additifs ni transposables à un hôte inconnu.

| Essai | A · référence | B · copie locale |
|---|---|---|
| m10 | 32 recherches avec une lecture chacune | Une lecture vérifiée pour les 32 identifiants, dont deux absents |
| tanzil | Quatre ouvertures et lectures | Un lecteur pour les quatre passages |
| documentation | Diagnostic interne sur huit réponses documentaires | Même diagnostic avec réutilisation du verdict |
| payload | Huit chaînes simples dans le contrôle d’enveloppe | Une seule analyse du texte brut identique à la feuille, sans backend NLI |
| guard | Huit appels directs, Python chargé | Les mêmes huit paires avec check_many, Python chargé |
| bulk | Huit entrées Hifz avec learn_many | Même API avec réutilisation interne et synchronisation supplémentaire |
| hifz | Huit sauvegardes successives avec learn | Un learn_many de huit entrées, mêmes contenus après relecture |
| session | Une soumission de quatre réponses avec reçu | Même soumission et même nombre d’événements. Initialisation, offre et relecture finale hors chronomètre |
| cold | Quatre lancements d’interpréteur, un par réponse | Un lancement avec quatre réponses, isolation et sérialisation incluses |

Le 95ᵉ percentile est interpolé et reste descriptif, particulièrement pour les séries de six paires. Le pic mémoire en Kio, lorsqu’il est disponible, est cumulatif par processus. Une accélération du diagnostic documentaire ne garantit pas le même gain pour la session complète. Le mode batch amortit le démarrage et conserve les appels de Guard pour chaque texte. Aucun verdict n’est conservé d’une réponse à l’autre par le nouvel adaptateur. Les caches lexicaux préexistants sont inchangés.

## Refaire les contrôles

Dans le dossier racine extrait, recalculer les statistiques sans exécuter ZOR-TEE.

~~~bash
python3 -B -S qualification_locale/synthese.py
~~~

Pour les tests ciblés avec pytest installé dans un environnement Python de test, lancer la commande suivante sous Linux dans une copie jetable.

~~~bash
PYTHONPATH="$PWD/src" ZOR_DIFFUSE=0 python3 -B -m pytest -q tests/test_local_recovery.py tests/test_local_batches.py tests/test_local_binding.py
~~~

Pour reproduire le banc isolé complet avec Linux, Python 3.12, libseccomp.so.2 et Bash, travailler dans un répertoire jetable distinct. Conserver le ZIP original intact. Les scripts écrivent les nouveaux relevés dans results sous le dossier du banc. Les variables REF et LOCAL doivent pointer sur des copies complètes de la référence et de la livraison, toutes deux déjà disponibles sur le disque.

~~~bash
set -eu
LOCAL="$PWD"
REF=/chemin/vers/reference
BANC=/chemin/vers/essais
mkdir -p "$BANC"
cp -R qualification_locale "$BANC/qualification_locale"
cd "$BANC"
(cd "$REF" && sha256sum -c "$BANC/qualification_locale/source.sha256")
python3 -B -S qualification_locale/iso.py "$REF" parity before
python3 -B -S qualification_locale/iso.py "$LOCAL" parity final
cmp qualification_locale/results/parity-before.json qualification_locale/results/parity-final.json
python3 -B -S qualification_locale/paired.py "$REF" "$LOCAL"
python3 -B -S qualification_locale/synthese.py qualification_locale/results/paired.json
~~~

La sélection étendue utilise pytest 9.2.0, pluggy 1.7.0, iniconfig 2.3.1, packaging 26.4 et Pygments 2.21.1 préparés hors essai dans le dossier offline à côté du dossier du banc. La commande `bash qualification_locale/runfull.sh "$LOCAL"` rejoue la sélection étendue. Elle sort en erreur si le test de chemin temporaire décrit plus haut échoue. Les tests du dépôt peuvent créer des fichiers dans la copie de travail. Le lanceur vide l’environnement, désactive la diffusion et bloque les appels réseau avant l’import du projet. L’isolation du banc suppose un système jetable de confiance.

## Conditions de reprise et limites

La progression et le reçu sont deux fichiers distincts. La récupération s’appuie sur la dernière entrée complète du journal avec sa chaîne authentifiée. Elle n’écrit pas de nouvel événement, ne crée pas de points et ne ressoumet pas d’observations. Les offres comportent désormais la liste ordonnée des identifiants proposés. La reprise de la toute première initialisation incomplète et les journaux tronqués restent hors périmètre. La disponibilité du dernier reçu externe est une responsabilité de l’hôte. Sa fraîcheur absolue ne peut pas être déduite du seul stockage local.

Les essais couvrent les erreurs d’écriture simulées, les arrêts de processus, la révocation, la concurrence entre rédacteurs coopératifs et la relecture des données. Une panne électrique réelle, les volumes réseau, Windows et les services distants n’ont pas été qualifiés. Pour un état de production, garder une copie intacte avec ses clés et la version correspondante. Aucune clé de production n’est incluse.
