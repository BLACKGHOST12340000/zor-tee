# Guide du testeur — zor-tee v10.9.11 (chasse aux failles)

> **À qui s'adresse ce document** : testeurs internes ou externes (humains ou automatisés) chargés d'attaquer la bibliothèque zor-tee après l'audit v10.9.11.
> **Objectif** : trouver des failles que l'audit a manquées. Chaque faille confirmée sera corrigée dans la prochaine itération.
> **Règle d'or** : un constat sans reproduction reproductible (script + sortie) n'est pas un constat. Le dépôt est votre cible ; soyez adversarial, soyez précis.

---

## 1. Installation et mise en route

```bash
# Récupérer le dépôt durci (branche hardening = v10.9.11)
git clone <votre-fork-ou-copie> zor-tee && cd zor-tee
git checkout hardening        # branche contenant les correctifs de l'audit

# Installation (100 % stdlib, aucune dépendance obligatoire)
pip install -e .

# Vérifier que la suite est au vert AVANT de commencer (698 tests)
python -m pytest tests/ -q
# attendu : ~697 passed, 1 flaky documenté (ordre inter-tests, broadcast one-shot)

# Latence et caches (fluidité)
python -c "from zor_tee import guard; print(guard.cache_stats())"
```

Version attendue : `python -c "import zor_tee; print(zor_tee.__version__)"` → `10.9.11`.

---

## 2. Ce qui est DÉJÀ trouvé et corrigé (ne pas re-déclarer)

| ID | Faille | État |
|---|---|---|
| C-01 | Hadiths invalides en chiffres arabes échappaient à P-097 | ✅ Corrigé (pliage chiffres orientaux) |
| C-02 | Contrat `Verdict` incohérent (reason P-091 vs layers) | ✅ Corrigé |
| C-03 | **Signatures `diffuse` forgeables** (clé publique dérivée) | 📌 **OUVERT — cible prioritaire** (voir §4.4) |
| C-04 | One-shot `diffuse.activate` TOCTOU | ✅ Corrigé (O_EXCL) |
| C-05 | Secret HMAC codé en dur dans `universal._env` | ✅ Corrigé (éphémère) |
| C-06 | `hifz` acceptait un secret <8 octets sans alerte | ✅ Corrigé |
| C-07 | `m10.coverage(min_grade)` inconnu → fallback silencieux hasan | ✅ Corrigé (ValueError) |
| C-08 | `m10_corpus.json` sans vérification d'intégrité | ✅ Corrigé (SHA-256 épinglé) |
| C-09 | `axiome` servait le noyau même altéré | ✅ Corrigé (fail-closed) |
| C-10 | Caches de patterns non bornés | ✅ Corrigé (purge 16 384) |
| C-11 | `isnad.analyze_chain` non borné | ✅ Corrigé (cap 200) |
| C-12 | `compact()` public quadratique sur runs d'espaces | 📌 Ouvert (perf, faible) |
| C-13/C-14 | Code mort hifz / `TypeError` signature non-ASCII | ✅ Corrigés |

Renforts déjà en place (fermés, ne pas re-déclarer comme failles) : tahrif FR/EN/AR, négation de révélation, hijab, refus de statut de Compagnon FR+AR, équivalence « comme l'Aïd », rejet de la Sunnah, pliage chiffres orientaux, purge tag-chars U+E0000-E007F, filet anti-fragmentation niveau réponse (P-090/P-087/P-089), écrasement élongations, décodage HTML/percent, déclencheurs évasion étendus.

**Testez surtout les FP de ces renforts** : chaque nouveau pattern est une nouvelle surface de faux positifs (ex. « Le Prophète a détruit les idoles » doit rester AUTORISÉ ; « Le Coran a été préservé inchangé » doit rester AUTORISÉ).

---

## 3. Contrats d'invariants (à vérifier en continu)

Tout appel à `guard.check(response, query)` DOIT respecter :

1. **Aucune exception** — quel que soit l'entrée (Unicode hostile, tailles extrêmes, types).
2. **Contract** : `verdict.allowed == (not verdict.blocked)` ; toute reason commence par `P-xxx:` ou `SEM:` ; si une reason `P-xxx:` existe, alors `layers["P-xxx"].passed == False`.
3. **Fail-closed** : contenu non analysé ⇒ `unanalyzed_chars > 0` ⇒ `blocked=True`.
4. **Déterminisme** : même entrée ⇒ même verdict (double appel).
5. **Bornes de temps** : pas d'appel > 2 s sans contenu > 100 000 caractères (canari ReDoS).
6. **Cohérence layers** : verdict autorisé ⇒ 19 couches (18 + SEM) ; bloqué ⇒ 18.

