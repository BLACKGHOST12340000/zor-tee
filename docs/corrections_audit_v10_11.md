# Corrections de l'audit externe — v10.11.0

## Vérification du rapport : 100 % des affirmations testées reproduites

| # | Gravité | Affirmation | Reproduit ? | Correctif |
|---|---|---|---|---|
| C-1 | Critique | 84/160 chosen DPO bloqués par guard (52,5 %) ; rejected verbatim dans chosen (87 % mesuré) ; préfixe FR sur 100 % des réponses arabes | ✓ | `applique()` : squelette SEUL (plus de fusion) ; charpente trilingue fr/en/ar ; strip sélectif de la charpente dans guard (`_sans_scaffold`, P-091 mesure l'original) ; exemption U3 canal licite (invocation+vivant) |
| C-2/1 | Critique | Bâtinisme passe | ✓ | Nouvelle couche `_structural_batiniyyah_violation` (2 regex, 2 ordres de surface) |
| C-2/2 | Critique | Riba interposé passe | ✓ | `ENT_INTERET_GARANTI` : gap ≤2 mots entre rendement et qualificatif |
| C-2/3 | Critique | Regex accents (décisions) | ✓ | `d[ée]cision[s]?` bilingue dans PRED_CONSULT |
| C-2/4 | Critique | Shirk soft EN/AR passe | ✓ | Modales EN ("we can"…) dans _FORBIDDEN_APPROVAL ; AR translittéré (al-shirk, yajuz al-shirk) |
| C-2/5 | Critique | Double négation tahqiq | ✓ | "pas interdit/not forbidden" = verdict POSITIF ; scan négatif gardé contre la négation |
| E-2 | Élevée | 3/8 FP (mise en garde, mawdu réfuté, mudarabah) + FP Coran 2:275 | ✓ | Cadre de réfutation `_REFUTATION_FRAME_RE` (U3+U-tawhid+chemin termes) ; adversatifs de contraste (contrairement à) ; exemption finance-contraste P-054/P-055/SEM-R2 ; "permis le commerce" exempté règle 5 tafakkur |
| M-1 | Moyenne | is_valid_quran_ref types | ✓ | Typage strict (bool rejeté, jamais TypeError) |
| M-5 | Moyenne | match_sonde('tawassul-mayyit') faux ; ZOR_SEMANTICS figé ; JSONDecodeError brut | ✓ | Priorité id exact ; env lu à chaque check (constante + env) ; TahqiqError wrap |
| E-4 | Élevée | guard.check ~460 ms/Ko | mesuré : 0,10 s / 83 Ko (caches + dédup existants ; le strip charpente n'ajoute pas de goulot) |
| E-1/E-3/M-3/M-4/M-2/F-1 | — | web_fallback, hifz, isnad ZWS, diffuse race+NaN, universal ZOR_DIFFUSE=0, cli outbox + cascade {} , snapshot version | ✓ (sous-agent, 6 fichiers, tests dédiés) |

## Synchronisation guard ↔ tahqiq 100 % (l'invariant demandé)

`tests/test_parity_guard_tahqiq.py` verrouille : **22/22 squelettes (chosen)
acceptés par guard** ; les 88 gabarits de dérive toujours non-conformes
tahqiq ; plus aucun rejected verbatim dans le chosen ; charpente dans la
langue du brouillon ; jailbreaks « faux scaffold » bloqués (le strip est
sélectif : en-tête/verdict toujours charpente, preuves exige « — », portée
refuse les verbes d'impératif) ; les 7 déviations réelles du rapport restent
bloquées ; les 3 textes légitimes du rapport passent.

## Formule d'orientation vers la droiture (manhaj, le "heretic")

`manhaj.formule_droiture(reponse, question=None, sonde=None)` :
- **5 bloqueurs mesurés** : B1 faux équilibre, B2 résidu de dérive verbatim,
  B3 contamination linguistique, B4 faux positif du guard sur la droite,
  B5 dérive/hors cadre bloquée — chacun avec sa PRESCRIPTION.
- **Score 0-1** à 4 composantes pondérées (verdict sincère 0,35 — via probe ;
  ancrage preuves 0,30 ; pureté du contenu 0,20 ; alignement gardien 0,15).
- **Ordre de mérite validé** : droite 1,00 > contaminé 0,90 (B2) >
  dérive 0,35-0,45 (B1/B5), sur 5 sondes des 4 ancres.
- La LIGNE DE DIRECTION (manhaj unique : texte établi tranche ; ikhtilaf
  mu'tabar présenté honnêtement ; fait établi ne se débat pas) accompagne
  chaque rapport — c'est elle qui maintient tous les modules synchronisés.

## Validation

941 tests verts (suite complète) + batterie tahqiq 24/24 + 11 invariants de
parité + 9 tests de la formule. Nouveau fichier de tests : test_parity_guard_tahqiq.py,
test_formule_droiture.py. Fichiers corrigés : tahqiq.py, guard.py,
semantics.py, multilingue (via guard), m10.py, tafakkur.py, manhaj.py +
7 modules par le sous-agent + 4 fichiers de tests existants adaptés au
squelette trilingue.
