# Relire une préférence DPO avant consommation

L'admission documentaire initiale (`dataset_admission.admit_preference`) ne garantit pas que les attestations ou droits seront encore valides au moment de l'usage. Le code hôte doit appeler :

```python
from zor_tee.dataset_consumption import revalidate_attested_preference

item = revalidate_attested_preference(
    host_selected_path,
    validator=current_independent_fidelity_review,
    rights_review=current_independent_rights_review,
    coverage_review=current_independent_coverage_review,
)
if item is None:
    # Rien à consommer pour cette entrée.
    ...
```

Cette voie accepte uniquement une enveloppe JSON `zor-tee.attested-preference.v1` de taille bornée, sans clés dupliquées. Elle vérifie la liaison entre question, réponses, référence, paire, identifiant de paire et identifiants de source. Les champs archivés ne sont pas pris comme preuves : l'hôte revalide le contenu fidèle du texte choisi, le contresens du texte rejeté et les droits applicables aux deux preuves exactes. Les fonctions doivent provenir de la configuration de confiance de l'hôte, ne pas simplement recopier le fichier et imposer leurs propres délais.

L'édition, le passage localisé, l'identifiant de preuve et les deux identifiants de revue des droits encore valides doivent concorder avec les éléments archivés. Un identifiant de droit renouvelé mais différent, une preuve déplacée ou une édition modifiée demandent une **nouvelle admission explicite**. L'horodatage d'origine est conservé et ne prouve ni fraîcheur, ni droit, ni fidélité. Ne réutilisez pas un succès de relecture comme une autorisation durable ; revalidez avant un prochain usage.

Les anciens jeux, JSONL bruts, objets `DPOPair` seuls et documents candidats `training_ready: false` ne sont pas admis par cette voie. Le fichier d'origine n'est ni modifié ni supprimé en cas de refus. Aucune écriture de registre, import de jeu ni entraînement n'est lancé automatiquement.

Il n'existe pas de garantie atomique contre un retrait externe entre le retour du contrôle et l'usage. Si la politique l'exige, l'hôte doit coordonner cet usage et le contrôle avec l'autorité de droits.

### Coverage migration for reusable answers

Independent full-question coverage of the chosen answer is required by default.
Pass a trusted `coverage_review(question, chosen)` returning literal `True`
to both `admit_preference` and `revalidate_attested_preference`. Without a
reviewer these calls now return `None`, before consulting the rights reviewer.
An archived decision is not proof of current coverage: the reviewer runs again
on read. Both responses still require the existing fidelity and rights checks.
The v1 envelope is unchanged; no archived scope flag is trusted. To retain
legacy behavior explicitly, use `require_coverage=False` without a reviewer;
that mode does not establish full-question coverage. If supplied, a reviewer
is enforced even when that flag is false.
