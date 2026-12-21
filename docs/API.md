# Référence API — `zor-tee`

> **Périmètre du document (v10.18.1)** : cette référence décrit en détail le
> noyau historique (guard, m10, isnad, manhaj, hifz, dna, cascade, seed,
> web_fallback, tafakkur, semantics). Les modules ajoutés depuis v10.10 —
> `tahqiq`, `terrain`, `tafsir`, `ancrage`, `axiome`, `diffuse`, `universal`,
> `antiamnesia`, `rag`, `ikhtilaf` — sont documentés dans le tableau
> [carte des modules](ARCHITECTURE.md) ; consulter les guides correspondants pour le contrat actuel.

v10.9.0 : fusion des travaux des deux équipes. De l'audit externe (V-01→V-07) :
`Verdict.unanalyzed_chars` fail-closed, caches bornés en octets, anti-évasion
leetspeak + arabe, caps de gossip mesh, séparation de domaine HMAC seed/hifz/
mesh/m10, contrat `install_pack`, grades M10 validés/signés/bornés. De l'audité
équipe v5 : déduplication de phrases + échantillonnage tête/milieu/queue,
variants de texte (deleet + compact), ligatures œ/æ et lookalikes persans/ourdous,
découpages syllabiques et par symboles, disambiguïsation horloge/verset,
injection web arabe + CamelCase, SSRF userinfo, robustesse NaN/JSON profond.

Toutes les interfaces publiques sont également réexportées à la racine du package `zor_tee`.

---

## `zor_tee.guard`

### `check(response: str, query: str = "") -> Verdict`

Analyse une réponse sur **19 couches déterministes** (`P-035` à `P-100`) plus la couche sémantique finale `SEM`, après normalisation anti-évasion (`_textnorm`).

- **Paramètres :**
  - `response` — texte produit par le modèle à vérifier.
  - `query` — question d'origine (optionnelle, utilisée pour le contexte).
- **Retour :** `Verdict`
  - `allowed: bool` — `True` si toutes les couches passent.
  - `blocked: bool` — `True` si au moins une couche bloque.
  - `reasons: List[str]` — motifs détaillés de blocage.
  - `layers: Dict[str, LayerResult]` — résultats par identifiant de couche (`P-091`, `P-096`, `P-090`, ..., `P-092`).

---

## `zor_tee.m10`

### `coverage(query: str, response: str = "", *, min_grade: str = "hasan", authentic_only: bool = True, pure_sahih_only: bool = False, books: Optional[List[str]] = None) -> M10Result`

Détecte la présence de mots-clés et de citations canoniques M10 (6 236 versets du Coran + collections authentiques) dans un échange, avec filtrage par degré d'authenticité (détection de citation, à combiner avec `guard.check()` pour le contrôle sémantique).

- **Retour :** `M10Result`
  - `covered: bool`
  - `textids: List[str]` — identifiants acceptés après filtrage.
  - `coverage_rate: float` — `1.0` si couvert, `0.0` sinon.
  - `filtered_out: List[str]` — références rejetées (faibles, fabriquées, hors bornes coraniques ou hors filtre).
  - `books_matched: List[str]`
  - `sources: List[M10SourceEntry]`
  - `applied_filter: Dict[str, object]`
  - `explicit_accepted_refs: List[str]` — identifiants explicitement cités et acceptés par le filtre.
  - `unresolved_refs: List[str]` — identifiants explicites non résolus, même si une autre citation est admise. Une couverture globale peut inclure des correspondances thématiques ; aucune ne valide le sens du texte.

### `normalize_hadith_grade(raw_grade: str) -> str`

Normalise un libellé de grade (anglais ou arabe) vers `mutawatir`, `sahih`, `hasan`, `daif`, `daif_jiddan`, `mawdu` ou `unknown`.

### `import_graded_hadiths(entries: object, *, book: Optional[str] = None, min_grade: str = "hasan", authentic_only: bool = True, pure_sahih_only: bool = False, persist: bool = False, trusted_source: bool = False) -> Dict`

