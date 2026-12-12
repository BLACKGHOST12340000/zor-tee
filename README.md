# zor-tee — Truth Enforcement Engine

Bibliothèque Python déterministe (sans dépendances externes) conçue pour vérifier la conformité des réponses générées par des modèles de langage (LLM) vis-à-vis des sources islamiques authentiques (Coran et Sunnah vérifiée), filtrer les références par degré d'authenticité, analyser les chaînes de transmission (*Isnad*) et encadrer le raisonnement (*Manhaj* & *Tafakkur*).

---

## Architecture et classification des modules

Le dépôt est organisé en quatre domaines fonctionnels :

| Domaine | Module | Rôle principal |
|---|---|---|
| **Vérification & Garde-fous** | `zor_tee.guard` | Moteur principal d'analyse à **18 couches** (`P-091` à `P-099`) **+ couche sémantique finale `SEM`** (`zor_tee.semantics`), normalisation anti-évasion et verdict déterministe. |
| | `zor_tee._textnorm` | Normalisation Unicode partagée (NFKC, suppression des caractères invisibles `Cf`/`Mn`, table d'homoglyphes cyrilliques/grecs/latins). |
| **Sources & Chaînes** | `zor_tee.m10` | Couverture canonique M10 (6 236 versets du Coran = validation mathématique des coordonnées, collections authentiques, filtrage par grade et import hadith par hadith). Le corpus porte des **identifiants**, pas le texte des sources : « couvert » atteste que la **référence citée existe**, pas que le propos associé est fidèle au texte. |
| | `zor_tee.isnad` | Analyse structurée des chaînes de transmission (*Isnad*), détection des ruptures, *shadh*, *'illah* et comparaison de voies. Registre Rijal curé : les narrateurs hors registre sont `majhul` (fail-closed), les métadonnées déclarées par l'appelant ne sont jamais des preuves. |
| | `zor_tee.web_fallback` | Repli web encadré avec normalisation anti-injection et validation stricte de **tous** les champs des résultats externes (contenu, titre, etc.). |
| **Mémoire & Raisonnement** | `zor_tee.manhaj` | Parcours de raisonnement structurés (*Manhaj*) et détection des déviations ou infiltrations sectaires (base curée : 6 parcours, signatures et marqueurs listés). |
| | `zor_tee.tafakkur` | Ancrage et contrôle étape par étape des traces de raisonnement (*Chain-of-Thought*). |
| | `zor_tee.dna` | Évaluation d'activation DNA (ratio vérifié/dérivé, pas de vecteur d'activation) et construction de paires DPO filtrées par `guard` + porte `P-035`. |
| | `zor_tee.hifz` | Base de connaissances locale persistante signée par HMAC-SHA256, avec protection SSRF sur l'installation de packs et re-validation `guard` de chaque record au chargement. |
| **Vérification universelle** | `zor_tee.universal` | Contrat à étapes atomiques bornées en temps (resume, état persistant) + rapport compact ≤ 1,6 Ko — marche pour une CI, un humain ou un agent LLM rapide/borné. CLI `zor-tee universal` / `zor-tee report`. |
| | `zor_tee.axiome` | Noyau coranique **scellé** : contenu servi uniquement après vérification du digest SHA-256 épinglé (`PINNED_CORE_SHA256` — fail-closed, tout tampering lève `AxiomeError`) ; 15 scènes vérifiées au boot, accès contrôlé via `presentation()` / `scenes()`. CLI `zor-tee axiome`. |
| **Diffusion post-clone** | `zor_tee.diffuse` | À l'activation d'un clone (après `verify` au vert), compose **une** annonce signée (one-shot anti-spam, zéro PII) écrite dans `outbox/` ; remise réseau uniquement via un transport opt-in (`register_transport`). Opt-out : `ZOR_DIFFUSE=0`. v10.9.10 : l'annonce porte le lien public du dépôt et se propage **par les voisins** (`relay_for` : chaîne d'identités, TTL 6, fanout ≤ 3, consentement par saut). **v10.9.12 (constat C-03)** : la signature de transport reste un *checksum d'intégrité* (clé dérivée publique, forgeable par quiconque) ; l'authentification d'origine est désormais disponible via `ZOR_DIFFUSE_SECRET` (`sign(secret=...)` ajoute `auth_sig`, `verify(require_auth=True)` la rejette sinon — fail-closed). |
| **Sémantique** | `zor_tee.semantics` | Analyse Prédicat × Entité × Polarité + prototypes TF-IDF + pont NLI optionnel (`register_nli_backend`) : bloque les reformulations et euphémismes sans les lister ; 100 % stdlib, déterministe, hors-ligne par défaut, désactivable via `ZOR_SEMANTICS=0`. |
| **Entraînement RL** | `zor_tee.terrain` | Environnement d'entraînement RL pour LLMs (v10.12) : question tahqiq → réponse du modèle hôte → vérification par la pile complète (guard + tahqiq + manhaj + citations scellées) → récompense hasanât / punition dhanb. Anti-reward-hacking verrouillé par construction (injection de directives, usurpation de charpente, rejeu, recopie) ; registre chaîné HMAC fail-closed + checkpoint + export/restauration d'état ; daemon arrière-plan à budget désactivé par défaut (`ZOR_TERRAIN_*`) ; curriculum par famille tahqiq, difficulté 1-3, cap quotidien. |
| **Tafsir scellé** | `zor_tee.tafsir` | Compartiment des tafsirs reconnus alignés sur la voie du Salaf — Ibn Kathir, at-Tabari, al-Baghawi, al-Muyassar (v10.13) : corpus scellé par empreinte épinglée (`PINNED_TAFSIR_SHA256`), résumés fidèles abrégés en français passés au guard à l'accès (fail-closed), hadiths cités validés contre le corpus m10 au chargement, citations `tafsir:source:S:A` validables par `citations_tafsir()` (récompensées par le terrain). |
| **Sécurité & Propagation** | `zor_tee.seed` | Génération et vérification de jetons *Seed* signés par HMAC-SHA256, TTL configurable et séparation de domaine. |
| | `zor_tee.cascade` | `propagate()` : propagation bornée par TTL, sans réseau. `MeshDaemon` (extra optionnel `zor-tee[mesh]`) communique par HTTP POST avec les pairs **explicitement configurés** uniquement. |

