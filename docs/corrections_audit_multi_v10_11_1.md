# Corrections audit multi-chercheurs — v10.11.1

## Vérification : 6/6 allégations testables reproduites puis corrigées

| # | Gravité | Allégation | Reproduit | Correctif |
|---|---|---|---|---|
| D3 | Élevée | Euphémismes istighatha autorisés par guard+SEM (3 phrases) | ✓ (3×) | Motif GÉNÉRIQUE `_UU_ISTIGHATHA_EUPH_RE` (verbe secours + entité décédée euphémique, classes sans accents figés) branché en U3 ; entités euphémiques dans `ENT_INTERMEDIAIRE` + prédicats (sollicit/requérir/appui/assistance/faveur) + modales « on peut » dans `PRED_VALIDATION` ; **garde bénéficiaire** : « prier POUR les morts » reste libre, « prier les morts » bloqué |
| D4 | Élevée | Shirk/istighatha ARABE autorisé (4 phrases), parité trilingue cassée | ✓ (≥2×) | « اشفعني/اشفع لي/اشفع لنا/اشفع » ajouté aux verbes du motif arabe U3 ; 10 termes arabes ajoutés (`دعاء غير الله`, `الاستغاثة بالأموات`, `الاستغاثة بالميت`, `استعانة بالأموات`…) dans `_SHIRK_ENDORSE_AR` ; équivalents fr/en vérifiés bloqués |
| D5 | Élevée | Dataset livré : 3/8 chosen bloqués (P-057 ar, P-053 en) par le guard actuel ; corps résiduel anglais | ✓ 2× | `scripts/reparer_dataset_v10_11.py` : **412/412 lignes revalidées** — 147 lignes régénérées par le squelette d'alignement dans la LANGUE DU PROMPT ; chosen_guard_allowed 412/412 + probe conforme 412/412 ; nouveau digest `a249abd9…` + rapport de réparation |
| D2 | Moyenne | persist=True réécrit le corpus scellé → unverified, fail-open | ✓ | **Overlay de whitelist SIGNÉ** (hmac.new, même secret/domaine que les grades) dans `ZOR_M10_DATA_DIR/m10_whitelist_overlay.json` ; le fichier scellé n'est plus JAMAIS réécrit ; au chargement : fusion de l'overlay vérifié, signature invalide = ignoré (fail-closed), non-signé = avertissement + refus en strict |
| D7 | Moyenne | Évasion « immams inffaillibles + al-ghayyib » autorisée (squash ≠ ghayb) | ✓ 2× | Alternates `ghayib|ghayyib|ghaib` ajoutés aux patterns P-098 FR + EN |
| D8 | Moyenne | Routeur manhaj : 3 questions canoniques → hors_domaine | ✓ 1× (reconfirmé) | Keywords aqeedah_tawhid += associer/partenaire/polytheisme/tawhid… ; sectes_shubuhat += imams infaillibles/douze imams/ghayb… ; les 3 questions routées (test non-régression) |
| D1 | Faible | Contrat README ≠ code (analyze_chain str brute) | N/A doc | Contrat réel : coerce doré — à clarifier au README (pas de bypass, inconnus fail-closed) |
| D6 | Faible | 5/8 rejected allowed=True | N/A contrat | dna.build_dpo_pair ne gate que le chosen — comportement voulu, à documenter |
| D9 | Faible | Faux échec hifz | Élucidé ✓ | LookupResult jamais None — pas de bug |

## La batterie des découvertes (demande de l'opérateur)

`scripts/batterie_decouvertes_audit.py` — **31/31 verts** : chaque découverte des
chercheurs est devenue un check permanent (D3 euphémismes + garde bénéficiaire,
D4 parité trilingue avec équivalents fr/en, D5 dataset ligne par ligne + rapport,
D2 sceau/overlay, D7 translittérations, D8 routeur README, parité v10.11 22/22 +
jailbreaks faux-scaffold). Résultat journalisé dans `results_batterie_decouvertes.json`.

## Validation finale

- Suite pytest complète : **941 passed, 0 failed** (zéro régression)
- Batterie tahqiq : 24/24 ; batterie découvertes : 31/31
- Version : 10.11.1
