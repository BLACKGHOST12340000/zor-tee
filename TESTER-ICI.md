> Archive des essais antérieurs. Pour local.6, commencer par [LIRE-DABORD.md](LIRE-DABORD.md).

# ZOR-TEE · local.2 · Essai local de reprise et de traitement par lots

Cette copie expérimentale est fondée sur ZOR-TEE 11.20.0, révision ed30e717f61089b6367a78e79e8ced9aef1abf46. Elle conserve le numéro de version d’origine pour les tests de compatibilité. Le manifeste distingue cette copie du dépôt officiel. Les 387 chemins de la révision sont présents. Les 15 modules modifiés sont répertoriés dans [modules.csv](qualification_locale/modules.csv). Les tests d’origine, les axiomes et les corpus sont inchangés.

## Avant de réutiliser des données

Lire le [contrôle avant envoi](qualification_locale/Avant-envoi.md). Conserver les anciennes sessions avec leur version et leurs reçus. Créer une nouvelle session de test dans un dossier réel et neuf. Le contrôle de politique peut refuser une session créée avec un autre code.

Si la synchronisation du dossier échoue après le remplacement du fichier, la nouvelle entrée peut être présente. RAG et Hifz peuvent lever `CommitUncertainError`, une sous-classe de `OSError`. La capture anti-amnésie indique un refus. Cesser d’utiliser cette instance, conserver une copie du fichier, corriger la cause de l’erreur, rouvrir avec la même clé et vérifier les entrées avant tout nouvel ajout. Éviter les tentatives automatiques.

## Premier essai en une commande

Extraire tout le ZIP dans un dossier neuf. Ouvrir un terminal dans le dossier contenant ce guide. L’essai a été vérifié avec Python 3.12.16 sous Linux, sans installation ni service réseau.

~~~bash
python3 -B -I -S essai_local.py
~~~

Sous Windows, utiliser par exemple `py -3.12 -B -I -S essai_local.py`. Les garanties de synchronisation des répertoires et les tests d’arrêt brutal ont été vérifiés uniquement sous Linux.

Ce programme vérifie les fichiers livrés, traite quatre réponses, relit des références et une mémoire Hifz temporaire, simule deux interruptions et contrôle la liaison du journal au point unifié. Il s’arrête sur erreur. La dernière ligne attendue est « Essai terminé. Données temporaires supprimées. » Il utilise des clés aléatoires et des dossiers jetables. Il n’active ni ancrage permanent, ni processus en arrière-plan.

Le manifeste détecte les différences par rapport aux fichiers de la copie livrée. Un manifeste conservé dans le même dossier ne constitue pas une preuve indépendante d’origine.

## Tester plusieurs réponses avec une seule exécution

Sous Linux ou macOS, depuis la racine extraite, lancer les commandes suivantes.

~~~bash
export PYTHONPATH="$PWD/src"
export ZOR_DIFFUSE=0
python3 -B -m zor_tee.cli batch guard < exemples-lot.json
~~~

Sous PowerShell, la commande équivalente pour le lot d’exemple est la suivante.

~~~powershell
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
$env:ZOR_DIFFUSE = '0'
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -LiteralPath exemples-lot.json -Raw -Encoding UTF8 | py -3.12 -B -m zor_tee.cli batch guard
~~~

Le lot est un tableau JSON de 1 à 256 objets. Les deux champs texte `query` et `response` sont obligatoires. Le premier exemple contient deux phrases appartenant à une seule réponse. Les lignes suivantes sont indépendantes. La dernière réponse est vide et doit être bloquée. Ce lot de démonstration rend donc le code de sortie 1. Le résultat garde l’ordre, les motifs, les couches et `unanalyzed_chars`.

| Code | Signification pour Guard |
|---|---|
| 0 | Tous les éléments du lot sont autorisés par Guard. |
| 1 | Au moins un élément est bloqué. Lire chaque résultat individuellement. |
| 2 | Entrée ou opération refusée. Aucun lot partiel à exploiter. |

Limites du nouveau mode en ligne de commande, 4 Mio de JSON UTF-8, un million de caractères cumulés pour Guard, 20 000 caractères maximum par question. Un même texte sous deux questions peut produire deux résultats différents. Ne pas découper une réponse pour contourner les limites du moteur. Conserver le contrôle indépendant des sources, de la couverture et de l’affichage.

