# MIZAN Auto 0.6 • Ollama et LM Studio

Ce banc d’essai local autonome ne modifie aucun profil permanent. Les seules entrées envoyées aux moteurs sont des exercices fictifs et les courtes demandes de sonde. Aucun document personnel n’est nécessaire. Utiliser des serveurs de confiance et des modèles déjà disponibles en local. Vérifier que le serveur ne relaie pas lui-même les appels vers un service distant. Utiliser un dossier neuf accessible en écriture.

## Lancement conseillé

1. Extraire le ZIP. Installer Python 3.10 ou plus récent si nécessaire. Le lanceur utilise seulement la bibliothèque standard.
2. Démarrer Ollama et/ou le serveur local de LM Studio. Charger dans LM Studio le modèle à examiner. Les modèles Ollama présents localement peuvent être chargés en mémoire par la première génération.
3. Sous Windows, ouvrir Demarrer.cmd. Sous macOS ou Linux, ouvrir un terminal dans le dossier extrait et exécuter la commande ci-dessous.
4. Choisir le numéro du modèle ou T pour tous les modèles éligibles. Commencer par la sonde. La détection seule ne lance aucune inférence.
5. Pour mesurer les réglages, relancer le guide et choisir le mode standard ou approfondi, puis la priorité. Le chemin du dossier de résultats apparaît en fin de campagne.

```sh
python3 -I -B -S mizan_auto.py guide
```

Sous Windows, remplacer python3 par py -3. Les raccourcis Windows et macOS sont fournis. Seul Linux a été testé ici.

## Utilisation directe

```sh
python3 -I -B -S mizan_auto.py detecter
python3 -I -B -S mizan_auto.py sonder --tous
python3 -I -B -S mizan_auto.py calibrer --tous --axe quality
python3 -I -B -S mizan_auto.py calibrer --tous --approfondi --axe ms
```

Remplacer --tous par --modele "ollama/nom:version" ou --modele "lmstudio/identifiant" en reprenant l’identifiant exact affiché. Répéter --modele pour un sous-ensemble. Les axes sont quality, ms et tokens. On peut spécifier --sortie avec un dossier qui n’existe pas encore. Sans argument, le script effectue seulement la détection.

Ollama est recherché sur 127.0.0.1 port 11434 et LM Studio sur 127.0.0.1 port 1234. Les options --ollama-port et --lmstudio-port permettent de changer les ports. Le script n’explore pas le réseau. Si l’API locale LM Studio impose une authentification, utiliser la variable d’environnement MIZAN_LM_TOKEN dans le terminal qui lance le programme. Ne jamais transmettre sa valeur dans un rapport. Le lanceur n’affiche pas cette variable.

| Mode | Nombre maximal de générations par modèle |
|---|---:|
| Détection | 0 |
| Sonde | 4 |
| Standard | 484 |
| Approfondi | 1 252 |

Ces maximums incluent la sonde. Avec T, multiplier par le nombre de modèles éligibles. Les appels sont séquentiels. Un modèle lent ou nécessitant de nombreux jetons de raisonnement peut dépasser le plafond de 64 jetons ou le délai de 90 secondes par échange HTTP. Les profils testent de courtes réponses structurées. Ils ne constituent pas des paramètres de production pour une réponse longue. Les campagnes ne se reprennent pas au milieu d’une réserve. Un nouveau lancement utilise une nouvelle graine.

## Lire les résultats

- inventaire.json décrit l’état, les modèles reconnus, les modèles non chargés de LM Studio et les exclusions. Les entrées Ollama déclarées distantes ou comportant « cloud » sont exclues par précaution.
- essai-XX/capacites.json distingue les options acceptées des valeurs natives vérifiées. Une option acceptée peut être ignorée. verified_native reste vide sans relecture effective.
- essai-XX/plan.json décrit la grille et les seuils. selection.json fige le finaliste avant la réserve. mesures.jsonl contient des mesures et verdicts, sans texte de réponse.
- BILAN.md compare les témoins sur 48 cas communs. resultat.json fournit les résultats détaillés, les ventilations par langue et les réglages candidats à réexaminer. Le champ activated reste faux.
- En cas de refus, consulter erreur.json. Les essais des autres modèles continuent. Un code de sortie 2 signale une indisponibilité ou un essai incomplet.

Pour comparer plusieurs machines, conserver la version du script, les conditions matérielles et le plan. Les campagnes séparées tirent des jeux différents. Utiliser une même invocation avec T pour une comparaison appariée locale. Examiner avant partage les noms de modèles et métadonnées matérielles dans les fichiers.

## Reproduction de la qualification

```sh
python3 -I -B -S verifier.py
python3 -B -S validation.py
python3 -B entrainer.py nouvelles-mesures
python3 -B transfert.py
```

Les tests de contrat ouvrent deux serveurs éphémères sur la boucle locale. Les deux dernières commandes seulement utilisent NumPy et scikit-learn. Voir le rapport. Le script bruit.py est une expérience préliminaire sur une grille réduite. La comparaison finale figure dans validation.py. Le fichier SHA256SUMS.txt permet de contrôler les copies après extraction.

## Reproduction depuis le dépôt

Les journaux de diagnostic locaux sont exclus. Pour régénérer le fichier volumineux de mesures synthétiques, lancer la commande d’entraînement ci-dessus. Avec les versions de `preuves/modeles/plan.json`, l’empreinte SHA-256 de référence de `nouvelles-mesures/mesures.jsonl` est `91f946695069d0aff54864032d3c19dd56ca4de528698ba3a4d52b66ca0a6f64`. Les temps de calcul du bilan dépendent de la machine.

## Pilote en observation

Un signal historique entraîne 48 générations supplémentaires pour le finaliste sur les mêmes questions que la référence. Les champs confirmed_for_review et suggested gardent leur sens historique. Vérifier shadow_status avant toute interprétation. critical indique une erreur critique, review_required une baisse de qualité ou une hausse des erreurs de source, de conclusion ou de format sur l’ensemble ou une langue. local_watch indique un écart limité à un sous-groupe plus fin. no_observed_loss signifie uniquement qu’aucune baisse groupée n’a été constatée. no_signal indique que le lot commun ne mesure que la référence. Les détails de réserve figurent dans history[].paired et ceux du bloc commun dans paired_common. Les groupes se recouvrent. Ne pas additionner leurs erreurs. Les suffixes 0 et 1 distinguent le libellé standard et reformulé.
