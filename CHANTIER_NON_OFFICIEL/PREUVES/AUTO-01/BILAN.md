# AUTO-01 — 1er janvier 2027 — chantier non officiel

Parent MIZAN-07 : 361a0534e8be35b5a3c4de322ed1b3b848d8b3e2.
L'utilisateur a demandé de modéliser et optimiser le module d'auto-amélioration
récursive. Cette étape ouvre la série AUTO sans abandonner les priorités Mizan-08.
Le modèle, les invariants, les limites et les six étapes sont dans MODELE.md.

## Corrections effectives
1. **Profondeur persistante** : le profil 1/2/3 limite les propositions pour
   l'incident exact entre redémarrages. Les échecs du proposant comptent, le
   budget est débité avant l'appel. Retry physique distinct de proposition.
2. **Cache** : un indice rejeté au précontrôle est révoqué, sans créer ni lever
   de signalement. La revue intégrale est obligatoire pour tout texte proposé.
3. **Contrôle préalable** : scellés HMAC/occupation du stockage, budget
   persistant, profil gelé, transaction en attente, contexte ou révision
   divergents, avant génération et à nouveau pendant le tour.
4. **Qualification** : une abstention portant du texte est invalide, de même
   qu'une disposition technique déclarée. Le mode strict token impose
   une disposition et un registre frais par cas/bras ; un état de coûts
   inconnu ne vaut jamais zéro. Le mode legacy reste disponible.
5. **Optimisation de campagne** : pas d'évaluation de réserve sans gain
   admissible au développement. Les IDs de réserve restent consommés, et
   le résultat indique rejected/no_development_gain. Le mode token compare
   les coûts réellement déclarés dans des reçus, pas seulement le nombre de
   corrections. Surveiller et retirer un profil dont l'efficacité disparaît
   face à un profil antérieur toujours correct.
   
## Mesures reproductibles (fixtures, PAS moteurs réels)
Voir mesure.py, avant.json, apres.json. Aucun appel de modèle réel.

| Cas | Avant | Après |
|---|---:|---:|
| Propositions sur quatre ouvertures avec profil 1, incident non résolu | 3 | 1 |
| Précontrôles répétés d'un indice périmé sur deux tours | 2 | 1 |
| Évaluations de développement + réserve, aucun gain | 200 | 120 (-40%) |
| Évaluations de réserve, aucun gain | 80 | 0 |
| Appels de comptage/génération avec un profil gelé | 1 / 1 | 0 / 0 |
| Évaluation artificielle déclarée withheld mais contenant du texte | profil promu à 1 | evaluation_failed, profil 3 conservé |

Sur 40 familles synthétiques de réserve, le nouveau mode token a retenu
le profil 2 plutôt que 3 : **12 000 → 8 000 tokens déclarés (-33,33 %)**,
40/40 familles exactes dans chaque bras, 0 perte, 0 publication incorrecte,
40 propositions et 40 dispatches dans chacun. Les valeurs sont des paramètres
de fixtures déterministes ; elles ne démontrent aucune économie en production.
Le seuil d'efficacité et le contrôle de la qualité sont conservés.

## Validation
- 7 régressions ciblées reproduites sur MIZAN-07 (avant-cibles.log),
  27 nouveaux tests réussis après correction (tests-cibles.log).
- Sélection principale incluant les tests MIZAN-07 historiques récupérés :
  **2 369 réussis**, 0 échec, 240,52 s.
- 14 nouveaux fichiers historiques exacts (source/quorum, preuves, publication,
  incidents, import documentaire et qualification). Première collecte bloquée
  faute de script, puis 262 succès et trois échecs faute de données locales
  (index et banque de chaînes). Les 28 fichiers manquants ont été récupérés
  au SHA exact du parent. Rejeu : **265 réussis**, 0 échec, un avertissement
  pydantic-settings relatif à un champ lifespan de dépendance externe (7,22 s).
- Total de tests distincts sur sélections disjointes : **2 634**, 0 restant
  en échec. 119 fichiers Python de tests/support de la branche restent
  non récupérés. Ce n'est pas l'exécution intégrale de la suite Git.
- Code : 67 fichiers Python vérifiés au parent, 64 identiques, 3 modifiés,
  et un fichier de tests ajouté. Les fichiers historiques récupérés sont
  inchangés sur Git ; le dossier enregistre leurs empreintes et les logs.

## Limites
Aucun moteur réel ni modèle configuré ; aucun nouveau profil réel activé.
La qualification token est une interface d'hôte opt-in, non une attestation
d'indépendance des évaluateurs ou du fournisseur. La qualification n'implique
pas une garantie doctrinale absolue ni un changement du critère v4.
La boucle reste bornée et ne modifie pas code, poids, Guard, politique ou
catalogues. Le contrôle de profil ne remplace pas un verrou de publication
externe ; budget global de campagne, timeout, rollback externe et validation
des moteurs restent ouverts. Les anciens profils liés à l'empreinte précédente
doivent être requalifiés. Aucun changement de master, 11.23.1 inchangé.