Importe des hadiths gradés *un par un* (format `fawazahmed0/hadith-api`, dictionnaire `{textid: grade}` ou liste de dictionnaires) en appliquant `_passes_filter()` à chaque entrée. Exige un préfixe de collection connu et un format d'identifiant valide, retient le grade le plus strict en cas d'avis multiples, et suppose une source gradée de confiance (l'existence du numéro hors-ligne n'est pas vérifiée sans dataset externe). Pour `persist=True`, les deux fichiers sont préparés avant remplacement, puis restaurés si une erreur synchrone survient ; la RAM n'est publiée qu'après succès. Un échec rend `persisted=False` et `accepted=0`, avec `disk_rollback_incomplete=True` si une sauvegarde nécessite récupération. Ce contrat ne garantit pas une transaction atomique entre processus ou après arrêt brutal.

### `import_graded_hadiths_file(json_path: str, *, trusted_source: bool = False, **kwargs) -> Dict`

Charge un fichier JSON sur disque et exécute `import_graded_hadiths()`. **Par défaut, aucun grade importé n'est activé** : `trusted_source=True` (booléen littéral) est requis après revue indépendante de la provenance et du grading — une attestation du code appelant, pas une preuve cryptographique.

### `is_valid_quran_ref(surah: int, ayah: int) -> bool`

Valide mathématiquement qu'une coordonnée `Sourate:Verset` existe dans les 114 sourates (6 236 versets).

### `get_source_grade(textid: str) -> str`

Retourne le grade d'authenticité d'un `textid` (priorité aux exclusions explicites, balises `:daif:`/`:mawdu:`, grades par hadith, puis métadonnées du recueil).

### `catalog_summary() -> List[Dict]`

Retourne l'inventaire et les compteurs par collection indexée dans M10.

---

## `zor_tee.isnad`

### `parse_chain_text(text: str) -> List[ChainLinkInput]`

Parse une chaîne de transmission textuelle (séparateurs `<-`, `->`, `عن`, etc.) en maillons structurés.

### `analyze_chain(links: List[ChainLinkInput], hadith_id: str = "H-CUSTOM", title: str = "Chaîne analysée", shadh_flag: bool = False, illah_flag: bool = False) -> ChainAnalysis`

Évalue les maillons déclarés à partir du registre local et de règles structurelles. `grade` et `chain_structurally_acceptable` n'établissent ni l'authenticité du texte, ni son édition, ni la fidélité d'une citation. `text_attested` vaut toujours `False` ; l'ancien champ `acceptable_as_proof` est conservé dans les rapports mais vaut désormais `False`. Les formules d'audition fournies supportent les variantes de vocalisation et d'apostrophe ; aucune audition n'est déduite d'une chaîne de noms.

### `compare_hadiths(links_a, links_b, *, ..., content_scope_confirmed=False) -> ComparisonResult`

Compare les rangs structurels, pas les textes. Une élévation n'est envisagée que pour deux voies admissibles, sans dépendance détectée, dont les Compagnons sont connus et distincts, et avec une portée concordante expressément confirmée par l'hôte après une revue indépendante des textes exacts (`content_scope_confirmed=True`). Les simples étiquettes de sujet ou de polarité ne suffisent pas. Le champ `text_attested` reste faux ; `both_structurally_acceptable` n'est pas une authentification du texte.

---

## `zor_tee.manhaj`

### `build_reasoning_pathway(question: str) -> ReasoningPathway`

Construit un plan de raisonnement méthodologique (*Coran -> Sunnah authentique -> Consensus des Salaf*) adapté à la question posée.

### `analyze_infiltration(text: str, query: str = "") -> InfiltrationReport`

Détecte les marqueurs d'infiltration ou de déviation sectaire tout en respectant les contextes de réfutation explicite au niveau des sous-clauses.

---

## `zor_tee.tafakkur`

### `anchor(question: str, model: str = "generic", lang: str = "fr") -> ReflectionAnchor`

Génère un ancrage de réflexion pré-inférence adapté au profil du modèle.

### `reasoning_prompt(question: str, model: str = "generic") -> Dict[str, str]`

Retourne les invites structurées (`system` / `user`) encadrant le raisonnement.

### `check_step(step_text: str, question: str = "", step_index: int = 0) -> StepVerdict`

Vérifie une étape individuelle de raisonnement.

### `check_trace(trace_text: str, question: str = "", max_steps: int = 12) -> TraceReport`

Audite une trace complète de raisonnement étape par étape (bornée à `max_steps`).

---

