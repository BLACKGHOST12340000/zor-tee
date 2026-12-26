# Contrôle avant envoi de ZOR-TEE 11.20.0-local.2

26 décembre 2026 · Linux, Python 3.12.16 · Travail sur copies temporaires, réseau bloqué pendant les essais.

**Décision proposée** — Écarter local.1 pour les données persistantes. Tester local.2 dans un dossier neuf et passer par une branche de revue. L’essai ne couvre ni Windows, ni les volumes réseau, ni une coupure électrique réelle. Le dépôt GitHub public est resté inchangé.

## Incident reproduit deux fois

Le banc injecte une erreur uniquement sur la synchronisation du répertoire après remplacement du fichier. Sur la référence Git, les trois chemins testés ne déclenchent pas cette erreur car ils n’effectuent pas cette synchronisation. Sur local.1, une première entrée est visible dans le fichier et absente de la mémoire après l’erreur. Un second ajout différent sur la même instance RAG ou anti-amnésie annonce un succès et laisse une seule entrée au lieu de deux. Hifz recharge le fichier sur le chemin testé et conserve les deux entrées.

Dans local.2, les trois magasins refusent les sauvegardes suivantes sur l’instance concernée. Un nouvel objet relit le fichier, puis un ajout conserve la première entrée. Un échec avant remplacement permet de réessayer. Le test d’import vérifie aussi le retrait des données ajoutées en mémoire lors d’un échec de sauvegarde. La protection s’applique à l’instance qui a détecté le problème. Elle ne coordonne pas toutes les copies ouvertes indépendamment et ne prouve pas la durabilité après une coupure.

Autre changement de compatibilité, RAG et Hifz refusent désormais un chemin passant par un lien symbolique avant la création du fichier. Dans local.1, ils pouvaient le créer puis signaler un refus. La mémoire anti-amnésie conserve sa résolution du chemin canonique. Utiliser des répertoires de confiance, sans lien.

Les trois traces `mesures/stockage-*.json` conservent les résultats du banc `storage.py`. Le champ `disk` indique le nombre d’entrées après réouverture immédiate, `after` le nombre après le deuxième essai et `end` le nombre après un troisième ajout sur une nouvelle instance. La simulation ne coupe jamais le courant.

## Vérification fonctionnelle

La référence correspond aux 387 fichiers de BLACKGHOST12340000/zor-tee, branche master, révision ed30e717f61089b6367a78e79e8ced9aef1abf46. Le contrôle a comparé les fichiers de référence aux identifiants Git. Les 15 modules modifiés sont inventoriés dans `modules.csv`. Entre les deux ZIP, quatre modules de production changent, ainsi que les essais et les documents. Les tests du projet d’origine sont intacts.

| Version | Réussis | Échec | Ignorés | Écartés |
|---|---:|---:|---:|---:|
| Référence | 2 821 | 1 | 41 | 5 |
| local.1, extraite du ZIP | 2 848 | 1 | 41 | 5 |
| local.2 | 2 857 | 1 | 41 | 5 |

La sélection de référence a été exécutée en une fois. Les deux autres versions ont été revérifiées en quatre groupes sur des copies distinctes. Les 2 890 identifiants communs à local.1 et local.2 ont le même statut. Les neuf nouveaux tests réussissent. Les douze sous-tests réussis par version sont comptés séparément. Voir `mesures/tests-local2.txt`.

L’échec commun vient de `tests/test_fix_v10915.py`, ligne 265. Le test exige un préfixe `/tmp` absent ici. Le contrôle supplémentaire du répertoire indiqué par TMPDIR réussit. Les tests ignorés dépendent notamment de composants optionnels. Cinq tests HTTP ont été écartés pour conserver l’isolation réseau. Avant fusion, rejouer le test d’origine dans un environnement avec /tmp, puis les scénarios facultatifs et réseau dans un environnement approprié.

La nouvelle exécution de 376 cas dans les deux ordres a donné les mêmes empreintes que la référence pour les quatre sorties par cas, soit 3 008 comparaisons. Les fichiers de parité conservés sont identiques octet par octet aux nouveaux résultats. La comparaison concerne les verdicts, le contrôle des chaînes simples, la validation Hifz et le diagnostic documentaire. Elle ne garantit pas l’exactitude de chaque réponse.

## Performances de local.2 face à la référence

Médianes en millisecondes après une paire de préparation. Les essais alternent l’ordre de passage. La dernière colonne indique combien de fois local.2 est plus rapide.

| Travail | Référence | local.2 | Paires favorables |
|---|---:|---:|---:|
| M10, 32 références | 44,11 | 2,00 | 30/30 |
| Tanzil, 4 passages | 85,29 | 21,35 | 30/30 |
| Diagnostic, 8 réponses | 59,47 | 23,95 | 30/30 |
| Enveloppe, 8 chaînes | 33,39 | 18,94 | 27/30 |
| Gardien chargé, 8 réponses | 16,94 | 17,49 | 14/30 |
| Hifz, lot contre lot | 41,05 | 28,86 | 25/30 |
| Hifz, 8 écritures contre un lot | 205,66 | 31,38 | 30/30 |
| Session, 4 soumissions groupées | 388,46 | 350,01 | 4/6 |
| Démarrage, 4 processus contre un | 2 830,18 | 759,94 | 6/6 |

La première série sur le Gardien chargé montre une hausse de 3,2 % du temps médian. Trois répétitions indépendantes de 100 paires donnent des réductions de 3,8 %, 2,5 % et 7,8 %. Sur ces seules 300 paires, la médiane passe de 21,66 à 21,08 ms et local.2 gagne 173 fois. Le sens de l’écart varie selon la série. Aucun gain stable sur ce chemin ne doit être promis. Les 73,1 % au démarrage dépendent du regroupement des processus. Les gains des différentes lignes ne s’additionnent pas.

## Reproduction

Préparer le banc séparé et les deux copies selon README.md. Depuis le dossier du banc, utiliser les mêmes variables REF et LOCAL. Le dernier script est à lancer trois fois en conservant chaque fichier produit avant la série suivante. Le banc de temps réécrit `qualification_locale/results/paired.json`.

~~~bash
python3 -B -S qualification_locale/iso.py "$REF" storage
python3 -B -S qualification_locale/iso.py "$LOCAL" storage
python3 -B -S qualification_locale/iso.py "$LOCAL" tests tests/test_local_storage_fence.py
python3 -B -S qualification_locale/synthese.py qualification_locale/mesures/paired-local2.json
python3 -B -S qualification_locale/guard_repeat.py "$REF" "$LOCAL"
~~~

Les mesures brutes des répétitions figurent dans `mesures/guard-1.json`, `guard-2.json` et `guard-3.json`. Conserver la version associée à chaque état signé et vérifier les reçus indépendants. Pour la première prise en main, suivre TESTER-ICI.md à la racine.
