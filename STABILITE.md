> Archive des essais antérieurs. Pour local.6, commencer par [LIRE-DABORD.md](LIRE-DABORD.md).

# MĪZĀN local.3 · stabilité et temps de réponse

## Décision

Conserver les contrôles du Gardien avant affichage. Garder une admission à la fois via HostGate(1) comme point de départ local. Mesurer sur l’hôte réel avant d’augmenter la concurrence. Aucun poids, moteur d’inférence ou résultat de production disponible pour cette campagne. Aucune sélection automatique de modèle. Aucun envoi GitHub.

Le code Python du Gardien et des références a été testé sous Linux avec Python 3.12.16. Les 424 fichiers du dépôt initial sont intacts. L’instrumentation et les règles de sélection sont propres à MĪZĀN. Conserver les anciennes sessions avec leur version et créer de nouveaux profils dans un dossier séparé.

## Sorties et références

Durées en ms, 32 répétitions après un premier passage hors mesure. L’ordre est inversé un tour sur deux. Les résultats sérialisés de chaque cas ont gardé la même empreinte. Les longueurs sont en caractères de texte français synthétique. Les résultats ne prédisent pas le coût de l’arabe ou des chaînes de références complexes.

| Opération | Médiane | P95 | 8 premiers | 8 derniers |
|---|---:|---:|---:|---:|
| M10 x32 | 1.46 | 2.10 | 1.40 | 1.41 |
| Tanzil x4 | 19.53 | 26.58 | 20.18 | 18.09 |
| guard 128 | 6.79 | 9.32 | 6.79 | 6.88 |
| guard 512 | 34.15 | 51.92 | 35.33 | 33.96 |
| guard 2048 | 139.14 | 171.73 | 138.67 | 137.16 |
| guard 8192 | 645.73 | 807.64 | 615.08 | 660.27 |
| guard 24000 | 1539.11 | 1926.11 | 1466.37 | 1679.69 |

M10 ouvre 30 références du catalogue et deux identifiants de contrôle. Tanzil lit quatre passages locaux. Ces chronos mesurent l’accès aux références. La fidélité d’une citation requiert toujours une revue distincte. Les cinq essais Guard passent par guard.check seul et excluent la génération, la recherche et l’enveloppe. Le plafond de publication de l’hôte est de 24 000 caractères. Augmenter le budget de génération au-delà ne garantit aucune publication. Une sortie trop longue doit être refusée et jamais tronquée en silence.

## Contre-épreuve à 24 000 caractères

La première série montre +14,5 % entre les huit premières et les huit dernières observations. Dans un interpréteur neuf, un échauffement puis douze paires alternent la même notice et une variante dont les numéros changent. Toutes les décisions ont été contrôlées.

| Entrée | Médiane ms | 4 premières | 4 dernières | Écart |
|---|---:|---:|---:|---:|
| Répétée | 1569.04 | 1612.73 | 1533.63 | -4.9 % |
| Modifiée | 1977.58 | 1976.89 | 2036.15 | +3.0 % |

Des variations au cours d’une série courte ne suffisent pas à conclure à une dérive durable. Le fichier long.jsonl contient aussi les temps CPU et le maximum résident du processus. Ce maximum ne mesure pas la mémoire libérée. Aucun diagnostic de fuite de mémoire ne peut en être tiré.

## Parcours complet

Sur 16 tours, les quatre résultats attendus se répètent quatre fois chacun. Réponse conservée, réponse corrigée, rejet d’une réponse périmée et couverture refusée. Les brouillons et preuves sont ceux de tests/test_host_publication.py. Le nombre de jetons est fictif. Le temps de rappel ne représente donc aucun débit de modèle.

Après exclusion du premier cycle, la médiane des trois tours conservés est de 2 773 ms. Les médianes distinctes de préparation et de contrôle après génération sont de 1 431 et 1 384 ms. Elles ne s’additionnent pas nécessairement. Pour les corrections, le total médian est de 2 916 ms. Ces petits effectifs servent au diagnostic.

Dans un tour instrumenté avec cProfile sur local.2, quatre appels à compute_unified_digest cumulent 4,765 s sur 5,101 s. Les appels internes sont inclus dans cette durée. Le profilage ajoute ses propres coûts. Ce résultat localise une charge et ne constitue pas un gain réalisable. La nouvelle version ne mémorise aucun verdict entre deux requêtes.

## Règle de sélection

Le témoin simulé prend 150, 100 puis 100 ms. Son concurrent prend 60, 60 puis 150 ms. La version local.2 retenait le concurrent à qualité égale. Local.3 le refuse. La dernière répétition est 50 % plus lente. Cette règle se vérifie aussi sur le jeu réservé. Les gains de qualité suivent une branche de décision distincte. Définir p99_limit_ms et peak_limit_ms pour imposer une limite indépendamment de la note. Le budget de temps est coopératif et ne remplace pas les délais côté transport.

