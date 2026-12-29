# Pilote 08 · Mesurer sur les moteurs locaux

Python 3.10 ou plus récent. Ouvrir le terminal à la racine du dossier extrait. Sous Windows, remplacer python3 par py -3. Aucun paquet supplémentaire requis pour le lanceur. Utiliser uniquement des moteurs locaux de confiance sans relais distant. Ollama peut charger un modèle déjà présent en mémoire à la première génération. LM Studio doit déjà avoir chargé ses modèles. Le lanceur ne télécharge rien, ne modifie aucun profil permanent et ne demande jamais de clé dans la ligne de commande. Pour LM Studio, la variable MIZAN_LM_TOKEN est facultative si le serveur impose une authentification.

## 1. Détection sans génération

~~~sh
python3 -I -B -S etude08/local.py
~~~

Lire choices. Le code de sortie 2 indique qu’aucun modèle éligible n’a été trouvé. Utiliser --ollama-port ou --lmstudio-port pour des ports personnalisés. Les connexions se limitent à 127.0.0.1.

## 2. Campagne

Pour tous les modèles éligibles, avec les mêmes questions et un dossier neuf, lancer la commande suivante. Attention à la durée sur une machine lente. Chaque modèle peut recevoir jusqu’à 1 772 demandes de génération. Le maximum comprend 260 demandes de sonde, 72 questions témoins, 720 de sélection et 720 de réserve. Le traitement est séquentiel. Les lectures adaptatives peuvent réduire ce nombre. Le lanceur ne reprend pas une campagne interrompue.

~~~sh
python3 -I -B -S etude08/local.py --tous --sortie mesures-08
~~~

Pour limiter la campagne à un seul modèle, remplacer le nom entre guillemets par une entrée exacte de choices.

~~~sh
python3 -I -B -S etude08/local.py --modele "ollama/NOM" --sortie avant
~~~

## 3. Comparaison après changement de moteur ou de quantification

Conserver avant/ancre.json. Après la modification, relancer la détection, puis utiliser le nom exact du modèle actuel. Le dossier de sortie doit être neuf.

~~~sh
python3 -I -B -S etude08/local.py --modele "lmstudio/INSTANCE" --precedent avant/ancre.json --sortie apres
~~~

Un nom différent est admis. Comparer les modèles un à un. Pour une campagne précédente avec --tous, l’ancre est dans le répertoire essai-XX correspondant. Le fichier derive.json distingue métadonnées modifiées, options de référence différentes, sorties changées et écart d’exactitude. Une différence de sortie peut également provenir de l’échantillonnage. Pour isoler la quantification, garder moteur, modèle source, paramètres, gabarit et matériel identiques et répéter la mesure de référence. Une variation simultanée de plusieurs facteurs ne permet pas une attribution causale.

## 4. Interprétation et partage

- capacites.json sépare les paramètres acceptés, refusés et ceux ayant un effet observable. native_verified vide signifie que les valeurs internes n’ont pas été attestées.
- plan.json et choix.json enregistrent le protocole et le finaliste avant la réserve. journal.jsonl permet de contrôler les réponses correctes, les jetons et les durées, sans texte brut généré.
- resultat.json indique review pour un signal à examiner, uncertain pour une réserve insuffisante, futility pour une impossibilité d’atteindre le seuil statistique, critical pour une erreur critique et guardrail pour une limite de qualité ou de ressources. no_candidate indique une sélection sans candidat admissible. Aucun statut n’active un réglage.
- comparaison.json compare uniquement les profils témoins sur les 72 questions communes. Vérifier les réglages réellement demandés, les moteurs pouvant avoir des options différentes.
- Un dossier incomplet après interruption ne valide rien. Les sorties peuvent contenir noms de modèles et informations de configuration. Vérifier leur contenu avant partage.

Les fiches reposent sur des comparaisons numériques courtes en français, anglais et arabe. Les verdicts concernent exclusivement ces tâches. Ils ne mesurent pas la fidélité doctrinale ou les réponses longues.
