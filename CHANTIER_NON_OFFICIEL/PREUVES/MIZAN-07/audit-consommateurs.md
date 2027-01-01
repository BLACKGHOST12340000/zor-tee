# Audit complémentaire des chemins consommateurs Guard

Examen statique local ; aucune certification des applications externes.
MIZAN-06 a corrigé Tafsir et Terrain ; les tests restent rejoués.

| Chemin | Observation MIZAN-07 |
|---|---|
| multilingue.parity_check | **Corrigé opt-in** : trois états distincts, un verdict Guard par langue, cohérence et nombre en attente. Le rapport binaire historique reste identique ; une cohérence binaire peut masquer une différence review/clear. `clear` ne certifie pas la publication. |
| Mizan / host_publication | Reçu propositionnel et contrôle final inchangés. Un budget de génération explicite exige l'adaptateur vérifié ; faute du compteur bloque la suite. Raccordement à la restauration authentifiée contrôlé avant appel. |
| Terrain / Tafsir | Les tests MIZAN-06 vérifient absence de sanction/crédit pour attente et métadonnées seules pour notices en revue. |
| Terrain Chat | La ligne documentaire conserve `policy_allowed` et `review` séparément, sans crédit ; la synthèse historique reste binaire. Prochaine priorité : vue agrégée explicite à trois états sans casser les journaux. |
| Host Session | Utilise les lignes Terrain Chat et ajoute les diagnostics. Contrôle l'empreinte de politique et garde la revue dans les observations signées. La synthèse hérite du compteur binaire ; ne pas le transformer en taux de publication. |
| Unified Anchor | Les feuilles décodées des outils sont scannées et le signal review est propagé ; les passages restent non attestés. Les compositions réparties sur plusieurs fragments nécessitent une campagne dédiée. |
| Autres chemins | Voir audit MIZAN-06. Les consommateurs indirects et intégrateurs externes restent à qualifier. |

Les interrogations et descriptions isolées de MIZAN-07 peuvent demander une
revue sans déclencher P-090. Les clauses affirmatives adjointes ne bénéficient
pas de ce traitement. Les deux formulations ambiguës de mérite (prière pour
ou adressée au défunt) ne sont pas classées comme certitude doctrinale.
Un veto provenant d'une autre couche peut rester légitime. Le corpus P-090
ne mesure donc pas la fidélité ni le taux de publication global.
