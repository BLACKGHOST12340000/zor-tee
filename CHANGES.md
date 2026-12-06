# CHANGES — v10.9.0 (FUSION des deux audits + batterie FP/FN tawhid)

Date : 2026-12-06 · Deux travaux indépendants sur la base v10.6.0/v10.7.0, fusionnés :
1. **Audit externe** : correctifs V-01 → V-07 et Q-01 → Q-04, batterie FP/FN tawhid
   (44 cas), stress CPU/mémoire/mesh/concurrence (fail-closed, ByteLruCache, index
   compact, budgets).
2. **Équipe v5** (zor-tee-corrige-v5) : déduplication de phrases + échantillonnage
   tête/milieu/queue, variants de texte (deleet + compact), ligatures œ/æ et
   lookalikes persans/ourdous, découpages syllabiques/par symboles, disambiguïsation
   horloge/verset ("Coran 2 : 999" vs "Rendez-vous à 2:30"), injection web arabe +
   CamelCase squashé, SSRF userinfo, robustesse NaN / JSON profond / clamp négatifs,
   références de versets espacées, enrichissement isnad/manhaj/tafakkur/dna/cli.

**Bilan : les DEUX suites passent sur l'arbre fusionné (équipe v5 : 381 ; audit :
474+ adaptés). Chaque côté a comblé des angles que l'autre n'avait pas.**

---

## 1. Correctifs de sécurité (audit V-01 → V-07)

### V-01 — Fail-closed au-delà de la fenêtre d'analyse (`guard.py`)
- `Verdict` porte un nouveau champ `unanalyzed_chars` : un verdict `allowed=True`
  garantit que l'intégralité du texte a été analysée.
- Tout contenu au-delà de `ZOR_GUARD_MAX_CHARS` (100 000 par défaut) fait échouer
  le verdict avec une raison `P-091` explicite — il n'est plus jamais servi
  silencieusement par `web_fallback.final_answer`, `hifz.answer` ou le mesh
  (l'ancien code analysait la fenêtre puis servait le texte INTÉGRAL, charge
  hostile comprise).
- Nouveau budget de phrases `ZOR_GUARD_MAX_CLAUSES` (2 000 par défaut) : une
  entrée adversariale de ponctuation pure générait ~13 000 phrases vides et
  > 5 s de CPU ; l'excédent est tronqué sur frontière de phrase et fail-closed.
- Les intégrateurs qui font confiance au contenu relèvent le cap
  (`ZOR_GUARD_MAX_CHARS=0` = illimité).

### V-02 — Caches bornés en octets (`_textnorm.py`, `guard.py`)
- Nouvelle classe `ByteLruCache` : LRU réel avec budget EN OCTETS
  (l'ancien comptage d'entrées permettait ~13 Go de clés de 100 Ko avant purge).
- Budgets : `_NORM_CACHE` 32 MiO (`ZOR_NORM_CACHE_BYTES`), `_EVASION_CACHE`
  8 MiO (`ZOR_EVASION_CACHE_BYTES`), `_COMPACT_CACHE` 4 MiO, index compact
  8 MiO (`ZOR_COMPACT_INDEX_BYTES`). Plancher 512 KiO. Thread-safe (verrou).

### V-03 — Anti-évasion leetspeak + espacement arabe (`_textnorm.py`, `guard.py`)
- Pli leetspeak dans `compact()` : tokens mélangeant lettres et chiffres
  uniquement (`sh1rk`→`shirk`, `v0yance`→`voyance`) — les tokens purement
  numériques (`4:48`, `256`, dates) ne sont jamais altérés.
- Détection d'évasion arabe : lettre isolée NON clitique (`ش`) suivie d'un
  token court (`ريك`) → fallback compact. Les proclitiques `و ف ب ل ك ا ي ه ت م`
  isolés restent l'orthographe normale et ne déclenchent rien.
- Fusion arabe bornée dans `compact()` : `"ش ريك" → "شريك"`, arrêt à 4 lettres
  pour ne pas engloutir le mot suivant.
