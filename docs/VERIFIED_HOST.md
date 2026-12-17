# Intégration ANCRA / Terrain / LLM : chemin vérifié par l’hôte

L'installation est un acte explicite de l'administrateur. Ensuite `get_ancrage()` reprend automatiquement le registre signé lors de son premier appel dans chaque processus. Un simple import n'effectue pas d'écriture. `ZOR_TERRAIN_ANCRAGE=0` suspend l'intégration ; la désinstallation est une révocation, pas une suppression de l'historique. Un callback de modèle n'est jamais installé implicitement. Configurer une clé de déploiement privée et un répertoire d'état persistant, et ne pas changer silencieusement de répertoire ou de clé.

## Pourquoi les résultats ne sont pas des preuves de vérité

Guard et Minhāj vérifient les contraintes implémentées. M10 vérifie les références, pas leur implication textuelle. Terrain calcule des récompenses d'après ces contrôles et sa banque de sondes ; il ne modifie aucun poids de LLM. Le ratio DNA mesure des étiquettes fournies par l'appelant. Les sorties DPO brutes et les scènes synthétiques d'Axiome ne sont pas des paires d'apprentissage vérifiées. Les API basses restent disponibles pour leur contrat technique et les tests, mais ne doivent pas être exposées directement comme mécanisme de certification d'un LLM.

`zor_tee.source_fidelity` introduit un contrat à trois états (`CONFORME`, `CONTRADICTOIRE`, `NON_VERIFIE`). Il relie une attestation indépendante à la question, la réponse **entière** et la référence exacte. Le module ne récupère pas le texte, n'authentifie pas une édition et ne rend pas de décision théologique. L'application doit fournir un validateur indépendant et digne de confiance, avec références à des textes authentifiés et contexte pertinent ; un champ `authenticated=True` dans un message du LLM n'est jamais une preuve. Sans ce composant, aucune promotion positive n'est possible par le chemin `VerifiedHost`.

## Installation et activation

- Installer une version de paquet explicitement qualifiée. Configurer le secret **avant** la commande d'installation : `ZOR_TERRAIN_SECRET` (clé réellement secrète générée et stockée dans le gestionnaire de secrets), `ZOR_TERRAIN_DATA_DIR` (répertoire sauvegardé), `ZOR_TERRAIN_STRICT=1`, `ZOR_DIFFUSE=0`.
- `zor-tee verify`, puis `zor-tee ancrage installer` une fois par déploiement ; `zor-tee ancrage etat` doit confirmer l'état signé. À chaque démarrage de l'hôte : `a=get_ancrage()` ; ne pas réinstaller pour forcer une reprise si l'état a été corrompu. Résoudre toute anomalie à partir d'une sauvegarde authentifiée.
- Hôte LLM : `from zor_tee.verified_host import VerifiedHost`; `host = VerifiedHost(trusted_validator, ancrage=a, store=trusted_hifz_store)`. Le store est facultatif ; il doit avoir sa propre clé privée. Ne jamais faire confiance aux appels bruts du modèle ; activer le chemin uniquement à partir de l'application.
- Pour un tour réel, demander à l'hôte de déterminer le dossier de référence authentifié puis `result = host.trace_turn(question, answer, reference)`. N'accepter la certification que si `result.content_verified`. `trace_accepted` et `memory_stored` sont des résultats distincts : une preuve valide ne garantit pas qu'une manche Terrain a été admise (hors cadre, anti-flood, refus d'ancrage, etc.). Conserver `result.fidelity` avec sa provenance dans un journal hôte ; ne pas transmettre récompenses ni preuves synthétiques au prompt. Aucun résultat non vérifié n'entre dans Hifz à travers ce chemin.
- Les paires DPO : `host.preference(...)` nécessite une preuve conforme pour la réponse choisie, une contradiction indépendamment attestée pour la réponse rejetée et les gates DNA/M10/Guard, puis renvoie les deux attestations et la paire. Ne jamais exporter cette paire sans conserver les preuves avec le dataset.

## Processus de fond (opt-in)

Le gestionnaire de service de l'hôte, et non le texte généré par le LLM, décide d'installer un callback et de démarrer le démon. Exemple de structure (fonctions de confiance réellement implémentées par l'intégrateur, pas de validateur de test en production) :

```python
from zor_tee.ancrage import get_ancrage
from zor_tee.terrain import TerrainDaemon
from zor_tee.verified_host import VerifiedHost

a = get_ancrage()  # reprise automatique si installation valide
host = VerifiedHost(trusted_validator, ancrage=a)
t = a.terrain_actif()
t.cognitif = host.cognitive_callback(
    real_llm_with_deadline,
    trusted_reference_resolver,
    record_evidence=durable_host_evidence_journal,
)
# Le véritable opérateur configure ZOR_TERRAIN_ENABLED=1 pour l'opt-in.
daemon = TerrainDaemon(t)
daemon.start()
# L'hôte vérifie son statut et gère le délai d'inférence du fournisseur.
```

Une panne du modèle, un échec de source ou de journal d'attestation, ou un verdict non vérifié empêche le renforcement positif par ce callback. Les réponses contradictoires ne sont pas promues. L'annulation d'une inférence externe relève du fournisseur ; `stop(timeout)` reste coopératif et doit être suivi d'une vérification d'état. La révocation de l'ancrage lié à ce Terrain interdit les nouvelles gravures ; ne pas confondre ce mécanisme avec des daemons Terrain autonomes que l'hôte doit gérer séparément.

## Limites et critères de qualification

Un vrai catalogue de textes et éditions, un validateur indépendant compétent (avec gestion du doute, citations et contradictions), un journal de provenance durable, un mécanisme de contrôle des modifications et un hôte LLM réel restent nécessaires. Les tests synthétiques portent sur le respect de ce contrat, pas sur toute affirmation dans le Coran ou la Sunna. Un réentraînement des poids demande encore un pipeline d'entraînement et d'évaluation séparé, versionné et autorisé. Ne pas assimiler la réutilisation d'une mémoire Hifz ou un score Terrain à une amélioration des poids du modèle.

## Révision ponctuelle en mode observation

Pour préparer une correction ciblée sans trace ni mise en mémoire, voir
[Révision documentaire ciblée](REVISION_CIBLEE.md). Cette étape facultative
est séparée de `VerifiedHost.trace_turn`, et n'est pas branchée automatiquement.

Pour distinguer avant branchement ce que l'hôte expose et ce qui manque, voir
[Diagnostic d’intégration hôte](INTEGRATION_HOTE.md). Il ne lance ni ancrage
ni activité Terrain et ne valide pas l’activation.