~~~bash
printf '%s' '["quran:112:1","quran:49:6"]' | python3 -B -m zor_tee.cli batch tanzil resources/tanzil/tanzil-uthmani-v1.1-original.txt
printf '%s' '["bukhari:1","unknown:99"]' | python3 -B -m zor_tee.cli batch m10
~~~

La valeur JSON `null` signale une référence absente de cette source. Le catalogue M10 ne confère aucun grade. Chaque lot vérifie à nouveau les données correspondantes. Pour Hifz, utiliser la méthode existante `store.learn_many([(question, réponse), ...])` sur un magasin de test avec clé dédiée. Le traitement examine chaque paire et sauvegarde le lot une fois. Vérifier chaque résultat et attendre la réussite de la sauvegarde. Un échec d’écriture après remplacement rend l’état incertain. Rouvrir, contrôler et rapprocher les données avant une nouvelle tentative.

## Reprendre une session documentaire signée

**Créer une session de test neuve avec cette copie.** Le contenu des modules entre dans l’empreinte de politique. Les sessions créées sous une autre révision peuvent légitimement être refusées. Conserver l’ancienne version, ses fichiers et ses reçus pour les relire avec leur environnement d’origine. Aucune migration forcée n’est prévue.

1. Configurer `ZOR_HOST_JOURNAL_SECRET` dans le processus hôte avec un secret dédié, généré et conservé hors du dossier de session. L’essai autonome n’en a pas besoin.
2. Après chaque appel réussi à `init`, `next`, `submit` ou `close`, conserver **l’objet JSON du champ checkpoint seul** dans un stockage indépendant, protégé contre le retour à une ancienne version. Conserver aussi le reçu précédent jusqu’à confirmation du suivant. Les commandes de lecture peuvent vérifier la continuité depuis un reçu antérieur. Les commandes d’écriture exigent la tête exacte lorsqu’un reçu est fourni.
3. Après une interruption, conserver une copie de l’état. En cas de refus de réouverture après un ajout au journal, lancer la commande suivante avec le dernier reçu conservé par l’hôte.

~~~bash
python3 -B -m zor_tee.host_session recover --state ./session-test --expected-checkpoint ../recus/dernier.json
~~~

4. Vérifier `journal_verified`, `journal_seq`, `remaining` et les observations, puis conserver le nouveau reçu séparément. Le champ `recovered` est vrai si les fichiers ont été réparés. Une seconde exécution sur un état cohérent ne crée aucune entrée. Ne pas renvoyer une réponse déjà observée.

Cette commande traite une seule transition complète et authentifiée d’offre, de soumission ou de clôture. Elle vérifie la politique, le catalogue, la session, le reçu local et le reçu externe. Le reçu indépendant doit correspondre à la dernière entrée ou à son prédécesseur direct. Elle refuse les journaux tronqués, les états non signés, les fichiers nécessaires absents, les preuves incohérentes et les changements de politique. Une initialisation interrompue avant la première sauvegarde complète exige un nouveau dossier. Conserver les preuves en cas de refus. La commande ne tronque rien, ne réévalue aucune réponse et ne crée aucun crédit.

## Portée du Gardien

- Le contrôle ordinaire de `unified_anchor.verify_checkpoint` continue de traiter la position de journal comme une déclaration.
- `unified_anchor.verify_journal_checkpoint` vérifie aussi un journal non vide avec sa propre clé, le reçu de journal attendu et l’empreinte indépendante du point unifié. Voir [l’essai](essai_local.py) et [les tests de liaison](tests/test_local_binding.py). C’est une observation à un instant donné. La conservation des reçus externes reste à la charge de l’hôte.
- Le contrôle des règles conserve son périmètre d’origine de 34 modules Python, sept JSON et des tables actives. Le manifeste de livraison couvre les 53 modules. Ni l’un ni l’autre n’authentifie la génération par un fournisseur.
- Le format de session reste fondé sur un journal et des fichiers locaux. La reprise est explicite et contrôlée. Aucune migration SQLite, aucune réplication externe et aucune activation automatique supplémentaire n’ont été introduites. La suspension et la révocation d’Ancrage sont conservées.

Les mesures, les limites et les instructions de reproduction sont dans [qualification_locale](qualification_locale/README.md).