## Mesurer les modèles récents

Les profils portent le nom provisoire modele-universel. Ils servent à comparer des configurations. Ils n’identifient aucun poids chargé.

- Les fichiers direct.json et reflexion.json reprennent les réglages d’échantillonnage des modes général et direct de la [fiche officielle Qwen3.6-35B-A3B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B). Le premier utilise une température de 0,7 et top_p de 0,8, le second 1,0 et 0,95. Les deux utilisent top_k de 20, min_p de 0, presence_penalty de 1,5 et repetition_penalty de 1. Les budgets de sortie sont expérimentaux. Le paramètre presence est réservé à vLLM dans ce module. Vérifier le gabarit et le mode de réflexion effectif sur le serveur. Le nom du fichier ne change pas ce mode.
- Pour des modèles avec effort explicite, utiliser raisonnement.json et ne déclarer que les niveaux réellement disponibles. Ne pas transposer les réglages d’une famille à une autre.
- Pour un hôte Python, mizan.measure_turn accepte les options de respond et un gate facultatif. Il rend le résultat filtré et les durées avant, pendant et après le rappel de génération. Afficher uniquement le texte autorisé. Une panne ne renvoie aucun brouillon.
- Pour Ollama, enregistrer dans un espace privé les compteurs de chaque réponse complète, une ligne JSON par tour, avec model, done, done_reason, total_duration, eval_count, eval_duration et éventuellement prompt_eval_count et prompt_eval_duration. Les textes peuvent être supprimés. Séparer modèles, versions, profils, modes et niveaux de concurrence. Le programme lit des compteurs locaux, sans serveur ni appel réseau.

~~~sh
python3 -I -B -S mesure_sorties.py mesures.jsonl
~~~

Les durées Ollama sont en nanosecondes. Le débit de décodage est le nombre de jetons générés divisé par la durée de décodage en secondes. La synthèse indique le nombre de réponses exclues et renvoie un code non nul en cas de rejet. P95 à partir de 20 observations et P99 à partir de 100. Les statistiques de vitesse sur les seules réponses terminées peuvent être optimistes si des tours expirent. Analyser séparément les refus. Ne pas assimiler le temps jusqu’au premier jeton au temps jusqu’au premier texte publiable.

Pour le prochain essai, comparer les profils sur les mêmes questions et les mêmes niveaux de charge. Distinguer démarrage à froid, cache chaud, prompt et sortie, médianes et ralentissements rares. Utiliser un jeu réservé, inclure arabe et français et conserver les références exactes. Relever au moins 100 tours valides par condition avant de comparer les P99. Fixer en amont les limites de latence et arrêter en cas de régression critique.

Documentation technique [Ollama](https://docs.ollama.com/api/chat), [métriques vLLM](https://docs.vllm.ai/en/latest/benchmarking/cli/), [paramètres vLLM](https://docs.vllm.ai/en/latest/api/vllm/sampling_params/), [optimisation de la latence](https://developers.openai.com/api/docs/guides/latency-optimization).

## Reproduction

249 tests ciblés et 14 tests complémentaires exécutés séparément. La suite historique entière et un essai de longue durée sur GPU restent hors périmètre. Les anciennes mesures local.1 et local.2 sont conservées à titre historique.

Depuis la racine extraite, copier mizan/stabilite dans un dossier jetable hors du dépôt. Placer les dépendances de pytest 9.2 dans un dossier offline adjacent à cette copie. Linux et libseccomp sont nécessaires au banc isolé. Utiliser les chemins absolus de la copie du banc et des deux dépôts.

~~~sh
python3 -B -S "$BANC/lab.py" "$LOCAL3" core
python3 -B -S "$BANC/lab.py" "$LOCAL3" longrun
python3 -B -S "$BANC/lab.py" "$LOCAL3" timing
python3 -B -S "$BANC/lab.py" "$LOCAL2" profile_turn
python3 -B -S "$BANC/lab.py" "$LOCAL2" drift
python3 -B -S "$BANC/lab.py" "$LOCAL3" drift
python3 -B -S "$BANC/lab.py" "$LOCAL3" tests tests/test_mizan_timing.py tests/test_mizan_stress.py tests/test_mizan.py tests/test_unified_anchor.py tests/test_host_publication.py tests/test_local_storage_fence.py tests/test_local_binding.py tests/test_tawhid.py tests/test_mizan_metrics.py
~~~

Les mesures brutes et les scripts se trouvent dans mizan/stabilite. Les durées sont propres à l’hôte et à sa charge.