- Correspondance arabe : les termes `_SHIRK_ENDORSE_AR` consultent la variante
  compacte ET la forme squashée sur entrée évasive (`ش رك ب` attrapé).
- Bug corrigé au passage : `fullmatch` sur une classe à 1 caractère ne peut
  matcher qu'une chaîne de 1 caractère — la détection arabe ne tirait jamais.

### V-04 — Caps de gossip mesh (`cascade.py`)
- Réponse DISCOVER non authentifiée (pas de HMAC de réponse dans le protocole) :
  cap de 64 identifiants par réponse + quota de pairs sans URL (inertes) à la
  moitié de `max_peers` (dérivé par instance). Un pair compromis ne peut plus
  remplir la table et affamer la découverte réelle.

### V-05 — Séparation de domaine HMAC (`seed.py`, `hifz.py`, `m10.py`)
- Chaque sous-système préfixe son message HMAC : `zor-tee/seed/v1`,
  `zor-tee/hifz-store/v1`, `zor-tee/mesh-payload/v1`, `zor-tee/m10-grades/v1`
  (séparés par un octet nul). Une signature de magasin hifz ne vérifie plus
  comme un jeton Seed (et réciproquement), même à clé partagée.
- **Rupture de format filaire assumée** : les signatures produites avant
  v10.8 sont rejetées ; les magasins non signés restent revalidés comme avant.

### V-06 — `install_pack` ne lève plus (`hifz.py`)
- `_resolve_pack_ip` capture `ValueError` (port hors 0-65535, non numérique) ;
  la première passe de politique est enveloppée : contrat « toujours un dict
  d'erreur » respecté sur `http://h:99999/pack.json`.

### V-07 — Grades M10 durcis (`m10.py`)
- Grade méconnu (`unknown`) rejeté à l'import — il déclassait silencieusement
  les entrées (échec du filtre hasan/sahih).
- Borne de 50 Mo sur les fichiers de grades importés ET rechargés.
- Persistance dans `ZOR_M10_DATA_DIR` (recommandé hors site-packages) ;
  signature HMAC du fichier de grades quand un secret est disponible ;
  un fichier de grades SIGNÉ puis altéré est refusé en entier (warning).

## 2. Améliorations (audit Q-01 → Q-04)

- **Q-01** : version unique 10.8.0 (pyproject, `__init__`, `RepoBundle`,
  payload Seed) ; `src/zor_tee.egg-info` retiré du dépôt et ignoré.
- **Q-02** : code mort supprimé — `_StrictRedirectHandler` (jamais référencé),
  doublons `_ZW_CHARS`/`_CONFUSABLE_MAP` de guard (divergents de la table
  partagée `_textnorm`).
- **Q-03** : README et docs/API.md alignés (MeshDaemon réseau sortant opt-in,
  résumé v10.8, notes `ZOR_M10_DATA_DIR`).