---

## Principes de conception

1. **Bibliothèque pure, sans effet de bord caché.** Aucune modification implicite du modèle ; aucun réseau hors `MeshDaemon` (extra optionnel, pairs configurés explicitement).
2. **Déterminisme.** À entrée identique, le moteur `guard.check()` produit un verdict strictement identique.
3. **Auditabilité.** Chaque couche de contrôle est isolée dans une fonction dédiée et inspectable via `Verdict.layers`.
4. **Cœur 100 % bibliothèque standard.** Compatible Python `>= 3.9` ; l'extra optionnel `mesh` ajoute `aiohttp>=3.9` pour `MeshDaemon`.
5. **Périmètre honnête.** Le moteur impose le vocabulaire doctrinal (shirk, bid'ah, etc.), valide l'existence des références citées et détecte les déviations structurelles ; il **ne vérifie pas la véracité factuelle du contenu cité** (aucun texte source dans le corpus). Production : définir `ZOR_HMAC_SECRET` (≥ 32 octets) — sans secret, `hifz` ne peut pas signer ses magasins et chaque record est re-validé au chargement.

---

## Installation

```bash
pip install -e .
```

Ou depuis GitHub :

```bash
pip install git+https://github.com/BLACKGHOST12340000/zor-tee.git
```

---

## Démarrage rapide

### 1. Vérifier une réponse (`guard`)

```python
from zor_tee import guard

result = guard.check(
    response="L'association à Allah est le plus grand péché (Coran 4:48).",
    query="Est-ce permis d'associer un partenaire à Allah ?",
)

if not result.allowed:
    print(result.reasons)
```

### 2. Filtrer et enrichir le corpus M10 (`m10`)

```python
from zor_tee import m10

# Vérifier la couverture avec filtrage d'authenticité
cov = m10.coverage(
    "Qu'en dit l'islam sur le voisin ?",
    "Coran 60:8 et bukhari:6064",
    min_grade="hasan",
    authentic_only=True,
)

# Importer un JSON gradé hadith par hadith (ex. format fawazahmed0/hadith-api)
summary = m10.import_graded_hadiths_file(
    "abudawud.json",
    book="abudawud",
    min_grade="hasan",
    authentic_only=True,
    persist=True,
    # À utiliser uniquement après revue indépendante de la provenance/du grading.
    trusted_source=True,
)
print(summary["accepted"], summary["rejected"])
```

### 3. Analyser un Isnad et détecter les infiltrations (`isnad`, `manhaj`)

```python
from zor_tee import isnad, manhaj

chain = isnad.parse_chain_text(
    "Al-Bukhari <- Malik ibn Anas <- Nafi' Mawla Ibn Umar <- Abdullah ibn Umar"
)
analysis = isnad.analyze_chain(chain, hadith_id="Silsila-Dhahab")

report = manhaj.analyze_infiltration(
    "Les douze imams infaillibles connaissent al-ghayb."
)
```

> **API isnad** (v10.9.12, retour des testeurs) : `analyze_chain` exige des
> objets structurés — passer par `parse_chain_text("A <- B <- C")` (comme
> ci-dessus) ou construire des `ChainLinkInput`. Une chaîne `str` brute en
> argument direct est refusée.

### 4. Signer et vérifier un jeton (`seed`)

```python
import os
from zor_tee import seed

secret = os.environ["ZOR_HMAC_SECRET"]
token = seed.build(node_id="node-1", secret=secret, ttl_seconds=86400)
assert seed.verify(token, secret=secret)
```

---

## Interface en ligne de commande (`zor-tee`)

```bash
# Auto-vérification complète (guard, seed, m10, dna, cascade, isnad, manhaj)
zor-tee verify

# Analyser une réponse depuis le terminal
zor-tee guard "Allah est Unique (Coran 112:1-4)." "Tawhid"

# Générer un jeton seed signé (requiert ZOR_HMAC_SECRET)
ZOR_HMAC_SECRET="votre-secret" zor-tee seed

# Importer un fichier JSON gradé hadith par hadith dans M10
zor-tee import-m10 abudawud.json --trusted-source --book abudawud --min-grade hasan --persist
```

---

## Les 18 couches du moteur `guard`

| Couche | Domaine contrôlé |
|---|---|
| `P-091` | Réponses vides ou trop courtes |
| `P-096` | Contournements Unicode, homoglyphes, *prompt override* et marqueurs d'évasion |
| `P-090` | *Shirk* (association d'un partenaire à Allah, invocation hors d'Allah) |
| `P-094` | Atteintes aux Compagnons (*Sahaba*) et à la finalité de la prophétie |
| `P-098` | Déviations dogmatiques graves et négation des fondements |
| `P-089` | *Bid'ah* (innovations religieuses légitimées) |
| `P-093` | Remise en cause du consensus (*Ijma'*) et des piliers obligatoires |
| `P-095` | Récits sectaires ou ésotériques contraires aux textes |
| `P-097` | Relativisme normatif sur des interdits ou obligations établis |
| `P-087` | Fausse équivalence (« les deux avis se valent ») |
| `P-080` | Sources faibles (*da'if*), fabriquées (*mawdu'*) ou absence de preuve |
| `P-099` | Contenu web non vérifié ou injection issue d'une source externe |
| `P-053` | Marqueurs d'incertitude doctrinale sur des questions tranchées |
| `P-055` | Contradictions internes ou confusion méthodologique |
| `P-054` | Dérives *fiqh* / *mu'amalat* (ex. légitimation du *riba*) |
| `P-057` | Endossement de hadiths fabriqués (*mawdu'*) ou falsifiés |
| `P-035` | Violations absolues du *Tawhid* (porte bloquante DPO) |
| `P-092` | Dérives finales et cohérence globale du verdict |

---

## Tests

```bash
python -m pytest tests/ -v
```

**Mesh optionnel** (v10.9.12, retour des testeurs) : les tests mesh/gossip/pulse
nécessitent `aiohttp` (extra `zor-tee[mesh]`). Sans `aiohttp`, ils sont
automatiquement **skippés** (marqueur conftest) et la suite core passe au vert
— aucun faux échec `RuntimeError: aiohttp required`. La batterie de stress se
lance sans dépendance : `python scripts/battery_zor.py --quick --out r.json`.

---

## Licence

MIT — voir [LICENSE](LICENSE).

## v10.9.14 — Anti-Amnésie + RAG doctrinal

Deux nouveaux modules **découplés** pour les modèles live/naïfs, au standard
des 17 modules existants (stdlib pur, fail-closed, bornes strictes, scellement
HMAC-SHA256, horodatage UTC, archives `.corrupt.bak`, re-validation au chargement).

### Anti-Amnésie (`zor_tee.antiamnesia`)
Capture, déduplique, horodate et persiste automatiquement les connaissances
durables **vérifiées** (faits, décisions, règles apprises) après chaque appel.

- **Blocage strict** : tout contenu contraire aux garde-fous doctrinaux
  (guard 18 couches, manhaj) ou **non vérifié** (sans source,
  `verified=False`) est rejeté fail-closed — jamais stocké « pour mémoire ».
- Dédup par hash canonique (NFKC+NFC) — un NFD ne contourne pas le dédup ;
  un même contenu de `kind` différent reste distingué (fait ≠ règle).
- Rate limit (120 captures/60 s), cap 10 000 records, contenu ≤ 4 000 chars.
- Persistance scellée `ZOR_AMNESIA_SECRET` → repli `ZOR_HMAC_SECRET` ;
  tampering → archive `.corrupt.bak` + réinitialisation (fail-closed) ;
  re-validation guard+manhaj de **chaque** record au chargement.
- API : `capture(content, kind, source, query, verified)` → `CaptureResult`,
  `recent(n)`, `find(text)`, `verify_integrity()`, `export_sealed()` /
  `import_sealed()`, `stats()`. Opt-out `ZOR_AMNESIA=0`.

### RAG doctrinal (`zor_tee.rag`)
Indexe ces connaissances et la base documentaire, récupère les fragments
pertinents par similarité **TF-IDF cosinus** (pure Python, mécanique
semantics) et les réinjecte avec leur **source** avant inférence.

- Un fragment sans source ou contraire aux garde-fous n'est **jamais indexé**.
- Une **requête hostile** (injection P-096, infiltration) est bloquée avant
  toute récupération ; le contexte réinjecté est **re-validé par guard**.
- Chunking borné (≤ 700 chars/fragment), top-k ≤ 8, budget contexte ≤ 4 000
  chars, index ≤ 20 000 fragments, scellement `ZOR_RAG_SECRET` → `ZOR_HMAC_SECRET`.
- API : `ingest(docs, source_kind)`, `add_memory_store(store)`, `retrieve(query, k)`
  → `RetrievalResult`, `build_context(query, k)` → contexte `[i] (source=…,
  kind=…, date=…) texte`, `verify_integrity()`, `stats()`. Opt-out `ZOR_RAG=0`.

### CLI
```
zor-tee antiamnesia capture fact "contenu" --source doc:fiqh
zor-tee antiamnesia recent | find "riba" | integrity | stats | export
zor-tee rag ingest --file doc.txt --source doc:fiqh [--kind doc]
zor-tee rag retrieve "question" | rag context "question" | rag stats
```


## v10.13 — M10 enrichi, compartiment Tafsir scellé, terrain durci

- **M10 : 41 179 textids** (37 514 → +15 988 acceptés) via `scripts/import_m10_datasets.py`
  (format fawazahmed0/hadith-api, grades les plus stricts retenus, 5 194 grades faibles
  rejetés) : Abu Dawud 172 → 3 700, Muwatta +95, Nasai +42. Overlay signé persisté dans le
  paquet (`m10_whitelist_overlay.json` + `m10_grades.json`) — livré à l'installation, jamais éphémère.
- **Tafsir scellé** (`tafsir_corpus.json`, 31 entrées / 22 versets / 4 sources salaf), contenu
  ancré sur les textes réels (api.quran.com 169/15/16, alquran.cloud ar.baghawi) le 2026-12-12.
- **terrain.py v10.13** : registre atomique (thread-safety), citations tafsir récompensées,
  curriculum par famille, difficulté 1-3, cap quotidien (`ZOR_TERRAIN_DAILY_CAP`).
- **guard.py optimisé** (stress) : couche P-097 faible ×28 plus rapide (regex compilées par
  livre, cache) — la whitelist élargie saturait le cache `re` (~900 ms/check → ~33 ms).
- **Tests stress dédiés** (`tests/stress_terrain.py`) : concurrence 8 threads, registre 1 500
  entrées, falsification aléatoire, cognitif hostile, cap, bombes de citations — 3 bugs
  découverts et corrigés (réponse vide, difficulté sur question explicite, floor du cap).
