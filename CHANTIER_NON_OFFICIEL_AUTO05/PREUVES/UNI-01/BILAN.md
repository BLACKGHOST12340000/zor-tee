# UNI-01 — Profil universel portable

- Base officielle : 11.23.1, fbd4bf05f0b1773a477beb7fb922381fc6882a4d.
- Contrat commun : cible et plancher de sortie, température, préférence de raisonnement, ajustements explicites.
- Sept familles d'adaptateurs vérifiées par fixtures : ollama, openai-chat, llama.cpp, vllm, openai-compatible, lm-studio, transformers.
- Candidat immuable lié au moteur exact, à la politique et à la publication. Pas de transfert de qualification entre moteurs. Aucune activation.
- Avant : 56 tests réussis. Premier passage : 80 réussis, une assertion d'inventaire obsolète (56 composants au lieu de 57). Correction de l'assertion et contrôle explicite du nouveau module.
- Final : 81 réussis, dont 25 nouveaux, 5 avertissements de dépendance. Journaux conservés.
- Moteur de référence passe-partout choisi pour la prochaine qualification : interface openai-compatible. Ce transport n'est pas un modèle et aucun serveur effectif n'est disponible dans cet environnement. Aucune mesure d'inférence réelle.
