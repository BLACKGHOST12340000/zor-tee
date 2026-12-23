# Banque documentaire Terrain (V1, hôte explicite)

Ce module est séparé de `Terrain`, du solde historique et des 22 sondes Tahqiq.
Il n'établit pas de nouvelle règle doctrinale. Il n'active ni le démon Terrain,
ni Hifz, ni une collecte, ni un entraînement du modèle. Aucun import ne crée
une banque active. Un « crédit documentaire » signifie uniquement une unité de
réussite technique dans une campagne isolée, non monétaire et non religieuse.

## Contrat d'admission

1. L'administrateur choisit un catalogue immuable `{id: question}`, dont il
   épingle indépendamment l'empreinte `catalogue_fingerprint`. Les références
   candidates, les booléens « active », et les textes de brouillon ne constituent
   jamais une preuve. Aucun chargement automatique de JSONL candidat.
2. L'hôte résout les références vers des passages **complets** et authentifiés,
   avec édition, localisation, identifiant de preuve et attribution. M10 sert
   d'index et de renseignement sur les grades, pas de preuve de la fidélité
   sémantique d'une réponse. Un extrait de recherche ne suffit pas.
3. Les callbacks d'hôte désignés et indépendants révisent chaque affirmation,
   la couverture de la réponse entière et sa correspondance à la question.
   Le chemin natif `host_publication.decide_display` applique Guard et Minhāj.
   Si une sonde historique correspond, Tahqiq doit aussi réussir. Aucune
   sonde arbitraire n'est imposée aux questions documentaires hors sonde.
4. L'hôte demande une attestation à son registre de revue indépendant. Le reçu
   doit correspondre exactement à la question, réponse, preuve, version de
   politique, catalogue, manifeste, producteur et identité du réviseur. Ce
   registre doit vérifier l'authentification réelle, la fidélité et les droits
   selon les besoins de l'hôte, refuser les revues manquantes ou révoquées,
   et retourner un identifiant durable et unique. Ne jamais signer une
   demande automatiquement pour la seule raison qu'elle est bien formée.
5. L'admission conserve la réponse exacte et les empreintes des passages
   (plus références et métadonnées). Une admission réussie rend la question
   éligible; ne crédite pas encore un test.
6. Un test ultérieur produit la réponse réelle de l'hôte. Le crédit n'est
   enregistré qu'après nouvelle revue indépendante. Le chemin historique
   `settle` conserve l'exigence de la réponse exacte, du même reçu et des
   mêmes passages. Le chemin `settle_reviewed` accepte aussi une autre
   formulation si sa fidélité, sa couverture intégrale, ses preuves et son
   propre reçu indépendant sont vérifiés. Le reçu de référence doit rester
   valide; la variante est conservée séparément sous sceau HMAC et ne remplace
   jamais la réponse admise. Une similitude textuelle, une citation seule ou
   une déclaration du modèle ne suffit pas. Le reçu de variante est réservé
   définitivement à sa réponse, même après révocation.
7. Le crédit documentaire est plafonné à une unité par ID et par campagne,
   même après redémarrage ou appel parallèle. La limite quotidienne UTC est
   configurable (100 par défaut). La révocation est définitive dans cette
   campagne et interdit toute nouvelle éligibilité ou attribution. Un crédit
   historique déjà enregistré reste une trace du test effectué, pas une
   autorisation actuelle.

## API côté hôte

Exemple de câblage (n'exécute pas de test, ne fabrique pas de reçu). Les noms
de fonctions ci-dessous représentent **les vrais services de l'hôte**, à
implémenter ou connecter avant tout usage réel.

```python
from zor_tee.terrain_credit import TerrainCreditReview
from zor_tee.terrain_documentary import (
    AttestationReceipt, DocumentaryReview, DocumentaryTerrainBank,
)

review = TerrainCreditReview(
    manifest=declared_host_manifest,
    outline_reviewer=independent_claim_outline,
    resolve_passage=authenticated_full_passage,
    judge=independent_fidelity_judge,
    coverage_review=independent_question_coverage,
)
# lookup_current_attestation(req) doit restituer un AttestationReceipt(req,
# id_durable) SEULEMENT si son registre indépendant confirme tous les champs,
# avec le texte exact et les références vérifiés et un droit encore valide.
bank = DocumentaryTerrainBank(
    "/repertoire-prive-hote/documentary.db",
    campaign="terrain-fr-2000-v1",
    policy_version="documentary-v1",
    questions=approved_questions,
    expected_catalogue_sha256=pinned_catalogue_digest,
    secret=dedicated_secret_bytes,  # >=32 octets aléatoires, jamais dans Git
    review=DocumentaryReview(
        review, reviewer_id="independent-reviewer-id",
        producer_id="host-producer-id", attest=lookup_current_attestation,
    ),
    authorize=host_current_consent,  # doit retourner strictement True
    enabled=True,
    initialize=True,  # uniquement la première création; False au redémarrage
)
packet = bank.prepare_attestation(question_id, reviewed_reference_response)
# Le paquet reste inactif; faire relire les textes complets et enregistrer la
# décision dans le registre indépendant. Puis, seulement après cette décision :
admission = bank.admit(question_id, reviewed_reference_response)
question = bank.eligible(question_id)  # None si preuves ou autorisation caduques
# Après un test réellement exécuté par l'hôte et si question n'est pas None :
# Si la réponse diffère de la référence, préparer une revue du texte réel :
test_packet = bank.prepare_test_attestation(question_id, question, actual_final_test_answer)
# Après décision authentique enregistrée dans le registre indépendant,
# le règlement accepte une formulation différente avec son propre reçu :
result = bank.settle_reviewed(question_id, question, actual_final_test_answer)
# bank.settle(...) reste disponible pour une campagne à réponse exacte.
# result.credit_delta vaut 1 seulement si toutes les conditions sont remplies.
# bank.revoke(question_id) interdit définitivement l'usage dans cette campagne.
```

`eligible`, `prepare_test_attestation`, `settle` et `settle_reviewed` ne doivent
pas être appelés directement par un modèle,
une requête externe, ou un simple candidat JSON. Une décision de couverture
doit examiner la question et la réponse exactes, pas seulement la présence
des citations. Les callbacks doivent imposer leurs vrais délais de transport.
Deux callbacks distincts ne prouvent pas leur indépendance opérationnelle :
l'administrateur doit la garantir (services et identités séparés, revue réelle).

## Persistance et limites de confiance

SQLite dédié au seul hôte, création exclusive explicite (0600 sous POSIX), transaction atomique et sceaux HMAC-SHA256 liés à la
configuration de campagne : modification d'une réponse, permutation d'ID,
changement de politique/secret et rejeu d'un crédit sont refusés. L'hôte doit
contrôler le répertoire, exclure les écritures de requêtes externes, protéger
le secret, les fichiers SQLite, sauvegardes et restauration. Un DB manquant au redémarrage est refusé, jamais recréé implicitement. HMAC ne distingue
pas une suppression ou restauration de l'intégralité d'un ancien DB valide;
utiliser un témoin externe de version si ce risque est dans le modèle de
menace. Ce mécanisme local n'est pas une signature publique ni une preuve
cryptographique de la vérité religieuse. Le registre doit maintenir les
preuves exactes et les révocations. Une nouvelle version de catalogue,
politique ou preuve nécessite une nouvelle qualification; ne pas importer
les anciens crédits comme des crédits neufs.

Tests unitaires synthétiques : `tests/test_terrain_documentary.py`. Les faux
résolveurs de ces tests valident uniquement les contrôles logiciels; aucune
question religieuse réelle n'est attestée par ces fixtures.