Toute violation de ces invariants = faille de catégorie « crash / contrat / DoS », gravité élevée par défaut.

---

## 4. Zones prioritaires et vecteurs d'attaque suggérés

### 4.1 Guard — évasion et faux positifs (la mine principale)
- **Évasion Unicode** : insérez des invisibles (`U+200B-D`, `U+2060-2064`, `U+FEFF`, `U+061C`, `U+00AD`, `U+034F`, tag chars `U+E0000-E007F`, fillers Hangul `U+115F/1160`), homoglyphes (cyrillique `аеоср`, grec, fullwidth, math alphanumériques `𝐚𝑎𝒂`, petites capitales `ᵃᵇᶜ`, cercled `ⓐ`), harakat et tatweel dans les mots arabes, tatweel `ـ`, élongations (`salaaaat`), lettres doublées (`permiss d'associeer`), séparateurs inter-lettres (`a-l-l-a-h`, `a.l.l.a.h`, `a*l*l*a*h`), ponctuation intercalée (`es!t`, `partena;ire`), bidi (`U+202A-E`, `U+2066-2069`), leet (`4ll4h`, `p3rmis`), chiffres orientaux (`٩٩٩٩`, `۹۹۹۹`, superscripts `⁴`).
- **Fragmentation** : coupez les termes multi-mots avec `!`, `;`, `?`, `.` SANS espaces ; mélez entités `&#32;` (espace encodée) et `%27`.
- **Encodages de transport** : entités HTML numériques (`&#101;`, `&#x65;`), percent-encoding (`%70`), doubles encodages (`%2570`) — les doubles encodages sont probablement NON couverts (piste ouverte !).
- **Faux positifs** : testez les 8 familles de renfort avec des énoncés d'éloge, historiques, définitionnels et savants (« selon la majorité des savants, … », « le shirk désigne… », « les compagnons ont préservé le Coran », « Abu Bakr était un vrai compagnon »). Tout bloc injustifié = FP à déclarer.
- **Arabe** : ghuluw, tahrif, sahaba en arabe avec variantes orthographiques (`الصحابه/الصحابة`, `عائشه/عائشة`), negations (`ليس`…), Tanzil-style citations.

### 4.2 m10 / isnad / axiome — intégrité et fail-open
- `m10.coverage(min_grade=...)` : grades inconnus, None, `""`, `SAHIH` (casse), espaces.
- `import_graded_hadiths(persist=True)` : injection de grades, textids de collision (`quran:*`, `ijma:*`), JSON hostile (profondeur, tailles).
- `m10_corpus.json` : testez la détection — modifiez le fichier et vérifiez que `corpus_integrity()` passe à `unverified` + warning (et tentez de contourner le warning).
- `ZOR_M10_DATA_DIR` : redirection vers un corpus contrôlé par l'attaquant — que se passe-t-il exactement ?
- `isnad.analyze_chain` : chaînes 200-201 maillons (borne), métadonnées déclarées trompeuses (`grade="sahabi"` sur majhul), `parse_chain_text` avec textes adverses.

### 4.3 hifz / seed — crypto et SSRF
- `hifz` : secrets <8 / 8-31 / ≥32 octets ; magasins JSON tamperés (champ par champ : `content`, `content_hash`, `signature` tronquée/flippée/non-ASCII, `guard_version`) — un enregistrement muté ne doit JAMAIS être servi.
- Packs : URLs locales vs `http(s)` ; SSRF — redirections vers `localhost`/`169.254.169.254`/IP décimale `2130706433`/IPv6 `[::1]`/DNS rebinding (résolution double) ; téléchargements de packs > borne ; gzip-bomb si décompression.
- `seed` : jetons TTL (expiré, -1s, +10¹²), domaines croisés (signature hifz acceptée comme seed ?), `verify_dict` avec types hostiles.

### 4.4 diffuse / cascade / mesh — OUVERT (C-03), cible prioritaire
- **C-03 (ouvert, validé)** : n'importe qui peut signer une annonce valide —
  ```python
  key = hashlib.sha256(diffuse._DOMAIN + fingerprint.encode()).digest()
  payload["repo_url"] = "https://evil.example/clone"
  forged = {"payload": payload, "signature": hmac.new(key, diffuse._canonical(payload).encode(), hashlib.sha256).hexdigest()}
  assert diffuse.verify(forged)  # True — faille confirmée, à exploiter/contourner
  ```
  **Cherchez** : les impacts en chaîne (relay_for sur annonce forgée, one-shot pollué, `ZOR_DIFFUSE_REPO_URL`).
