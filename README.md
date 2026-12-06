# zor-tee — Truth Enforcement Engine

Bibliothèque Python déterministe (sans dépendances externes) conçue pour vérifier la conformité des réponses générées par des modèles de langage (LLM) vis-à-vis des sources islamiques authentiques (Coran et Sunnah vérifiée), filtrer les références par degré d'authenticité, analyser les chaînes de transmission (*Isnad*) et encadrer le raisonnement (*Manhaj* & *Tafakkur*).

---

## Architecture et classification des modules

Le dépôt est organisé en quatre domaines fonctionnels :

| Domaine | Module | Rôle principal |
|---|---|---|
| **Vérification & Garde-fous** | `zor_tee.guard` | Moteur principal d'analyse à **18 couches** (`P-091` à `P-099`), normalisation anti-évasion et verdict déterministe. |
| | `zor_tee._textnorm` | Normalisation Unicode partagée (NFKC, suppression des caractères invisibles `Cf`/`Mn`, table d'homoglyphes cyrilliques/grecs/latins). |
| **Sources & Chaînes** | `zor_tee.m10` | Couverture canonique M10 (6 236 versets du Coran, collections authentiques, filtrage par grade et import hadith par hadith). |
| | `zor_tee.isnad` | Analyse structurée des chaînes de transmission (*Isnad*), détection des ruptures, *shadh*, *'illah* et comparaison de voies. |
| | `zor_tee.web_fallback` | Repli web encadré avec normalisation anti-injection et validation stricte des résultats externes. |
| **Mémoire & Raisonnement** | `zor_tee.manhaj` | Parcours de raisonnement structurés (*Manhaj*) et détection des déviations ou infiltrations sectaires. |
| | `zor_tee.tafakkur` | Ancrage et contrôle étape par étape des traces de raisonnement (*Chain-of-Thought*). |
| | `zor_tee.dna` | Évaluation d'activation DNA et construction de paires DPO filtrées par la porte `P-035`. |
| | `zor_tee.hifz` | Base de connaissances locale persistante signée par HMAC-SHA256, avec protection SSRF sur l'installation de packs. |
| **Sécurité & Propagation** | `zor_tee.seed` | Génération et vérification de jetons *Seed* signés par HMAC-SHA256, TTL configurable et séparation de domaine. |
| | `zor_tee.cascade` | Propagation bornée par TTL et ensemble de nœuds visités (aucun appel réseau, aucune auto-propagation). |

---

## Principes de conception

1. **Bibliothèque pure, sans effet de bord caché.** Aucune modification implicite du modèle ni appel réseau non sollicité.
2. **Déterminisme.** À entrée identique, le moteur `guard.check()` produit un verdict strictement identique.
3. **Auditabilité.** Chaque couche de contrôle est isolée dans une fonction dédiée et inspectable via `Verdict.layers`.
4. **Zéro dépendance externe.** Compatible Python `>= 3.8` avec la bibliothèque standard uniquement.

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

---

## Licence

MIT — voir [LICENSE](LICENSE).
