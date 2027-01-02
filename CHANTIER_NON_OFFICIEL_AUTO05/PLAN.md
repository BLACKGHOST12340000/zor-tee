# Priorités du nouveau chantier

| Étape | Priorité | Travail et critère de sortie |
|---|---|---|
| AUTO-05A | P0 | Registre monotone indépendant : identité stable, lecture exacte, préparation CAS, écriture locale durable, finalisation vérifiée, reprise sans remonter le pin ni réutiliser un budget consommé. |
| UNI-01 | P0 | Profil universel portable : paramètres bornés, négociation explicite des capacités des adaptateurs existants, refus des limites insuffisantes, empreinte par moteur, candidat uniquement. |
| AUTO-05B | P0 | Qualification réelle moteur/version/tokenizer/transport ; séparation génération, revue et réparations, plafonds et reçus physiques, coûts inconnus non assimilés à zéro. |
| AUTO-05C | P0 | Préserver Guard, les preuves et le gate final ; replay des 1627 verdicts, corpus indépendant, tests historiques exhaustifs. |
| AUTO-05D | P1 | Oscillations sémantiques et convergence FR/AR/EN, critères indépendants et budget par profondeur, aucun changement doctrinal automatique. |
| AUTO-05E | P1 | Abstentions légitimes vs injustifiées, pannes distinctes, corpus de réserve disjoint et non réutilisé. |
| AUTO-05F / UNI-02 | P2 | Diminution des écritures et contrôles répétitifs sans réduire la protection ; mesurer candidats sur moteurs effectifs et améliorer l'interopérabilité. |
| MIZAN-08 | P1 | Reprendre les limites et faux positifs ouverts de MIZAN-07 en conservant les preuves d'origine. |

Le contrat portable ne garantit ni des performances identiques entre moteurs
ni le fonctionnement d'un moteur inconnu. Les adaptations sont explicites et
ne réutilisent jamais un reçu vérifié lié à un modèle différent.
