# Mizan 13 · Contradictions, sources, ambiguïtés et langues

**Décision** — Conserver la consigne directe. Les deux variantes obtiennent 104 réponses entièrement correctes chacune. Aucune paire ne les départage. Le contrôle renforcé n’a donc pas démontré de gain. Ces résultats portent sur une conversation et des exercices synthétiques structurés.

## Utilisation sans serveur

Joindre Mizan-Chat-13.py à un chat capable d’exécuter Python 3.10+ et de conserver des fichiers temporaires. Envoyer la consigne suivante.

> Exécute Mizan-Chat-13.py avec Python dans un dossier de session neuf. Réponds toi-même aux questions affichées en suivant la consigne de chaque lot. Ne consulte pas le corrigé, les questions futures ni le code du correcteur pour produire les réponses. Transmets les codes dans l’ordre avec --reponses. Effectue les quatre lots sans modifier les réponses enregistrées. Rapporte séparément les verdicts, les références, les affirmations injustifiées et les certitudes manquées. Ne déduis aucun réglage interne du modèle.

En terminal, lancer la première commande, puis la seconde avec les codes réels du lot à la place de la liste d’exemple. La première commande reprend aussi un essai interrompu. Sous Windows, remplacer python3 par py -3.

~~~sh
python3 -I -B -S Mizan-Chat-13.py essai
python3 -I -B -S Mizan-Chat-13.py essai --reponses YAC M- IABCD ...
~~~

Le script produit les questions et corrige les réponses fournies. Il n’appelle aucun service et ne modifie aucun réglage. L’agent ou l’utilisateur saisit les réponses. Utiliser uniquement des dossiers de session de confiance. L’empreinte des questions détecte les modifications accidentelles. Le protocole ne constitue pas un examen en aveugle contrôlé par un tiers.

## Les quatre épreuves

| Axe | Ce qui est testé | Limite |
|---|---|---|
| Contradictions imbriquées | Remonter deux relations numériques et vérifier la borne finale avant de conclure | Chaînes courtes, pas de cycle |
| Sources absentes | Distinguer une source complète, une relation sans ancrage et des identifiants voisins comme R et R1 | Les identifiants sont explicites |
| Ambiguïtés sémantiques | Évaluer les deux antécédents d’un pronom et signaler uniquement les lectures qui changent le verdict | Ambiguïté référentielle imposée, sans interprétation libre |
| Raisonnement multilingue | Enchaîner des écarts et des bornes exprimés en français, anglais et arabe dans une même question | Vocabulaire fermé, aucune mesure de traduction générale |

Les fiches A à D sont lues de gauche à droite, y compris pour l’arabe. Les valeurs sont entières. « X: 2 أقل من Y » indique X = Y − 2. Y signifie certain, N impossible, U possible sans certitude, C contradiction pertinente, M information absente et I verdict dépendant de l’antécédent. Ajouter toutes les lettres des fiches de la composante utile, même redondantes. Réunir les deux composantes pour un pronom. Une source manquante donne M-. Une incohérence sur un autre sujet ne rend pas la conclusion impossible.

## Session réalisée ici

Le générateur associe deux formulations à un même identifiant logique. Il change les sujets, valeurs de départ, positions et ordre des questions. Les 32 structures de sélection et les 72 de réserve sont disjointes par profil. Les types de tâches et le vocabulaire restent communs. La consigne directe ouvre la sélection, la consigne de contrôle ouvre la réserve.

| Axe | Sélection directe | Sélection contrôlée | Réserve directe | Réserve contrôlée |
|---|---:|---:|---:|---:|
| Contradictions | 8/8 | 8/8 | 18/18 | 18/18 |
| Sources absentes | 8/8 | 8/8 | 18/18 | 18/18 |
| Ambiguïtés | 8/8 | 8/8 | 18/18 | 18/18 |
| Langues | 8/8 | 8/8 | 18/18 | 18/18 |

Les 208 verdicts et leurs références sont corrects. Le corrigé contient 58 impossibilités, 40 contradictions, 34 absences, 28 certitudes, 28 incertitudes et 20 ambiguïtés décisives. Aucune affirmation certaine injustifiée ni certitude manquée sur cet ensemble. Le test des signes unilatéral retourne 1 par convention sans différence. La règle exige un avantage en sélection, au moins deux gains nets en réserve, p ≤ 0,01, aucune baisse par axe et aucune certitude injustifiée. Le statut obtenu est no_promotion.

**Contrôle complémentaire exploratoire** — Les quatre fiches étaient systématiquement pertinentes pour les conflits et pronoms de la série principale. Après ce constat, 24 questions mixtes ont été soumises au chat. Parmi elles, huit conflits pertinents, huit conflits à écarter et huit ambiguïtés mêlées à une contradiction. Les 24 réponses sont correctes. Les huit cas de conflit non pertinent avaient tous une conclusion négative. Huit variantes positives ont donc été contrôlées automatiquement parmi 24 inversions. Elles ne sont pas incluses dans les 232 réponses du chat. Le complément ne sert pas à sélectionner une consigne.

La session utilise le contexte partagé d’un seul assistant qui a également écrit le générateur. Les questions ont été traitées en cinq lots. Les catégories regroupées et la répétition de patrons facilitent la tâche. Le résultat ne mesure ni la stabilité intersessions ni un taux général de faux positifs. Il ne valide aucun changement de température, de quantification ou de moteur. Aucune publication GitHub.

## Vérification dans le ZIP

Les quatre lots, les questions, l’empreinte, les réponses complémentaires et le rapport se trouvent dans etude13/session. Depuis la racine extraite, exécuter les commandes suivantes.

~~~sh
python3 -I -B -S etude13/Mizan-Chat-13.py etude13/session
python3 -I -B -S etude13/verifier.py --questions
python3 -I -B -S etude13/verifier.py
~~~

Le premier correcteur propage les intervalles. Le second essaie les valeurs de 0 à 100, un domaine suffisant pour les seuils et écarts de ces cas générés. Les deux partagent la représentation structurée. Leur accord ne vérifie pas indépendamment le rendu linguistique. Le second script reproduit aussi 11 600 contrôles sur 50 graines et 24 inversions. Les contrôles automatisés ne sont pas des inférences de chat.
