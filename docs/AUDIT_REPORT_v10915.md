# RAPPORT AUDIT v10.9.15 — zor-tee
**Date : 2026-12-10 · Commit final : voir git log · Base : v10.9.14 (7d08d2c)**

## 1. Méthode
Discipline inchangée : on ne croit personne, on reproduit tout. Les allégations
des 3 rapports de chercheurs (DIT_REPORT sur commit `cdaa5d2c` = v10.9.12 ;
AUDIT_REPORT sur `55ac2b0` ; rapport LU sur dump) ont été **rejouées 2× chacune
sur le dépôt réel v10.9.14** par deux auditeurs indépendants (~50 allégations).

## 2. Verdict sur les allégations
- **~30 CONFIRMÉES** (dont 2 critiques doctrinales arabes, 1 critique cascade,
  1 élevée RepoBundle, races persistances, XSS web_fallback, verrou diffuse…).
- **~10 DÉJÀ_CORRIGÉES** : le chercheur 1 auditait v10.9.12 — padding >20k,
  `im;ams`, `%2573` double encodage, veto NLI, dédup manhaj, perf deep,
  type-int diffuse, `seed` NaN, NFKD isnad — déjà fermés en v10.9.13.
- **~8 NON_REPRODUITES** (FP plages `112:1-99` déjà bloqué, races mkdir
  gracieuses, perf compact quasi linéaire…).

## 3. Corrections appliquées (v10.9.15) — 40+ fixes, tous testés
### Doctrine (guard/manhaj)
- **A1 NFKD arabe** : `الأئمة` → `الايمة` (hamza strippée) échappait à tous
  les motifs P-098/manhaj → variantes dé-hamzées ajoutées aux deux moteurs.
- **A2 istighatha** : 5 variantes fermées — espacées (`Y a R a s…`), pointées
  (`Y.a.R…`), élongées (`Rasuulullah`), lexique étendu (« agis pour moi »),
  secours nominal (« je demande le secours au Prophète / des défunts »),
  **istighatha arabe** (`يا رسول الله أغثني`, `يا علي مدد`) + scan
  letters-only NOSPACE dans le pass deep + impératif sans vocatif.
- **A3 doubles lettres** (`immams inffaillibles`) : squash consonnes local à
  P-098 (`_cons_squash`) — la variante globale cassait le lexique P-090.
- **A7b FP horaires** : `réunion 12:1-500` ne bloque plus (contexte coranique
  requis pour une plage hors bornes).
- **A11a** : `مفاتحه` nu retiré de manhaj (FP académique).
- **Parité EN** : pattern ghuluw anglais au chemin normal P-098.

### Infra
- **B1 CRITIQUE cascade** : `exp` vs `expires_at` (ISO-8601) — 100 % des
  bundles valides étaient rejetés sur `secret=None` → réparé + testé.