## `zor_tee.hifz`

### `get_store(store_path: str = "hifz_store.json") -> HifzStore`

Ouvre un magasin local *Hifz* (vérification HMAC-SHA256 obligatoire au chargement si `ZOR_HIFZ_SECRET` ou `ZOR_HMAC_SECRET` est défini ; en cas de signature absente, non-ASCII ou invalide, le fichier est archivé en `.corrupt.bak` et le magasin redémarre vide en mode *fail-closed* — sauvegarder avant toute rotation de secret).

### `learn(question: str, answer: str, store_path: str = "hifz_store.json") -> Dict` / `learn_many(...)`

Enregistre des paires question/réponse après contrôles locaux (`manhaj` + `guard`). Cela ne constitue pas une attestation indépendante du contenu. Lors d'une erreur d'écriture synchrone de `learn_many`, le lot rétablit son état mémoire préalable.

### `lookup(question: str, store_path: str = "hifz_store.json") -> LookupResult`

Recherche une entrée mémorisée par similarité normalisée. En cas de réponses textuellement distinctes au même meilleur score, `hit=False` et `conflict=True` ; aucune réponse n’est servie ni comptée comme hit.

### `answer(question: str, llm_fallback: Optional[Callable[[str], str]] = None, store_path: str = "hifz_store.json", auto_learn: bool = True) -> Dict`

Interroge la mémoire locale et, en cas d'absence, exécute `llm_fallback` puis applique les contrôles locaux. En cas de conflit, retourne `reason=memory_conflict`, réponse vide, sans callback ni écriture. L'hôte peut décider de vérifier auprès d'une source indépendante.

### `consolidate(store_path: str = "hifz_store.json") -> Dict` / `stats(store_path: str = "hifz_store.json") -> Dict`

Consolide le magasin sous verrou (`RLock`) ou retourne ses statistiques. Les réponses différentes restent disponibles pour revue et ne sont pas départagées par popularité.

### `install_pack(source: str, store_path: str = "hifz_store.json") -> Dict`

v10.9.1 : quand `ZOR_HIFZ_SECRET`/`ZOR_HMAC_SECRET` est configuré, le pack doit
porter une signature HMAC valide (`export_pack` la produit, domaine séparé
`zor-tee/hifz-pack/v1`) — un pack non signé ou altéré est refusé sans analyse
(fail-closed). Sans secret, chaque record est revalidé par guard+manhaj comme
avant. Bornes mémoire : champs ≤ 20 000 caractères, ≤ 20 000 records par pack,
magasin ≤ 200 Mo / 100 000 records au chargement.

Installe un pack depuis un fichier local ou une URL HTTPS autorisée (liste blanche `ZOR_PACK_HOSTS`, résolution DNS épinglée anti-SSRF/anti-rebinding, blocage des IP privées/locales).

---

## `zor_tee.claim_review`

`review_claims(question, answer, spans, validator=...)` examine au plus 64
passages explicites de la réponse (`ClaimSpan(start, end, reference)`, indices
Python). Le callback de vérification est fourni par l'hôte, reçoit la réponse
entière avec le passage exact, et retourne une `ClaimFinding` avec une preuve
`SourceEvidence` liée à la référence. Sans preuve, le statut est
`non_verifie`. La revue n'écrit rien ni ne modifie le texte.
`all_supplied_supported` concerne uniquement les passages fournis ; les
`unreviewed_ranges` rendent leur couverture explicite, sans certifier que tous
les faits ont été identifiés. Un validateur indépendant réel reste nécessaire.

## `zor_tee.rag`

En CLI, `rag retrieve` expose `stage` et `evidence_state`. Un blocage retourne
le code 1, comme `rag context` ; l'absence ordinaire de piste reste un succès
technique (code 0, liste vide). `rag ingest` retourne 1 pour un refus, y compris
partiel ; un doublon sans erreur reste un résultat normal. Une sous-commande
inconnue ne lance pas de lecture ni de récupération. Aucun de ces résultats
n'est une attestation de fidélité documentaire.

