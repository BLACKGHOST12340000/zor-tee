# Protocole de qualification réelle — non exécuté
Aucun moteur (ollama, llama-cli, llama-server, vllm), bibliothèque d'inférence
(torch, transformers, llama_cpp) ou SDK openai n'était installé dans
l'environnement de cette session. Aucun modèle, identifiant de fournisseur
ni service de génération autorisé n'a été configuré ou appelé.

## Contrat hôte
1. Identifier moteur, version, poids/quantification, template, taille
   contextuelle, réserve et paramètres natifs via `mizan.Engine`.
   Utiliser le vrai comptage après application du template. Ne pas déduire
   les limites effectives d'un nom de modèle.
2. Pour chaque réviseur externe, désactiver reprises automatiques et
   redirections qui peuvent relancer un appel. Enrôler avec
   `ReviewBudget(..., require_attempt_receipts=True).wrap_attempts(...)`.
   Un ticket = au plus une émission. Un reçu indépendant doit identifier
   la tentative, le transport, le nombre d'émissions observées, limites
   appliquées et usage total (y compris tokens de raisonnement, selon le
   moteur). Aucun certificat cryptographique n'est créé par cette API.
3. Lancer des essais de réussite, échec réessayable, échec final,
   annulation avant et après émission, refus de budget, doublon et
   écart de limite. Un relevé manquant ou incohérent réserve le plafond
   entier et bloque la suite ; un compteur connu de zéro avant émission
   reste distinct d'une consommation inconnue. Si plusieurs émissions
   sont rapportées sur un ticket, refuser le reçu. Le montant réel peut
   alors dépasser la réservation ; rapprocher les factures/journaux réseau
   indépendants. Ne pas annoncer une maîtrise des appels cachés non observés.
4. Pour la génération, `probe_generation_limit` exige `Observation`
   plus `GenerationUsage` indépendante (comptage, identifiant, limites,
   motif d'arrêt, exactement une émission). Exécuter plusieurs plafonds
   raisonnables, demander une sortie assez longue pour provoquer l'arrêt
   de longueur, puis vérifier l'absence de dépassement. Un arrêt naturel
   plus tôt est inconclusif, jamais une certification.
5. Rejouer matrice FR/AR/EN disjointe, avec vérité attendue, revue en
   attente, insuffisance de preuve et panne comme classes séparées.
   Mesurer compteurs de chaque tentative, latence, coûts et stabilité.
   Vérifier les paramètres effectivement appliqués via trace runtime,
   pas un simple écho des options envoyées. Le test de contexte positif
   du cap n'est pas une qualification exhaustive de la fenêtre.
6. Présenter le dossier pour chaque moteur/version. Aucune activation
   automatique ; critère v4 inchangé. Pas de publication master sans accord.

La comptabilité détaillée s'applique à la voie des réviseurs enrôlés.
Le générateur principal conserve son contrat historique et la sonde de
plafond est un diagnostic opt-in, sans publication. Le budget intégral du
générateur et de ses retries doit encore être intégré aux campagnes réelles.