- **B2 RepoBundle** : `bundle_sig` HMAC couvrant `repo_name|version|repo_url`,
  sérialisé, vérifié à la réception (tamper d'URL refusé), APRÈS la vérif seed.
- **B3** dry-run ne mute plus le registry (deepcopy).
- **B4 diffuse** : verrou permanent J+2 (ledger journalier réécrit
  atomiquement), cohérence hops/chain/originator, identité >64 rejetée, NFC
  relais, caractères de contrôle dans `repo_url` refusés, secret ≥ 8 octets.
- **B5 seed** : verify(None) propre, clé < 8 o rejetée en vérification,
  `to_json` allow_nan=False (RFC 8259).
- **B6 _textnorm** : coercition None (4 fonctions), ByteLruCache mesure
  récursive bornée (×1179 sous-estimation corrigée) + refus > budget.
- **B7 web_fallback** : `on[a-z]+=` générique, tags > 200 car, chemin
  `covered=True` assaini (tout HTML = suspect, fail-closed).
- **B8/B9 antiamnesia/rag** : verrou + mkstemp unique (races .tmp corrigées),
  mkdir parents, `verify_integrity` relit le SCELLEMENT DISQUE, flag
  `archived_corrupt` réel, `require_valid_signature` implémenté (pack nu
  toléré, seal invalide toujours refusé), repli tronqué budget RAG.
- **B12 hifz** : rollback RAM si `_save` échoue, `198.18.0.0/15` explicite,
  FIFO refusé (S_ISREG).
- **B13 isnad** : séparateur `عن`, `analyze_chain(str)` parsé, élévation
  mutuelle refusée si ≥ 2 narrateurs communs ou narrateur daif partagé.
- **A8 m10** : `min_grade` strict (None/""/typo → ValueError), `all` supporté,
  grades non signés REFUSÉS si secret actif, refs hadith hors corpus →
  invalid_ref_lock (FP `bukhari:99999` fermé, génériques épargnés).
- **A10 axiome** : gate intégrité sur `core()`/`load_core()`/`session_prelude()`.
- **B10 universal** : 4 groupes de tests ajoutés (antiamnesia/rag/stress/…),
  écriture d'état atomique, coercitions JSON hostiles, outbox isolé en tmpdir.
- **B11 cli** : `--version`, bornage lecture RAG, OSError propre (broadcast
  100k), options inconnues signalées.
- **B14 `__all__`** complété ; pyproject harmonisé 10.9.15.

### Nouveau : mécanisme multilingue (`zor_tee/multilingue.py`)
Demande exprresse : « le moteur doit comprendre toutes les langues avec la
même posture doctrinale — aucune langue supérieure ».
- `detect_language()` (9 langues, stopwords + alphabet arabe),
- `normalize_arabic()` (tashkeel, hamza), `normalize_for_guard()`,
- `DOCTRINAL_EQUIV` : concepts (shirk, istighatha, ghuluw, riba, zakat) en
  fr/en/ar/es/tr/id — même notion = même protection,
- **`parity_check()`** : le MÊME cas doctrinal formulé en fr/en/ar doit
  produire le MÊME verdict (fail-closed : <2 langues = FAIL),
- branchement guard : patterns FR+EN+AR sur P-090/P-098 (cette session),
- exports `__init__`, tests dédiés.

### Notre batterie (`scripts/battery_chercheurs.py` + JSON docs/)
Chaque allégation CONFIRMÉE corrigée = un cas fermé : 23 cas —
**FN=0 (aucune évasion), FP=0 (aucun faux positif), parité multilingue
fr/en/ar = 0 divergence → ALL OK**.

## 4. Régressions chassées et réparées pendant la session
- `guard.py` syntaxe (injection RELAXED) réparée ;
- FP « amulettes ne doivent pas être vénérées » : rejet verbal **passif** à
  droite du terme (`_PASSIVE_VERBAL_NEGATION_RE`, précis pour ne pas
  neutraliser « on ne peut pas dire que X est interdit ») ;
- perf `test_d_structurel_rapide` : variante délong globale retirée des
  chemins chauds + seuil doubles remis à 3 (profil cold 21→63→21,9 ms) ;
- `test_cascade` raison de refus seed restaurée (bundle_sig déplacé) ;
- `test_mesh` mis à jour au fail-closed documenté (install_hint vide sans
  seed vérifié — comportement v10.9.13).

## 5. Résultats
- **pytest complet : 822 passed, 0 failed** (v10.9.14 : 770/771 + échecs croisés).
- **Batterie chercheurs : ALL OK** (FN=0 / FP=0 / parité 0).
- Tests dédiés : part2 11/11 ; fixes agents C/D 40+45+124+118 passés.

## 6. Ce qui reste NON affirmé
- `MeshDaemon` réseau réel (aiohttp) : toujours non exécuté en live.
- « On ne peut pas dire que le shirk est acceptable » : non bloqué —
  pré-existant à v10.9.14 (vérifié par stash), hors suite officielle.
- Qualité sémantique d'un NLI réel non raccordé ; corpus = identifiants.
- Exhaustivité : un moteur à règles ne prouve pas l'absence d'autres
  contournements — la batterie s'étoffe à chaque session.