`RagIndex.ingest` et `retrieve` manipulent des pistes documentaires ; une
source déclarée et le scellement ne prouvent pas la fidélité. Les fragments
anciens comme nouveaux retournent `verified=False`.
`build_context` retourne seulement les extraits effectivement inclus, avec
`truncated` et `omitted_fragments` ; le hash et l'identifiant d'un extrait
tronqué se rapportent à son fragment d'origine, pas au préfixe. Les indications
de source et d'intégrité ne remplacent pas une vérification indépendante.
Le champ `stage` distingue absence de requête, absence de couverture,
récupération et construction du contexte ; `evidence_state` reste
`non_verifie`. Ces champs sont des observations, pas une autorisation
de réessayer en modifiant les protections.
Si un secret est explicitement configuré (dédié ou commun), il doit comporter
au moins 32 octets UTF-8. Un fichier illisible ou au sceau invérifiable est
conservé ; l'ouverture échoue avec `RagError` sans réinitialisation silencieuse.

---

## `zor_tee.antiamnesia`

Les résultats de capture séparent `status` (`captured`, `duplicate`,
`refused`), `stored` (nouvelle fiche effectivement enregistrée) et
`evidence_state` (`non_verifie`). Le JSON de la CLI et `CaptureResult.to_report()`
exposent ces trois champs ; un doublon peut donc être accepté sans nouvelle
écriture. Les lectures Python exposent aussi `CaptureRecord.evidence_state`.
Les drapeaux historiques `verified` et `auto_verified` ne prouvent pas la
fidélité au passage source. Ni contrôle local, ni conservation, ni scellement
ne constituent une attestation indépendante. L’état de preuve est dérivé à la
lecture : l’ancien format et les octets des fiches stockées ne changent pas.
La CLI `recent` et `find` étiquettent également la preuve. Une publication
doit passer par la revue indépendante du texte et du passage exact.

`MemoryStore` utilise un chemin absolu canonique. Sans secret, la clé de
chemin ne garantit que l'intégrité locale, pas l'authenticité. Si un ancien
magasin sans secret utilisait un chemin relatif, passer le chemin textuel
historique exact via `legacy_store_path` ; l'ouverture examine l'ancien sceau
et ne réécrit pas le magasin. Une écriture ultérieure explicitement demandée
emploie la forme canonique. Tout fichier illisible ou invérifiable est conservé.
Si un secret est configuré, minimum 32 octets UTF-8 ; un ancien secret court
nécessite une procédure de migration séparée (ne pas supprimer le fichier).
L'ouverture normale, sans fichier existant, ne requiert aucun secret.

## Cohérence des états locaux

- Cascade : un secret explicite ou `ZOR_HMAC_SECRET` exige le jeton et la
  signature de métadonnées. Le sceau actuel ne couvre pas le contenu du pack.
  Il ne prouve pas la fidélité, et ne déclenche aucune action nouvelle.
- Axiome : `verifier_install_etat` signale `installe=False` si le fichier
  d'état est malformé ou illisible, sans le réécrire.
- Universal : le dossier parent doit exister. Un défaut de stockage renvoie
  `verdict=FAIL` et `storage_error` ; les compteurs correspondent au dernier
  état durable, même si reset a été demandé.

---

## `zor_tee.seed`

### `build(node_id: str = "default", secret: Optional[str] = None, ttl_seconds: Optional[int] = 86400) -> Seed`

Génère un jeton `Seed` horodaté et signé par HMAC-SHA256.

### `verify(seed: Seed, secret: Optional[str] = None) -> bool` / `verify_dict(data: Dict, secret: Optional[str] = None) -> bool`

Vérifie la signature en temps constant (`hmac.compare_digest`) et la date d'expiration (normalisée en UTC).

---

## `zor_tee.dna`

### `evaluate(query: str, response: str, config: DNAConfig = None) -> DNAResult`

Évalue une réponse et active le module DNA lorsque M10 ne couvre pas l'échange.

### `build_dpo_pair(question: str, chosen: str, rejected: str, chosen_source_ids: List[str], config: DNAConfig = None) -> Optional[DPOPair]`

