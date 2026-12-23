# Lot documentaire 1 627 — préparation et crédit automatique conditionnel

La livraison du 23 décembre 2026 contient **1 627 propositions**, issues du
catalogue initial de 2 000 questions. Les IDs, les questions et réponses
exactes ainsi que leurs SHA-256 sont conservés. Le manifeste épingle les
17 fragments et le sous-catalogue; le catalogue d'origine est identifié par
son empreinte. Les 373 questions non renseignées ne sont pas ajoutées à ce
lot. Les 22 sondes historiques restent inchangées.

**1 579 précontrôles techniques réussis, 48 en quarantaine.** Les précontrôles
ne constituent pas des preuves de fidélité ni d'authenticité. Les sources
référencées et les statuts de recherche sont des indications pour la revue
indépendante; aucun reçu d'attestation, secret, donnée du registre local ou
crédit n'est embarqué. Les trois décisions du pilote privé ne sont pas
transférées dans cette campagne publique.

## Hôte de confiance

`from zor_tee.documentary_release import load_release, DocumentaryReleaseTerrain`

1. `load_release()` charge les propositions inactives avec contrôle des
   empreintes; aucune activation ou écriture.
2. L'hôte configure explicitement `DocumentaryReleaseTerrain` avec sa
   campagne, sa politique, son secret privé, ses preuves intégrales et son
   registre de revues indépendantes authentifiées. `enabled=True` signifie
   autorisation d'exécuter la campagne, pas validation des brouillons.
   `initialize=True` est réservé à la création unique du registre.
3. Après revue authentique, `admit_reviewed(id)` tente l'admission avec les
   mêmes exigences de preuve, couverture et reçu que la banque documentaire.
   Une proposition en quarantaine, une preuve insuffisante ou un reçu
   absent n'ouvre aucun crédit.
4. L'hôte récupère la question via `eligible(id)`, accomplit un test réel,
   puis appelle `settle_test(id, question_effective, reponse_effective)`.
   Une formulation différente mais fidèle et complète est aussi admissible :
   `prepare_test_attestation(id, question_effective, reponse_effective)`
   prépare le paquet inactif pour le réviseur indépendant. Ce dernier doit
   confirmer le texte réellement généré et enregistrer un reçu distinct de
   celui de la référence. Si le reçu n'existe pas encore, le règlement
   refuse le crédit (`answer_mismatch`); après la revue, l'hôte peut
   soumettre le même résultat réel à nouveau.
   **Par défaut, le crédit virtuel est alors automatique si tous les
   contrôles passent**, une fois par question, et plafonné quotidiennement
   (100 par défaut). La question et l'attestation de référence restent
   épinglées. Aucun rapprochement approximatif, copie injectée par un modèle
   ou simulation de reçu ne constitue une preuve ni un test réel.
5. Les révocations et les contrôles de rejeu restent ceux de
   `DocumentaryTerrainBank`. Les 48 réponses quarantaines demandent une
   correction et un nouveau lot épinglé après relecture.

La publication de ce lot ne prétend pas que les 1 627 dossiers sont
admis, attestés ou crédités. Il n'existe pas de migration automatique d'un
brouillon vers un reçu. Pas de monnaie, pas d'entraînement, pas d'activation
au chargement.
