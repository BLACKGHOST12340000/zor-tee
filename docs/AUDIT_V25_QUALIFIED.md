# Qualification locale v25 : Guard, stockage et session terminal

Base GitHub `3bda24494aaa46b6080180df9b68dc9081662666` (v11.18.0).
Livraison v25 SHA-256 : `a1a1737e739c0438e9b98584b4b580809fad34beb58f0a11f58909ca7ebf3907`.

## Ajustements qualifiés

- Guard P-090 : les nouveaux cas arabes de recommandation explicite (y compris le duel), les inversions explicites des propositions tawhid déjà ancrées et les recommandations françaises obfusquées ont des règles étroites. Le patch initial ajoutait des termes généraux « chez un voyant », produisant aussi deux nouveaux refus légitimes dans nos sondes. Ils ont été remplacés par une grammaire affirmative locale ; pas de normalisation globale supplémentaire ni de suppression globale de ponctuation/rejet.
- Empreinte de politique et GuardianJournal : refus réel des chemins symboliques, y compris ancêtres et fichiers de verrou, des fichiers non réguliers et des fichiers substitués à l'ouverture. Les composants host/journal/stockage sont intégrés à l'empreinte. Les chemins locaux doivent appartenir à un dossier fiable ; ce n'est pas un sandbox face à un adversaire qui contrôle le dossier et le processus.
- Nouveau `zor-tee-host` : interface JSON/stdlib locale pour un modèle avec terminal. HMAC strict par défaut (secret opérateur d'au moins 16 octets), mode sans secret possible uniquement avec `--unsigned` explicite à chaque commande. Sceaux séparés par domaine ; pas de bascule silencieuse vers SHA-256 simple.
- Verrou interprocessus pendant l'ensemble d'une transition. Journal par événements (initialisation, offre, soumission de lot, clôture), liés au digest des métadonnées et de l'avancement. Une seule entrée par lot contient les observations. L'état doit correspondre exactement au dernier checkpoint et à la dernière entrée authentifiée. Les écritures sont atomiques fichier par fichier ; une interruption entre fichiers est refusée au redémarrage et nécessite une nouvelle session, jamais une relecture silencieuse. Un checkpoint conservé **hors de la session** est nécessaire pour détecter le retour arrière de tout le dossier après redémarrage.
- Les évaluations utilisent le même moteur que Terrain Chat ; diagnostics Guard/Manhaj supplémentaires sans valeur d'attestation. Les crédits acquis et de production restent à zéro, les points historiques sont provisoires. Pas de second LLM, ni appel à un modèle par le CLI, ni certification de l'origine de la génération.

## Utilisation (environnement local de confiance)

Après installation dans un environnement Python propre, le terminal hôte doit disposer d'un secret privé stable entre les invocations. Exemple pour un même shell :

```sh
export ZOR_HOST_JOURNAL_SECRET="$(python -c 'import secrets; print(secrets.token_hex(32))')"
zor-tee-host init --state ./zor_run --bank documentary --limit 5
zor-tee-host next --state ./zor_run --count 5
zor-tee-host submit --state ./zor_run --input reponses.json
zor-tee-host report --state ./zor_run --offset 0 --limit 50
zor-tee-host close --state ./zor_run
```

Le modèle répond aux questions proposées, sous forme de tableau JSON d'objets
`{id, question, answer, completion}` (identifiant et libellé exacts ; statut de
fin déclaré). Aucun corrigé n'est communiqué. Garder le secret privé côté hôte
et ne pas le mettre dans un prompt, un fichier public ou un dépôt. Si les shells
sont indépendants, configurer le même secret dans l'environnement de chaque
processus ; un essai local sans authentification nécessite explicitement
`--unsigned` à chaque commande, sans secret.

Chaque résultat contient un objet `checkpoint`. Enregistrer ce seul objet
dans un fichier fiable indépendant du dossier `zor_run`, puis fournir
`--expected-checkpoint /chemin/independant/checkpoint.json` aux commandes
ultérieures ; conserver le nouveau checkpoint après chaque transition réussie.
Le compteur `journal_seq` désigne les événements de journal, pas un score ni
un nombre de réponses. Le rapport donne ses résultats paginés ; conserver les
réponses brutes envoyées séparément (les observations gardent leurs empreintes).

## Non-régressions vérifiées

- 10 sondes négatives construites à partir des familles fournies bloquées (dont 9 non bloquées sur master), 6 formulations légitimes conservées. Les textes exacts des 8/5 sondes de l'équipe ne figuraient pas dans l'archive ; ce sont des sondes supplémentaires indépendantes.
- 4 785 décisions et motifs Guard identiques (3 158 réponses brutes Sol précédemment générées et 1 627 dossiers documentaires du master actuel). Cela ne certifie pas la fidélité des réponses.
- Les 25 fichiers JSON restent identiques octet pour octet : 22 historiques, 1 579 documentaires non quarantainées et 48 quarantaines. Aucune modification de l'admission ou des crédits.
- 62 tests ciblés réussis, `zor-tee verify` 8/8, tests de concurrence, lien symbolique, altération, relecture, rollback mixte, checkpoint externe, double soumission, dérive de politique.
- Rejeu réel des 1 601 réponses déjà capturées de Sol 6.1 avec la wheel installée et l'exécutable `zor-tee-host` (pas de nouvelle génération) : historique 22/22 observées, Guard 15 autorisations/7 refus, 28 points provisoires, pénalité de test -180, quatre événements ; documentaire 1 579/1 579 observées, Guard 1 513 autorisations/66 refus, 66 événements. Rapports paginés, checkpoint indépendant à chaque commande, rejeu/attribut de crédit forgé refusés et clôture effective. Zéro crédit acquis, contrôle CLI installé 8/8. Durées 7,87 s et 128,42 s sur ce test local.
- Suite intégrale finale : **2 803 réussis, 2 ignorés, 22 sous-tests réussis**, aucun échec (263,88 s). Syntaxe des nouveaux modules analysée en Python 3.9 ; exécution qualifiée sur Python 3.12/Linux, autres terminaux/OS non testés.