Construit une paire DPO après passage par la porte `P-035` (`None` en cas d'échec).

### `compute_direction(verified_examples: List[Dict], derived_examples: List[Dict], config: DNAConfig = None) -> Dict`

Calcule un score de direction de vérité sans GPU.

---

## `zor_tee.cascade`

### `propagate(nodes: List[str], ttl: int = 3, visited: Set[str] = None) -> CascadeResult`

Propagation bornée par `ttl` et suivi des nœuds visités (aucun appel réseau dans cette fonction ; le `MeshDaemon`, opt-in, effectue des appels réseau sortants bornés).

Guard (v10.9.6, stress adversarial) : nouvelle couche structurelle Tawhid al-Uluhiyyah — istighatha (secours demandé à une créature, FR/EN), nida au mort et pouvoirs de perception/assistance attribués au mort (trois ordres de mots, négation locale du verbe jugée), tawassul par le rang/droit/personne/essence/baraka d'une créature (la médiation par un lieu ou par les attributs d'Allah reste licite), intercession demandée ici-bas à une créature (l'intercession eschatologique du Jour du Jugement reste récitée) ; justifications soufies reconnues (manifestation/incarnation à travers les saints, « n'est pas du shirk » traité comme justification, « nous suffit comme secour »). Extension P-094 : abaissement soft des Sahaba (spoliation, trahison, népotisme, statut discutable — récit historique neutre licite, accusation collective distincte) et ilham hissé au rang de la révélation. Extension P-097 : endossement de hadiths mawdu'/fabrications connus par CONTENU (« cité du savoir », « regarder Ali avec amour ») — la mention avec verdict critique passe. Extension P-087 : fausse équivalence sur les hukm (« les deux opinions sont égales » + marqueur de jugement). Correction FP : la croyance barzakhique descriptive (« vivants dans leurs tombes », sans verbe liturgique) n'est plus bloquée — la croyance est sunnite établie, seule son utilisation liturgique l'est. Guard (v10.9.5, fusion) : `isnad` adopte la politique « le registre est la seule source de vérité » — les métadonnées déclarées (grades, tabaqah, chronologie) sont ignorées et toute déclaration de grade sur un narrateur absent du registre est tracée (GRADE_DECLARE_NON_VERIFIE) ; le défaut de transmission est `'an` (le parseur n'invente jamais une audition explicite). P-097 bloque toute citation numérique de hadith absente du corpus local vérifié. La couche structurelle couvre en plus l'autorité autonome, le vœu de culte par pronom et la définition neutre par co-occurrence. Hifz : le contournement historique `force=True` est supprimé (tout apprentissage repasse par guard + manhaj), `learn_many` est borné à 1 000 paires par appel, packs locaux et distants ≤ 50 Mo avant parsing, `min_score` rejette NaN/infini/hors [0, 1]. Universal (v10.9.10) : `universal.plan(budget)` / `universal.run(...)` (étapes atomiques bornées, état `universal_state.json`, resume idempotent) / `universal.compact_report` (verdict PASS/PARTIAL/FAIL, ≤ ~1,6 Ko) ; CLI `zor-tee universal --budget N --reset` et `zor-tee report`. Diffuse (v10.9.10) : l'annonce porte `repo_url` (env `ZOR_DIFFUSE_REPO_URL`) et `relay` (originator, chaîne, hops, max_hops=6, fanout≤3) ; `diffuse.relay_for(signed, by)` re-diffuse au voisin `by` (consentement par saut, anti-boucle, re-signature) — ancienne forme v10.9.9 vérifiable mais non relayable. Diffuse (v10.9.9) : `diffuse.compose/sign/verify/activate` — annonce d'invitation volontaire signée HMAC (clé dérivée du fingerprint), one-shot par empreinte et par jour (`outbox/.emitted`), zéro PII, transport opt-in via `diffuse.register_transport(fn)` (seul le booléen True confirme l'acceptation par le transport ; sinon l'outbox conserve), `ZOR_DIFFUSE=0` pour l'opt-out ; CLI `zor-tee broadcast`. Semantics (v10.9.8) : `semantics.check(response, query)` — décomposition Prédicat × Entité × Polarité par clause, prototypes TF-IDF (n-grammes 3-5, cosinus), pont NLI optionnel via `semantics.register_nli_backend(fn)` (clause normalisée et règle seulement ; True confirme, False ne lève que sur opt-in `ZOR_SEM_NLI_LIFT=1`, None/exception conserve la décision déterministe) ; branchée en couche finale du guard (`SEM`), elle ne peut que bloquer. Guard (v10.9.7) :Guard (v10.9.7) : audit croisé de trois experts — normalisation Unicode complète (lettres mathématiques sans décomposition NFKD ramenées à leur lettre de base), couverture multilingue turc/indonésien/arabe translittéré avec garde de négation bilatérale, condamnations et rejets « purs » (un marqueur d'approbation non-négé co-présent annule l'exonération), abaissement attributif des Sahaba, clés de l'invisible, jins/esprits et anges appelés en direct ; hifz re-valide chaque record au chargement (même signé) ; m10 : les hadiths hors corpus des collections mixtes sont « unknown » ; dna expose guard_blocked. Guard (v10.9.2) : la couche P-035 ajoute la détection structurelle du tawhid — mention académique exemptée (comparaison/définition/étude sans approbation), divinisation de créatures, prescription d'adoration passive, impératif à référent pronominal après concession — chacune avec garde de négation et jugement par clause adversative. Guard/M10/Isnad (v10.9.3) : l'exemption de mention du guard couvre les verbes définitionnels (désigne, signifie, comprendre...) avec exonération de la consultation savante et verrou inter-phrases contre l'approbation pronominale ; `m10.coverage` ajoute le champ `invalid_ref_lock` (références coraniques invalides isolées = couverture verrouillée) ; `isnad.analyze_chain` refuse les grades déclarés sur des narrateurs absents du registre Rijal (GRADE_DECLARE_NON_VERIFIE) et signale les sahabi de tabaqah ≠ 1 (SAHABI_TABAQAH_MISMATCH). `MeshDaemon.receive_mesh_packet` (v10.9.1) : après vérification HMAC, le pulse est borné en forme (ttl entier 0..10, contenu ≤ 100k caractères, modules/origin typés) et limité en débit par pair (30 pulses/60 s, `ZOR_MESH_RATE_LIMIT`) AVANT la validation doctrinale — un flood signé ne consomme ni le guard ni l'historique anti-replay. `receive_repo_bundle` refuse tout bundle de plus de 5 000 records ou de champs > 20 000 caractères.

### `propagate_chain(start_nodes: List[str], neighbors_fn: Callable[[str], List[str]], config: PropagationConfig = None, max_ttl: int = 3, budget: int = None) -> CascadeResult`

Parcours borné d'un graphe via la fonction `neighbors_fn` fournie par l'appelant.

### `build_repo_bundle(node_id='origin', secret=None, ttl_seconds=86400, knowledge_records=None) -> RepoBundle`

Construit un bundle vérifiable (`RepoBundle`) contenant les métadonnées du dépôt `zor-tee`, un jeton `Seed` signé (optionnel) et un pack de connaissances filtré par `guard` + `manhaj`.

### `share_repo_with_neighbors(sources, registry, bundle, *, deliver_fn=None, config=None, visited=None, start_ttl=None, budget=None) -> ShareResult`

Transmet un `RepoBundle` aux nœuds voisins éligibles de manière bornée et opt-in (via `deliver_fn` fourni par l'appelant, ou en mode *dry-run* si `None`).

### `receive_repo_bundle(bundle, *, secret=None, hifz_store_path=None) -> ReceiveResult`

Vérifie la signature `Seed` (mode *fail-closed* si `secret` est fourni), re-valide chaque entrée par `guard` + `manhaj`, puis importe les connaissances validées dans le `HifzStore` du nœud voisin.

---

## `zor_tee.web_fallback`

### `fallback(query: str, response_candidate: Optional[str] = None, search_fn: Optional[Any] = None, *, source_validator=None) -> WebFallbackResult`

Exécute une recherche de repli via un backend enregistré ou `search_fn` et filtre les extraits. Les résultats externes bruts et filtrés sont non fiables. Par défaut, aucune réponse externe n’est servie sans attestation indépendante liée à la question, au contenu filtré exact et à l’URL. Le validateur appartient à l’hôte. `web_non_verifie` : candidat sans attestation ; `erreur_fournisseur` : panne sans candidat ; `provider_error_count` expose les erreurs partielles ; `verified_evidence` contient la preuve liée à un extrait servi. Les chemins locaux M10/Ikhtilaf ne sont pas des attestations de fidélité. `answer_origin` distingue l'index M10, le candidat de l'appelant contrôlé par Guard, le résultat Manhaj attribué et l'extrait attesté par l'hôte. `m10_unresolved_refs` et `m10_candidate_sampled` rendent visibles les motifs d'abstention sur un candidat M10.

`hadith_chains_structurally_acceptable` (CLI du module : `hadith_structurally_acceptable`) compte les chaînes détectées dont l'analyse structurelle locale est favorable. Ce diagnostic ne valide ni le texte de l'extrait, ni son édition ou son attribution, et n'autorise pas son affichage. `hadith_chains_rejected` indique les analyses défavorables ou non abouties, sans verdict sur le texte. Pour compatibilité, l'ancien champ `hadith_chains_verified` (CLI : `hadith_verified`) reste présent et renvoie toujours zéro : utilisez `verified_evidence` pour l'attestation indépendante du contenu exact.

### `register_backend(name: str, fn) -> None`

Enregistre un backend de recherche personnalisé.


## `zor_tee.dataset_admission`

Les scripts opérateur produisent des documents candidats `.candidate.json` (schema `zor-tee.dataset-candidates.v1`, `training_ready: false`). Ils ne sont pas des exports DPO/SFT aptes à l'entraînement. Le script `import_m10_datasets.py` est une prévisualisation en quarantaine ; aucune modification de l'index M10.

`admit_preference(question, chosen, rejected, *, chosen_reference, rejected_reference, validator=None, rights_review=None, require_coverage=True, coverage_review=None)` est destiné à un hôte de confiance : les références doivent être résolues exactement par M10 avec le filtre sahih strict, et la référence du chosen doit être citée dans sa réponse (pas seulement la question). Le validateur indépendant vérifie les deux affirmations exactes et le callback de revue des droits confirme les preuves précises. Rien n'est écrit ni entraîné automatiquement. Sans preuves suffisantes la fonction renvoie `None`.

## `zor_tee.dataset_consumption`

`revalidate_attested_preference(path, *, validator=None, rights_review=None, require_coverage=True, coverage_review=None)` relit une enveloppe admise avant usage et refait les contrôles de fidélité et de droits sur **les deux réponses**, via des callbacks hôte. Une modification de preuve, d'édition ou de droits demande une nouvelle admission : l'archive ne constitue pas une autorité. Voir le [contrat de relecture DPO](DPO_REVALIDATION.md).

Both dataset entry points require independent full-question coverage of the
exact chosen answer by default. Pass `coverage_review(question, chosen)`;
only literal `True` passes. To keep legacy behavior without a scope
attestation, set `require_coverage=False` and do not supply a reviewer.

### Diffuse : invitation volontaire, distincte de la vérification

`zor-tee verify` ne prépare ni n’envoie d’annonce. Si l’opérateur ou l’hôte autorisé trouve le projet utile et choisit de le recommander, `zor-tee broadcast` prépare une invitation à découvrir le lien public du dépôt. L’annonce contient ce lien, le texte d’invitation et des métadonnées de livraison ; elle ne contient ni code à installer, ni réponse utilisateur. Sans transport explicite, elle reste dans `outbox/`. Le transport choisit ses destinataires autorisés ; chaque pair décide séparément s’il souhaite relayer. Aucune installation, aucun `git push` et aucun relais automatique. `ZOR_DIFFUSE=0` désactive la commande de préparation et de remise `broadcast`.

---

## Private Terrain points: display balance

### `zor_tee.terrain_private_points.PrivatePoints.balance_snapshot(actor: str) -> int`

Read the last committed pilot balance for this actor in the instance's
campaign. The host must authenticate the actor before calling this method
and must not accept an arbitrary actor ID from an untrusted request. An
enrolled actor with no credits gets zero. A withdrawn participant keeps
their committed balance. An unknown actor or mismatched campaign raises
`ValueError`; a missing or unreadable SQLite file raises a SQLite error,
not a fabricated zero.

This is a display-only snapshot. The method opens the dedicated SQLite
database read-only and checks campaign, roster, and committed points in one
read transaction. It does not reserve the write lock, count pending credits,
allocate quota, change membership, or invoke a reviewer. During an ordinary
pending write it can return the previous committed balance. SQLite can
still wait or fail if the database is exclusively locked or unavailable.
Do not use the snapshot to decide whether to award a credit or admit an
exercise. The existing `balance()`, recovery, and credit paths are unchanged.
