# Revue de portée obligatoire

Toute publication via `host_publication.decide_display` exige un évaluateur
de portée fiable fourni par l'hôte. Il examine la question et le texte exact
qui serait affiché, après les contrôles de fidélité et de politique, y compris
après correction. Il vérifie que le texte répond au bon sujet et couvre les
points nécessaires ; une citation fidèle n'établit pas cette pertinence.

Migrer les appels en ajoutant
`coverage_review(question, texte_final)` ; seul un booléen `True`
autorise l'affichage. L'option historique `require_coverage` peut être omise ;
sa valeur par défaut est désormais `True` et une autre valeur retient la
réponse (`coverage_required`). Sans évaluateur : `coverage_review_missing`.
Un refus ou une exception renvoie respectivement `coverage_unconfirmed` ou
`coverage_review_error`, sans restituer le brouillon. Les voies Web et Terrain
fournissent déjà une revue obligatoire. L'hôte ne doit pas afficher une réponse
hors de cette décision, même en cas de désactivation du point d'entrée.
