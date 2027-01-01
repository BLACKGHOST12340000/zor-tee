# Protocole de qualification
- Baseline exacte (commit et arbre Git) ; tests reproductibles avant/après.
- Évaluer séparément erreurs critiques, refus injustifiés, abstentions attendues,
  révisions, et consommation mesurée. Ne pas modifier un attendu pour masquer
  une régression. Ne pas présenter des fixtures comme des résultats de moteurs.
- Conserver un jeu de réserve indépendant par famille sémantique et langue.
- Ne pas désactiver Guard, la revue indépendante, les plafonds ou le contrôle
  de l'ancrage pour rechercher un gain de vitesse.
- Les nouveaux profils restent candidats ; les reçus restent sous contrôle hôte.
- Enregistrer les limites, tests, preuves et modifications dans le chantier et
  pousser uniquement mizan-hardening par avance simple.
- Avant une publication : récupérer le dépôt complet, rejouer la suite intégrale
  et les contrôles de synchronisation, vérifier les sources et un moteur réel
  lorsque disponible. Exiger la décision explicite du propriétaire.
- Après publication confirmée, archiver le dossier actif et ses preuves dans
  un point de reprise immuable (commit/tag et archive), vérifier l'archive,
  puis créer un nouveau dossier actif. Ne pas effacer des preuves non sauvegardées.
