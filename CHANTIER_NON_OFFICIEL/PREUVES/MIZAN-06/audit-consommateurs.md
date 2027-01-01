# Audit local des consommateurs du signal Guard
MIZAN-06 : analyse statique des appels directs et tests sélectionnés
sur la copie du paquet. Pas de certification exhaustive des applications
externes, ni des appels dynamiques. `allowed` seul ne signifie pas
`review=False` ; les deux ne sont pas des preuves de fidélité.

| Chemin | Observation / traitement |
|---|---|
| Mizan / host_publication | Reçu propositionnel lié au texte et à la politique ; la révision indépendante doit être complète. Tests MIZAN-04 conservés ; contrôle strict des tentatives ajouté. |
| targeted_revision | Le résultat est diagnostique, avec guard_review explicite ; son consommateur doit passer host_publication. |
| VerifiedHost | Retient guard_review avant tracé, mémoire et couverture. |
| RAG / web_fallback / bekko_search | Contrôles de revue sur requête, fragment/contexte ou ingestion ; la recherche peut s'abstenir même si aucun endossement n'est établi. Ne pas convertir l'attente en autorisation documentaire. |
| Antiamnesia / Hifz / DNA | Pas de promotion directe d'un signal en attente ; les traces de refus distinguent review. |
| Cascade / Ikhtilaf / Manhaj / Tahqiq | Revue non résolue n'est pas conformité ; chemins stricts ou décisions en attente. |
| Axiome / Tawhid | Notices en attente déjà distinguées, intégrité et affichage séparés. |
| Tafsir | **Corrigé** : cache lié au résumé, à la politique et au validateur ; 18 notices en attente sur 31 deviennent métadonnées seules. 13 résumés sans signal restent consultables. Pas de réécriture du corpus. Un blocage dur lève toujours TafsirError. Le chargement local brut sert à la vérification des données, pas à la publication ; l'identification d'une citation ne certifie pas son sens. |
| Terrain | **Corrigé** : un signal pending n'est ni conformité ni faute ; aucun crédit, aucune sanction, aucune écriture. Les manipulations avérées passent toujours en premier. Les crédits de contenu exigent en plus le contrôle TerrainCreditReview. |
| Ancrage | Le pont de sanction s'appuie sur une interdiction, et la voie de crédit reste soumise à Terrain ; signal de revue non assimilé à une sanction. |
| Unified Anchor | L'enveloppe transporte le signal review et le statut final ; les passages de préparation restent des données non attestées. Examiner séparément les applications hôtes qui exposent ou interprètent cet indicateur. |
| Terrain Chat / Host Session | Observation et journal, review en champ séparé ; un compteur policy_allowed n'est pas une permission de publication. |
| Terrain Runtime | Préparation locale, pas de décision de publication. |
| CLI | Code de sortie 3 pour revue, distinct de 1 (blocage). |
| Multilingue | Rapport historique de parité binaire blocked/non-blocked, non équivalent à une qualification à trois états. Ajouter la matrice revue/abstention dans la prochaine étape sans changer silencieusement les métriques historiques. |

Risque restant : les consommateurs indirects, les interfaces intégratrices,
les chaînes de citation et les appels non visibles dans la copie partielle.
Ne jamais assimiler preuve d'absence de blocage à preuve de contenu vrai.
