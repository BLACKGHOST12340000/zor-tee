# MIZAN Auto — Qualification expérimentale du 28 décembre 2026

**Décision.** Le lanceur est prêt pour les essais locaux sur Ollama et LM Studio. Aucune valeur native de température du modèle de chat n’est recommandée. Les deux serveurs étaient injoignables sur la machine de qualification. Les essais sur les interfaces ont utilisé deux serveurs HTTP de test. Deux classificateurs de texte ont été réellement entraînés sur CPU, pour une tâche restreinte sur des données synthétiques.

Le dossier restauré contenait le noyau 0.2. Les archives 0.3 à 0.5 étaient absentes. MIZAN Auto 0.6 est un outil autonome de mesure. Il ne remplace pas la distribution 0.5, ne réexécute pas ses tests et n’atteste pas la conformité de Guard ni des sept axes historiques. Aucun dépôt ou compte n’a été modifié.

## Détection et paramètres

Deux consultations simultanées de la boucle locale recensent les modèles Ollama et les instances chargées de LM Studio. L’absence d’un service laisse l’autre utilisable. Les métadonnées incluent l’identité du modèle, le contexte ou les capacités quand le moteur les annonce. L’identité déclarée est vérifiée entre les phases et l’identifiant de sortie à chaque génération. Un écart arrête l’essai. Les réglages envoyés sont limités à la requête. Les sondes examinent la limite de sortie, la température, top-p et top-k. La grille modifie un paramètre à la fois. Top-k est sondé mais ne fait pas partie des profils comparés. La détection ne garantit pas la prise en compte de chaque option.

