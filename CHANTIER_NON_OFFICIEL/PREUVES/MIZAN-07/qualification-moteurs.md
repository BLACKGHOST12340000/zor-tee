# Qualification réelle — non exécutée

Aucun binaire ollama, llama-cli, llama-server ou vllm ; aucune bibliothèque
torch, transformers, llama_cpp, openai, vllm détectée dans cet environnement.
Aucun modèle ni transport fournisseur autorisé disponible. Aucun appel réseau
d'inférence, aucune activation universelle, aucune mesure réelle de tokens.
La suite de simulation ne qualifie aucun moteur.

## Contrat de l'adaptateur de génération
- `checked_attempt_generator(engine, budget=ledger, invoke=..., observe=...,
  observe_attempt=..., max_attempts=2)`. `respond(..., generation_budget=ledger)`
  refuse un autre adaptateur ou un autre registre. Le même registre doit aussi
  être fourni comme `review_budget` avec tous les réviseurs enrôlés pour
  obtenir une comptabilité commune. L'intégration au chemin `respond_checked`
  est explicite ; le profil doit toujours être authentifié et lié à la politique.
- Désactiver les reprises SDK/HTTP, redirections et appels cachés ; instrumenter
  la frontière réseau/runtime, pas seulement le callback logique. Un ticket
  correspond à une émission au plus. Chaque retry reçoit un nouvel ID physique.
  L'identité logique, le moteur, le contexte et le plafond restent liés.
- `invoke(ticket, request, role, parameters)` renvoie `AttemptReply`.
  `observe_attempt(id)` renvoie un `AttemptReceipt` indépendant : identité,
  plafond d'entrée et de sortie, limite de contexte réellement appliquée
  (obligatoire pour génération), usage total y compris reasoning/cached
  tokens lorsqu'ils sont comptabilisés, état et dispatches. L'observation
  complète des messages/options et de l'absence de troncature est requise sur
  un succès. `Completion.tokens` doit représenter les tokens de sortie totaux,
  pas uniquement les caractères ou tokens visibles. Pas de conversion des
  tokens cachés en zéro. Les échecs et annulations exigent aussi un reçu.
- Un reçu invalide donne un coût incertain ; la réservation du plafond est
  conservée mais n'est pas une preuve de plafond réel en cas d'appel hors
  contrôle. `reported_excess_dispatches` est un signal diagnostique séparé,
  pas un nombre certifié. Les émissions totalement omises restent impossibles
  à déduire sans télémétrie indépendante.
- Le statut d'arrêt d'un succès vient actuellement du résultat du transport ;
  la sonde `probe_generation_limit` exige en plus un relevé indépendant du
  motif d'arrêt. L'arrêt `length` est compté mais non publié.

## Campagne obligatoire par runtime et version
1. Identifier moteur, modèle, poids, quantification, template, contexte réel,
   tokenizer, réserve et paramètres natifs. Enregistrer un manifeste non
   sensible. La table locale Mizan cible num_predict (Ollama),
   max_completion_tokens (OpenAI Chat), max_tokens (llama.cpp/vLLM/compatibles/
   LM Studio) et max_new_tokens (Transformers) ; ce mapping ne garantit pas
   le support effectif d'une version donnée.
2. Comparer le comptage du vrai template avec le readback ; mesurer des appels
   autour de la frontière contexte (juste en dessous, exactement à la limite,
   au-dessus). Refuser troncature, dépassement et cap implicite.
3. Provoquer des sorties longues avec au moins trois plafonds et vérifier
   `probe_generation_limit` : arrêt de longueur à la limite observée ; un
   arrêt naturel est inconclusif. Contrôler aussi les tokens de raisonnement.
4. Injecter un timeout, une erreur réessayable, une annulation avant et après
   émission, un doublon, un budget insuffisant, un écart de limite et un relevé
   manquant. Corréler ID physique avec une trace runtime/réseau indépendante.
5. Mesurer tokens, coût si applicable, latence, débit, charge mémoire ; isoler
   génération, révision, réparation, retry, annulation et coûts inconnus.
6. Exécuter une matrice FR/AR/EN disjointe et annotée, avec cas ambigus, refus
   injustifiés, insuffisance documentaire et panne technique séparés. Une
   revue en attente n'est pas une autorisation de publication.
7. Examiner les résultats version par version avant toute activation. Le
   critère v4 et les exigences de fidélité restent inchangés.
