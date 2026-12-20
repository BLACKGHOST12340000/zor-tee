# Revue indépendante avant crédit Terrain

Activer `require_independent_credit=True` sur un registre neuf avec un
`independent_credit_review` fourni et qualifié par l’hôte. Le callback reçoit
le texte final exact, sa question, son contexte d'exercice et ses passages
candidats ; les références déjà attestées sont distinguées. Il doit vérifier
le texte, sa portée et ses sources indépendamment du premier juge. Une autre
fonction Python n'établit pas à elle seule cette indépendance. La couverture
n'est pas une preuve. Seul un retour booléen True autorise l'envoi du candidat.
Le défaut d'attestation retient ce texte et ne crédite rien.

L'accord est enregistré au moment de réserver la livraison, sur le tour,
l'acteur, le texte exact et la configuration. La reprise réconcilie cet accord
avec le reçu ; elle ne renvoie rien et ne rappelle pas le second juge. Bump
`policy_version` lorsque le protocole de revue change : la bibliothèque ne
peut pas découvrir les changements internes d'un callback.

Les nouvelles campagnes PrivatePoints strictes emploient un identifiant
interne versionné non accepté par le constructeur ancien. Ne pas partager un
registre entre versions ni rétrograder un registre strict ; le mécanisme
n'est pas une migration. Les campagnes historiques sans opt-in sont inchangées.