Les chemins utilisés sont documentés par [Ollama, inventaire](https://docs.ollama.com/api/tags), [Ollama, génération](https://docs.ollama.com/api/generate), [LM Studio, modèles](https://lmstudio.ai/docs/developer/rest/list) et [LM Studio, chat](https://lmstudio.ai/docs/developer/rest/chat). Le client demande store=false pour LM Studio. Il ne contrôle pas les journaux du serveur.

## Calibration et ancrage

Chaque exercice contient trois fiches fictives sur des quantités entières positives ou nulles, avec égalités et bornes strictes ou inclusives. Le moteur doit décider si une proposition est certaine, impossible ou indéterminée, puis identifier la fiche ou l’absence du sujet. Le corrigé découle de l’inclusion ou de la disjonction des intervalles. Une bonne décision avec la mauvaise fiche vaut zéro. Une certitude structurée injustifiée face à des données insuffisantes et une sortie tronquée sont critiques. Un format invalide compte comme une erreur. Pour LM Studio, atteindre la limite est considéré par prudence comme une troncature possible. La tâche évalue les liens entre quantité, formulation et source. Elle ne prouve pas la fidélité d’un raisonnement libre ou d’une interprétation religieuse.

Chaque bloc de douze cas contient les quatre situations en français, anglais et arabe. Les profils reçoivent les mêmes questions en ordre de passage tournant. Le témoin demande jusqu’à 64 jetons, température 0,2 et top-p 0,9 si ces options sont acceptées. Les alternatives testent séparément 32 jetons, température zéro et top-p 0,75.

| Étape | Standard | Approfondi |
|---|---:|---:|
| Sélection par profil | 48 | 96 |
| Première confirmation par profil | 48 | 192 |
| Confirmation cumulée maximale | 96 | 384 |
| Comparaison finale des témoins | 48 | 48 |

Aucune réserve n’est ouverte sans candidat admissible. Le choix tient compte de la qualité, de la latence médiane, du p95 et des jetons. Les configurations dominées et les erreurs critiques sont écartées. Le candidat doit atteindre 90/100. L’objectif qualité exige au moins deux points de gain moyen avec une hausse plafonnée à 25 % pour les trois ressources. Les objectifs rapidité ou coût exigent une baisse de 5 % sur l’axe choisi sans perte individuelle de qualité ni hausse des autres mesures. Les jetons mesurent une charge, pas un prix. Un moteur peut avoir un autre tokeniseur.

Les comparaisons de réserve utilisent un test exact des signes unilatéral hors égalités. Le seuil par examen est 0,01 divisé par deux et par le nombre de modèles de la campagne. La confirmation requiert aussi l’absence de recul moyen sur chacune des deux familles de formulations. La collecte s’arrête si le signal est suffisant ou une erreur critique apparaît. Une validation indépendante demeure nécessaire avant tout déploiement. Le test suppose des signes indépendants et équiprobables sous l’hypothèse d’égalité. Les gabarits apparentés, le cache du serveur et les variations de charge peuvent limiter cette hypothèse.

## Simulations appariées

Chaque ligne utilise 500 graines, quatre profils et des réponses binaires synthétiques à coût et temps constants. Les modes partagent les premiers tirages. Ce protocole isole la sélection statistique, sans simuler les erreurs critiques, les différences linguistiques ni les pannes. La taille d’effet est exprimée en taux de réponses correctes.

| Situation | Standard | Approfondi |
|---|---:|---:|
| Égalité à 94 %, faux signal | 1/500 | 1/500 |
| 90 % vers 97 %, bon concurrent confirmé | 78/500 | 427/500 |
| 80 % vers 98 %, bon concurrent confirmé | 469/500 | 500/500 |

Dans le scénario intermédiaire standard, il y a aussi un signal en faveur d’un mauvais concurrent. Avec le mode approfondi, la décision favorable est intervenue dès le premier examen dans 239 cas sur 500. La sensibilité accrue est obtenue en augmentant le budget. Ces fréquences ne garantissent aucun résultat pour un modèle réel. Les seuils tiennent compte d’un moteur dans cette simulation. La comparaison simultanée de deux moteurs est plus stricte.

## Deux moteurs de classification entraînés localement

Python 3.12, NumPy et scikit-learn. Les versions sont consignées dans preuves/modeles/plan.json. Le parseur identifie la fiche par le sujet et fournit les expressions de borne, le sens de la différence et sa taille plafonnée à deux. La relation est apprise par une régression logistique et un perceptron multicouche. Le choix de la fiche est donc assisté par le programme. Les deux modèles utilisent 9 600 cas d’apprentissage, 360 de sélection et 600 de réserve. Les identifiants sont distincts, mais les gabarits et certaines représentations sont partagés. La réserve n’est pas un échantillon externe de dialogue.

La température est appliquée aux probabilités de classe, avec vérification de la normalisation et du changement de distribution. Elle ne change pas l’ordre des classes. Le score de calibration vaut 100 × (1 − erreur quadratique multiclasse / 2). Il est distinct du taux de bonnes réponses. Les comparaisons groupent les représentations identiques dans chaque partition, soit 259 groupes sur la réserve.

| Classificateur | Température concurrente | Score moyen par cas, témoin → concurrent | Exactitude inchangée |
|---|---:|---:|---:|
| Logistique | 0,80 | 88,624 → 88,786 | 82,67 % |
| Neuronal | 0,55 | 99,363 → 99,895 | 100 % |

Le diagnostic spécifique aux probabilités a retenu ces deux candidats sur les formulations habituelles. Le seuil du banc de classification est de 0,1 point sur le score de probabilité et ne remplace pas les critères du lanceur conversationnel.

**Contre-épreuve sur 600 autres questions.** Le même contenu numérique est formulé deux fois, d’abord avec le vocabulaire d’apprentissage, puis avec des synonymes. L’exactitude logistique tombe de 81,33 % à 50,33 %, celle du réseau de 100 % à 52,83 %. Sur les formulations nouvelles, réduire la température fait baisser le score de 56,64 à 55,14 et de 70,97 à 65,57. Les deux réglages ont donc été rejetés pour un usage général. C’est la raison de la vérification séparée des formulations durant la réserve du lanceur.

## Traces et limites

Les 16 essais de verifier.py couvrent les deux contrats HTTP, le guide, les réponses tronquées ou incohérentes, l’absence d’un service, les identités, les partitions et les rejets statistiques. Un premier essai avait révélé l’acceptation d’une latence non finie. Cette entrée est désormais refusée. Le test HTTP du choix du profil utilise une durée fixe pour séparer le protocole de la variabilité de la machine. Le test du guide utilise le temps HTTP du simulateur sans imposer de profil gagnant.

Les deux moteurs génératifs restent à tester sur la machine où ils sont installés. Les dossiers de résultats ne contiennent pas de texte de réponse. Vérifier les identifiants de modèles avant de les communiquer. Les essais effectués ici ne valident pas la vitesse réelle d’un GPU ni les coûts facturés.
