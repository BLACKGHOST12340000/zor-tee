# Révision documentaire ciblée, en observation

`zor_tee.targeted_revision.review_once` est un point d’entrée facultatif.
Les flux actuels, Guard, RAG, Hifz, Terrain et VerifiedHost ne sont pas
modifiés. L’import n’active ni démon, ni requête réseau, ni journal.
Aucun résultat n’est publié par cette fonction.

## Ce que l’hôte fournit

1. `outline_reviewer(Draft) -> ReviewedOutline | None` : une revue de
   la réponse **entière**, qui certifie que les segments couvrent tous les
   faits matériels. La couverture des caractères ne suffit pas à elle seule.
2. `claim_reviewer(ClaimRequest) -> ClaimFinding` : confiance indépendante
   offerte par l’hôte, avec une attestation liée à la question, à la réponse
   et au passage exact. Aucun modèle ne peut choisir ce composant ni affirmer
   lui-même qu’une attestation est authentifiée.
3. `replacement_provider(ClaimFinding) -> str | None` : un remplacement
   ponctuel issu d’une fiche effectivement relue. Cette fonction ne décide
   pas si sa propre proposition est conforme.

```python
from zor_tee.targeted_revision import review_once

decision = review_once(
    question,
    draft,
    outline_reviewer=trusted_outline,
    claim_reviewer=independent_source_review,
    replacement_provider=approved_replacements,
)
# Un résultat suggestion_reviewed est une proposition de revue, pas
# une autorisation de servir la réponse, de l'enregistrer ou de l'entraîner.
```

Sans vérificateur, avec une preuve manquante, une segmentation ambiguë, ou
plus d’un segment contradictoire, il n’y a pas de réécriture. Une seule
tentative est autorisée. Le code remplace les octets du seul segment visé,
préserve les autres segments, puis vérifie **de nouveau** le texte entier,
les références, les attestations, Guard et Minhāj. Si la seconde revue
diffère de la segmentation attendue ou de la preuve initiale, la proposition
est rejetée. Aucun appel ne transmet automatiquement le résultat à l’ancrage.

## Ressources

- [Texte arabe Tanzil](../resources/tanzil/README.md) : original Uthmani v1.1
  fourni séparément de la wheel, ouvert explicitement à partir du fichier
  intact. Le paquet vérifie son empreinte avant indexation **en mémoire
  et par référence exacte** : ce n’est pas une ingestion RAG ni une
  certification de la fidélité d’une traduction.

```python
from zor_tee.local_quran import open_tanzil

reader = open_tanzil("resources/tanzil/tanzil-uthmani-v1.1-original.txt")
passage = reader.get("quran:2:280")  # None si la référence n’est pas exacte
# Conserver passage.source_url, passage.edition et passage.license_url
# lors de l'affichage, pour attribuer le texte au projet Tanzil.
```

- [48 notes candidates](../resources/provenance/README.md) : inventaire
  documentaire de métadonnées, y compris trois appuis partiels. Les droits
  et les attestations requises n’étant pas établis pour l’ensemble, il
  reste en quarantaine et n’est pas chargé par le moteur. Il ne contient ni
  extraits de traductions, ni exemples d’entraînement.