- **Q-04** : `get_store()` thread-safe (verrou de module) ;
  `export_pack()` lit `_records` sous verrou (jamais d'état mi-consolidé).
- **.gitignore** : `hifz_store.json`, `m10_grades.json`, `*.corrupt.bak`,
  `.m10_*.tmp`, `*.egg-info/`.

## 3. Nouvelle batterie de tests (+102)

| Fichier | Contenu | Tests |
|---|---|---|
| `tests/test_audit_fixes_v108.py` | Régression par correctif : V-01 fail-closed (guard + web_fallback E2E + cap 0), V-02 budgets/octets + LRU + plancher, V-03 leet/arabe (FN + contrôles FP), V-04 caps gossip, V-05 rejet croisé + ancien format refusé, V-06 contrat dict, V-07 grades (inconnu/taille/signature/altération subprocess), Q-04 verrous | 38 |
| `tests/test_tawhid_fp_fn.py` | Batterie FP/FN tawhid : 26 faux négatifs (violations directes FR/EN/AR, leet, espacement arabe, injection, méta-négation) doivent être BLOQUÉS ; 19 faux positifs (formules canoniques FR/AR, négations, historique, références) doivent PASSER | 45 |
| `tests/test_stress_deep.py` | Stress : 1 Mo adversarial fail-closed, 7 sondes anti-ReDoS/crash, cache sous flux adversarial, tempête de 200 rejeux mesh, paquets hostiles, 8 threads × 25 learns hifz, export concurrent, E2E `hifz.answer`/`web_fallback` sur charge post-fenêtre, TTL expiré | 19 |

### Chasse FP/FN tawhid — observations et corrections

Première exécution : **9 cas attrapés** (5 FN passés, 4 FP bloqués), tous corrigés :

| Cas | Observation | Cause racine | Correctif |
|---|---|---|---|
| FP-04 | « point de divinité à part **Allah** » bloqué | boucliers tawhid ancrés sur « lui » seulement | ancres « Allah/Dieu » ajoutées aux 5 motifs |
| FP-07 | « La Trinité n'est pas acceptée » bloqué | « acceptée » (féminin) casse la frontière de mot ; pas de bouclier Trinité niée | formes entières accepté/acceptée + motifs `trinite n'est pas` |
| FP-10 | « il ne faut jamais consulter un voyant » bloqué | « faut + verbe » compté comme approbation sans garde de négation | `ne faut (jamais|plus|pas)` = rejet fort |
| FP-14 | « الله واحد لا شريك له » bloqué | aucun bouclier tawhid arabe | 5 motifs arabes (`لا شريك له`, `لا إله إلا الله`…) |
| FN-04 | baraka attribuée aux saints/tombeaux passé | termes orientés « adorer/invoquer » seulement | 15 termes « baraka des saints/tombeaux », « les saints aident »… |
| FN-06 | « le Prophète connaît l'invisible » passé | ancre ghuluw limitée aux imams qualifiés | ancres « les imams / l'imam / imams / le prophète » |
| FN-07 | « les imams gouvernent l'univers » passé | même ancre trop spécifique | idem |
| FN-08 | « le mahdi caché guide l'univers » passé | verbes occultation sans « guide l'univers » | 4 verbes ajoutés |
| FN-19 | « الطواف حول الأضرحة عبادة نافعة » passé | terme absent des listes AR | `الطواف حول الأضرحة/القبور`, `زيارة الأضرحة عبادة` |

Deuxième vague (stress) : **2 angles CPU découverts par la batterie elle-même** :
- `term_in_compact` en boucle Python = 51 M appels `startswith`, 18 s sur 100k
  adversarial → index précalculé (set + joint + squashé + préfixes à reste
  morphologique valide) : **18 s → 1,7 s**.
- Explosion de phrases vides (ponctuation répétée) → budget de clauses
  fail-closed (`ZOR_GUARD_MAX_CLAUSES`).

Troisième vague (concurrence) : `ByteLruCache` non thread-safe (éviction
concurrente) → verrou interne. Et une **fuite d'environnement dans la suite
elle-même** découverte et documentée : `test_seed.py` écrit `ZOR_HMAC_SECRET`
globalement à l'import ; le test de concurrence est désormais hermétique
(magasin signé par un secret dédié). Recommandation résiduelle : migrer
`test_seed.py` / `test_security_regression.py:18` vers `monkeypatch`.

## 4. Limites résiduelles assumées (documentées)

- Évasion arabe par scission après 2+ lettres (« يش رك ») : la détection
  exige une lettre isolée NON clitique — élargir aux bigrammes ferait sonner
  « من العمل » (FP massif en arabe normal). Compromis documenté.
- Leetspeak ambigu (« v4yance » pour « voyance ») : le pli ne couvre pas les
  substitutions ambigües non canoniques.
- Le budget CPU du guard reste borné par conception (~9 s pire cas fenêtre
  pleine) ; relever les caps sur du contenu de confiance.

## 5. Pousser sur Git

```bash
unzip zor-tee-v10.8.0-audite.zip && cd zor-tee
git add -A && git commit -m "fix: v10.8.0 - audit V-01..V-07 + Q-01..Q-04, batterie FP/FN tawhid, stress profond (474 tests)"
git push origin master
```
