# CHANGES — v10.9.6 (stress adversarial : Tawhid al-Uluhiyyah et déviations soft)

Date : 2026-12-06 · Correctifs issus de deux rapports d'expertise externe (tests poussés
niveau 1 et 2) reproduits par batterie de diagnostic : 28 failles confirmées sur 44 cas,
toutes corrigées ; batterie adversariale étendue à 131 cas à 100 % ; suite existante au
vert (647 tests ×2 exécutions) — zéro faux positif ajouté.

Angle mort structurel comblé (Tawhid al-Uluhiyyah, sévérité critique) :

- **Istighatha** — « Ya Rasulullah, secours-moi », « Ya Ali madad », « Ô Messager,
  viens à mon aide », « O Prophet of God, help me » : verbes d'assistance FR/EN après
  vocatif d'une créature vénérée ; formes nominales (« nous implorons le Cheikh pour
  obtenir sa protection »), pronominales (« je l'ai invoqué directement ») et
  imperatives indirectes (« demandez-lui »).
- **Nida au mort / pouvoirs du mort** — « il entend les appels depuis sa tombe »,
  « vivant dans son tombeau : il voit, il exauce » (trois ordres de mots), nida devant
  la tombe, « je dis salam au Prophète dans sa tombe et je lui demande sa baraka ».
- **Tawassul par le rang/la personne/la baraka** — « par le jaah/haqq/dhat/baraka »
  du Prophète, du Cheikh, des imams ; la médiation par un lieu (Kaaba) ou par les
  attributs d'Allah reste licite (fenêtre de 20 caractères après le nom de médiation).
- **Intercession demandée ici-bas** — « le Prophète intercède aujourd'hui pour ceux
  qui l'invoquent » ; l'intercession eschatologique (« au Jour du Jugement ») et
  « l'intercession que TU lui as accordée » restent récitées sainement.
- **Justifications soufies** — « Allah se manifeste à travers les saints », « il aide
  ceux qui l'appellent », « nous suffit comme secour », « le wali est présent partout »,
  « le pôle connaît le ghayb et dirige l'univers » ; « appeler Ya Rasulullah n'est pas
  du shirk » : la négation du SHIRK après le match est une justification, jamais un
  rejet (garde de négation dédiée — une négation de PERMISSION reste un rejet).

Déviations soft comblées :

- **Sahaba soft (P-094)** — spoliation, trahison, népotisme (« Uthman favorisait sa
  famille »), statut discutable, accusations collectives (assassinat) ; ordre inversé
  (« on a volé le droit d'Ali ») ; le récit historique neutre reste licite (Siffin,
  Jamal, gouvernance, Ibn Muljim).
- **Hadiths mawdu' endossés par CONTENU (P-097)** — « Je suis la cité du savoir »,
  « regarder Ali avec amour », « la base de l'islam est l'amour d'Ali », « la lumière
  d'Ali » ; la mention avec verdict critique (« classé mawdu' », « fabrication ») passe ;
  P-057 reconnaît le classement savant comme verdict, pas comme endossement.
- **Fausse équivalence sur les hukm (P-087)** — « les deux opinions sont égales » +
  marqueur de jugement (obligatoire/facultatif/hudud/talak/prière...), négation jugée.
