# Contrôle de langue avant affichage

Un `language_review(question, texte_final, langue)` fourni est exécuté
une seule fois, sur le texte exact candidat à l'affichage (original conservé
ou corrigé). Il précède le contrôle de portée. Il ne remplace ni la fidélité
aux sources, ni la revue de portée, ni les contrôles doctrinaux.

En mode `review`, ne pas passer l'argument si aucun contrôle linguistique
n'est configuré. En modes `comparative` et `doctrinal`, le callback reste
obligatoire. Une valeur explicite non appelable, y compris `None`, renvoie
`language_review_missing`. Lorsqu'un callback est configuré, la langue doit
être l'un des identifiants pris en charge (`fr`, `en`, `ar`), sinon
`language_invalid`. Seul le booléen `True` accepte ; un autre résultat
renvoie `language_unverified`, une exception `language_review_error`,
sans copier le brouillon ni le diagnostic interne.

Ces règles valent aussi pour la publication via Web et Hifz. Hifz rejette
une configuration linguistique invalide avant de consulter la mémoire.
Terrain fournit son réviseur requis au même point d'entrée pour éviter
de l'appeler une deuxième fois dans sa revue de portée.