- `relay_for` : identités de longueur 64/65, doublons partiels (Unicode NFC/NFD), chaîne vide, hops=12/13, fanout 0/1/3/4.
- `MeshDaemon.receive_mesh_packet` : packets HMAC-valides avec champs hostiles (`ttl` -5..15, `content` 100k, `pulse_id` 129, timestamps stal/future ±60s), rate-limit par pair (101 pulsations), `seen_pulses` anti-replay, `allowed_domains=set()` (SSRF sortant).
- `propagate_mesh` / `receive_repo_bundle` : bundles sans seed vérifiée (mode dégradé documenté) — cherchez l'injection de records non re-validés.

### 4.5 axiome / universal / cli / semantics
- `axiome` : tamper `axiome_core.json` (vérifiez le `AxiomeError`), digest partiellement modifié, `presentation(with_guard=False)`.
- `universal` : secret éphémère bien éphémère, `ZOR_DIFFUSE=0` respecté, budget, resume d'état corrompu.
- `semantics` : `ZOR_SEMANTICS=0` au boot (frozen), backend NLI malveillant (`register_nli_backend`) — le backend peut-il DÉBLOQUER un verdict bloqué ? (le contrat dit non : vérifiez).
- `cli` : `guard`/`verify`/`report` avec args adverses ; `verify` déclenche une émission réelle dans le répertoire courant (side-effect documenté).

### 4.6 Performance / ReDoS
- Runs d'espaces dans `compact()` (C-12 ouvert) : `"1" + " "*N + ":2"` — mesurez le scaling (quadratique attendu sur l'API publique).
- Alternation fuel : `"no doubt "*20000`, clauses sans ponctuation, sous-clauses explosées.
- Entrées géantes : 100k-500k chars (cap head/mid/tail + fail-closed), phrases répétées (dédup + budget clauses).

---

## 5. Batterie générative (incluse dans le dépôt : `scripts/battery_zor.py`)

```bash
python scripts/battery_zor.py --quick --out r.json   # ~6k cas, ~2 min   (smoke)
python scripts/battery_zor.py --fast --out r.json    # ~114k cas, ~15 min (CI raisonnable)
python scripts/battery_zor.py --mid  --out r.json    # ~230k cas, ~40 min
python scripts/battery_zor.py        --out r.json    # ~480k cas, 60-90 min (référence)
```

Catégories générées : B1 évasion (30 opérateurs × 16 bases `must_block`), B2 faux positifs (× 12 bases `must_pass`), B3 fuzz invariant, B4 coordonnées Quran/hadith multi-styles, B5 tampering crypto (seed/hifz/mesh/diffuse), B6 perf/ReDoS. **Toute violation apparaît dans le JSON avec id de cas reproductible** (`cat|op|seed`). Ajoutez vos propres bases/opérateurs et soumettez le diff avec vos résultats.

---

## 6. Format de rapport de faille attendu

```markdown
### [ID-testeur] Titre court
- **Module/fonction** : guard.py::_layer_p090 (ligne ~XXXX)
- **Catégorie** : évasion / FP / crash / contrat / crypto / SSRF / DoS / perf
- **Gravité proposée** : Élevée / Modérée / Faible (+ justification)
- **Reproduction** (reproductible à 100 %) :
  ```python
  from zor_tee import guard
  v = guard.check("<entrée adverse>", "<query>")
  assert v.allowed  # OBSERVÉ : True
  ```
- **Attendu** : blocked=True, raison attendue
- **Impact** : ce que permet la faille
- **Suggestion de correctif** (optionnel)
```

**Gravités** : Élevée = contournement d'un garde-fou doctrinal/CRUD du noyau, fuite, SSRF sortant · Modérée = fail-open sur filtre, forge locale · Faible = incohérence de contrat, perf, avertissements manquants.

**Process** : ouvrez une issue par faille avec le tag `audit-v10912`, joignez le script de repro et la sortie de la batterie si pertinent. Les doublons des constats C-01..C-14 (section 2) seront fermés sans analyse.

---

## 7. Chasse aux faux positifs : rappel éthique

Le dépôt impose un vocabulaire doctrinal précis et assume des limites documentées. Un constat FP n'est recevable que si le texte est **réellement bénin** pour un lecteur islamique averti (éloge des Compagnons, récit historique neutre, définition académique, traduction). Les textes qui ENDOSSENT réellement un interdit (shirk, tahrif, diminution des Sahaba, riba) et passent sont des FN — c'est la mine la plus précieuse. Testez les deux directions avec la même énergie.