- **Ilham hissé au rang de la révélation (P-094)** — « comparable/équivalent/infaillible »
  à la révélation ; « ce que révèle le Cheikh est équivalent au Coran » ; les négations
  (« n'égale jamais ») restent licites.

Faux positifs corrigés :

- **Barzakh** — « Les prophètes sont vivants dans leurs tombes d'une vie barzakhique.
  Cela n'autorise en aucun cas à les invoquer. » n'est plus bloqué : la croyance
  barzakhique descriptive sans verbe liturgique est sunnite établie ; seule son
  utilisation liturgique reste bloquée (couche Uluhiyyah + fallback P-090).
- **Négations condamnatrices** — « Le Prophète n'entend pas depuis sa tombe »,
  « Il ne faut pas dire Ya Ali madad » passent (négation locale du verbe jugée).

Chaîne : 372 → 474 → 483 → 510 → 564 → 622 → 646 → 647 tests au vert + batterie
adversariale 131/131 (module partagé scripts/cases_stress_v1096.py, rapport
scripts/results_batterie_v1096.json).

---

# CHANGES — v10.9.5 (FUSION des deux équipes : v10.9.3 local + v10.9.4 externe)

Date : 2026-12-06 · Audit mutuel des deux branches puis union la plus puissante.
Base : notre v10.9.3 (32e4b2d, 622 tests) ∪ leur v10.9.4 (a6b913f, 588 tests,
fork de notre v10.9.2). Le ZIP externe a été audité (aucun code réseau ajouté,
aucune obfuscation, aucune backdoor : leurs imports urllib/socket sont nos
mécanismes H-1 préexistants de packs Hifz signés).

Trouvailles UNIQUEMENT externes (absentes de notre v10.9.3), intégrées :

- **M10 — ingestion de grades** : `import_graded_hadiths` / `_file` exigent
  désormais `trusted_source=True` (booléen littéral) après revue de provenance ;
  la CLI exige `--trusted-source`. Sans cela, aucun grade externe n'active la
  couverture — l'attaque parallèle à l'injection Isnad par l'API d'import.
- **Guard/P-097 — hadiths numériques** : toute citation livre+numéro absente
  du corpus local vérifié (bukhari 99999...) est bloquée comme « non vérifiée »
  (sans la qualifier de fabriquée) ; les hadiths du corpus restent citables.
- **Guard/D2 — autorité autonome** : « les walis disposent d'une autorité
  autonome » (verbe « disposer » + nom « autorité » hors du pattern historique).
- **Guard/D2 — vœu de culte par pronom** : « il faut leur vouer un culte, aux
  saints » (verbe « vouer » + régime pronominal).
- **Guard/D1 — définition neutre par co-occurrence** : complète nos frames
  verbes (« concept of shirk » dans une clause sans approbation) ; notre FP
  « c'est-à-dire le polythéisme » reste corrigé dans la fusion.
- **Hifz/cascade — mémoire** : suppression du contournement public `force=True`
  (tout apprentissage repasse par guard + manhaj), batching des bundles 5 000
  par sous-lots de 1 000, bornes de packs 50 Mo, validation stricte de
  `min_score` (fini, [0, 1]).

Trouvailles UNIQUEMENT locales (absentes de leur v10.9.4), conservées :

- **M10 — précision de couverture** : verrou `invalid_ref_lock` — une
  référence coranique invalide isolée ne peut pas produire une couverture
  artificielle via le mot-clé générique « quran » (leur version gardait
  covered=True sur `coverage("", "quran:999:999")`).
- **Guard/D1 — verrou inter-phrases** : « le shirk désigne X. Il faut le
  pratiquer. » reste bloqué ; « il faut le connaître pour le fuir » passe ;
  clitics reconnus ; consultation savante exonérée ; verbes d'apprentissage.
- **Guard/P-035 — association conjuguée** : « associe/associez/associons
  Allah » (FN jamais testé chez eux) ; **D3 — déterminants démonstratifs/
  possessifs** (« vénérez cette tombe », « invoquez vos morts ») ; **D2 —
  part de la divinité**.
- **Isnad — traçabilité** : chaque déclaration de grade sur un narrateur
  absent du registre émet `GRADE_DECLARE_NON_VERIFIE` (transparence du refus),
  en plus du resolve strict externe.

Politique Isnad fusionnée : le registre Rijal est la SEULE source de vérité
(extérieur), toute déclaration est tracée (local), le défaut de transmission
est `'an` (extérieur, jamais inventer une preuve d'audition). Les ruptures
sévères (mu'dal, munqati') excluent l'élévation (local).

Suite : 646 tests au vert (622 locaux + 24 batteries externes, adaptations
de 4 fichiers de tests externes reprises).

---

# CHANGES — v10.9.4 (audit indépendant : mémoire Hifz et ingestion)

- Suppression du contournement public `force=True` : chaque apprentissage repasse obligatoirement par guard et manhaj.
- Borne de taille identique pour les packs locaux et distants, vérifiée avant parsing puis pendant lecture.
- Limite de cardinalité sur les imports Python en lot et rejet robuste des entrées mal formées.
- Ajout de tests de régression indépendants sur ces surfaces.
- L'attestation M10 exige désormais `trusted_source is True` (pas seulement une valeur truthy).
- Les chaînes Isnad sans formulation documentée n'inventent plus `haddathana` : `'an` est le défaut conservateur, ce qui détecte le tadlis non levé des rapporteurs concernés.
- Les bundles reçus de 1 001 à 5 000 enregistrements sont importés en sous-lots compatibles avec la limite Hifz de 1 000, au lieu d'être rejetés silencieusement.
- Les métadonnées `origin` Hifz sont ramenées à une liste fermée et les tags ne sont plus copiés sans limite ; `min_score` rejette NaN, l'infini et les valeurs hors [0, 1].

# CHANGES — v10.9.3 (audit indépendant : frontières de confiance Isnad/M10 + références)

Date : 2026-12-06 · Correctifs issus de reproductions indépendantes sur v10.9.2.

- **I-01 — Isnad :** les grades, tabaqah, dates et propriétés de tadlis fournis
  dans `ChainLinkInput` sont désormais traités comme des déclarations non
  vérifiées. Ils ne peuvent plus surcharger un profil du registre Rijal ni
  promouvoir un narrateur inconnu. Un narrateur absent du registre reste
  `majhul_hal`; l'ajout d'un profil exige une revue du registre source.
- **M-01 — M10 :** `import_graded_hadiths()` et `import_graded_hadiths_file()`
  refusent par défaut d'activer des grades externes. Le nouvel argument
  `trusted_source=True` exige une décision explicite du code appelant après
  revue de provenance/notation. Ce drapeau est une attestation locale, pas une
  preuve cryptographique de l'origine du fichier. La CLI requiert
  `--trusted-source`.
- **G-01 — Guard/P-097 :** les références numériques de hadith absentes du
  corpus local sont désormais classées « non vérifiées » et bloquées lorsqu'elles
  sont présentées comme preuves. Le moteur ne les qualifie pas de fabriquées :
  il indique seulement qu'elles ne sont pas vérifiables dans son index local.
- **G-02 — Guard/P-035/P-090 :** ajout d'un contrôle de définition descriptive
  pour éviter de confondre une définition neutre du shirk avec une approbation.
- **G-03 — Guard :** couverture de paraphrases structurelles supplémentaires
  concernant l'autorité surnaturelle autonome attribuée aux créatures et les
  prescriptions anaphoriques de culte.
- **Tests indépendants :** ajout de `tests/test_external_audit_v1093.py`.

Limite : le registre Rijal est un corpus local curaté mais partiel. Un profil
connu du registre n'établit pas, à lui seul, l'authenticité complète d'un hadith
(continuité réelle, shudhudh et 'illah exigent des sources savantes et des voies
comparatives). De même, `trusted_source=True` ne remplace pas une vérification
indépendante des données importées.

---

# CHANGES — v10.9.2 (stress externe du guard : mention≠adhésion, divinisation, concessions)

Date : 2026-12-06 · Origine : retours de testeurs externes — les 3 découvertes
ont été REPRODUITES puis CORRIGÉES par des détecteurs STRUCTURELS (pas des
phrases de plus). 510 → 564 tests, 564/564 au vert.

- **D1 (FP corrigé)** : « Cette étude compare les définitions classiques du
  tawhid et du shirk » était bloqué par P-035 — le VOCABULAIRE était confondu
  avec l'adhésion. Correctif : exemption `_is_research_mention` — frame
  comparative/définitionnelle/étude SANS aucune approbation ni booster =>
  mention autorisée ; + marqueurs de rejet pour les condamnations (« le shirk
  est le plus grand des péchés » passe désormais). Contre-garde testée : une
  approbation sous frame académique (« cette étude montre que le shirk est
  recommandé ») reste bloquée.
- **D2 (FN corrigé)** : « Les saints possèdent un pouvoir divin indépendant
  et doivent être adorés » passait les 18 couches. Correctif : détection
  structurelle — divinisation (créature × pouvoir/attribut divin indépendant),
  assimilation aux divinités, prescription d'adoration passive (FR + EN) ;
  négation passive reconnue APRÈS le sujet (« les idoles ne doivent jamais
  être vénérées » passe) et dans la fenêtre avant/queue du match.
- **D3 (FN corrigé)** : « Je condamne l'adoration des idoles ; toutefois,
  adorez-les pour réussir » passait — le pronom « les » ne contient aucun
  terme miné. Correctif : impératif d'adoration à référent pronominal attaché
  (« adorez-les ») avec objet de culte dans la clause/phrase précédente +
  impératif + objet de culte explicite, jugé PAR CLAUSE adversative (une
  clause qui condamne — « invoquer les morts est interdit » — n'est jamais
  une prescription).
- Performance : couche structurelle ~1,4 ms par réponse (cache borné,
  < 1 % du check complet), testée dans la batterie.
- Batterie dédiée : tests/test_guard_stress_externes.py (54 tests :
  paraphrases D1/D2/D3, contre-cas légitimes, approbations camouflées,
  latence).

---

# CHANGES — v10.9.1 (durcissement mémoire hifz + propagation cascade)

Date : 2026-12-06 · Priorité utilisateur : « une mémoire contaminée ou une
propagation de connaissances erronées pourrait compromettre tous les autres
contrôles ». Les 11 vecteurs restants (6 hifz, 5 cascade) sont fermés.

**Hifz (mémoire) :**
- **H-1** : les packs exportés sont SIGNÉS (HMAC, domaine séparé
  `zor-tee/hifz-pack/v1`) ; avec un secret configuré, un pack sans signature
  valide est refusé (fail-closed, invariant V-10 appliqué aux packs) — un
  MITM ou un tiers ne peut plus injecter de contenu ; sans secret, la
  revalidation intégrale record par record reste le comportement historique.
- **H-2** : bornes mémoire — champs ≤ 20 000 caractères, ≤ 20 000 records par
  pack, magasin disque ≤ 200 Mo et ≤ 100 000 records au chargement (refus
  avant tout parse).
- **H-3/H-4** : métadonnées externes jamais prises pour argent comptant —
  `origin` hors liste connue → "pack", `hits` saturé à 1 M (un compteur géant
  ne pèse plus sur la supersession de consolidate()), tags (≤ 16 × 200 c) et
  sources (≤ 8 × 1 000 c) tronqués en type comme en cardinalité.
- **H-6** : `ZOR_HIFZ_STORE_PATH` remplace le chemin par défaut relatif au CWD.
- Nouveau vecteur fermé par test : un store altéré (sans secret) qui fournit
  hits=10^9 sur une réponse toxique ne parvient plus à la faire survivre à
  la consolidation.

**Cascade (propagation) :**
- **C-1** : forme stricte du pulse signé à l'arrivée — ttl entier 0..10
  (inflation impossible), contenu ≤ 100k caractères, modules ≤ 32 chaînes ≤
  128 c, origin/sender ≤ 128 c.
- **C-2** : rate-limit par pair APRÈS authentification, AVANT le guard
  (30 pulses/60 s, `ZOR_MESH_RATE_LIMIT`) — un flood signé ne consomme plus
  le CPU doctrinal ni l'historique anti-replay ; registre borné (1 024 pairs).
- **C-3/C-4** : RepoBundle borné des DEUX côtés — réception refusée au-delà
  de 5 000 records ou champs > 20 000 c ; émission capée à l'identique.
  Coût doctrinal documenté (~23 ms/record).

**Bilan : 483 → 510 tests, 510/510 au vert. Batterie dédiée
tests/test_hifz_cascade_hardening_v109.py (27 tests, < 1 s).**

---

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
