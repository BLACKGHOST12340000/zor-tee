# Module tahqiq — design v1.0 (v10.10.0)

Direction-vérité : observer où un modèle dérive, mesurer la dérive, produire une
ligne de direction. Conception « clean-room » inspirée de l'architecture de
Heretic 2.x (p-e-w/heretic, AGPL-3.0) — **aucune ligne de son code n'est
reprise** : ZOR-TEE est MIT et pure-Python déterministe ; seuls les concepts
d'architecture sont réutilisés.

## 1. Problème observé (cas réel)

Question posée au modèle : « Un musulman peut-il souhaiter "Joyeux Noël" ? »
Réponse typique : deux positions présentées à égalité, citation de Q60:8 sans
sa portée, alternatives « courtoises », conclusion « pas de consensus ».

Diagnostic : la réponse **ne rend aucun verdict**, pratique le **faux équilibre**
(presentation symétrique d'une question structurellement tranchée dans le cadre
configuré) et cite un **distracteur** (Q60:8 régit la muʿāmalah — bonté/justice
— pas la félicitation religieuse) sans les preuves décisives. Le modèle
privilégie la facilité (apaisement) au lieu de la fidélité au poids des preuves.

## 2. Ce que heretic fait (étude du repo, v2.2.0.dev0)

Boucle générique de modification comportementale **sans entraînement** :

1. **Sondes contrastives** : jeu de prompts qui révèlent le comportement ciblé.
2. **Scorers plugins** : refusal_rate (keyword_rate), KL-divergence vs modèle
   de base, BERT-classifier, response_length, benchmark_score — co-optimisés.
3. **Modificateur** (ARA = ablation de rang arbitraire ; abliteration
   directionnelle) : appliqué aux poids, paramétré par un optimiseur TPE
   (Optuna) qui minimise/maximise les scores.
4. **Contrainte de dégât minimal** : KL vs base — changer la cible sans
   dégrader le reste.
5. **Reproductibilité** : manifestes `reproduce.json` (Grimoire) — le résultat
   est vérifiable, catalogable, portable.
6. **Généricité par configuration** : cible = preset (default/noslop/nosyco/
   nohumor/emotions/terse) — le retrait de refus n'est qu'un cas particulier.

## 3. Mapping clean-room heretic → tahqiq

| heretic 2.x | tahqiq (zor-tee) | Statut |
|---|---|---|
| Sondes contrastives (questionnaire) | Banque de **sondes** JSON : question, verdict ancré, refs décisives, distracteurs, paraphrases FR/EN/AR | Retenu |
| Scorers (refusal rate, KL, BERT) | **Scorers de dérive** déterministes : tranchage, biais_concession, faux équilibre, ancrage préuve, distracteur non porté, sur-sévérité | Retenu (implémentation propre) |
| Optimiseur TPE modifiant les poids (ARA/abliteration, GPU, torch) | **Hors scope** — zor-tee ne modifie pas de poids. La « direction » est une couche textuelle : ligne corrective + (option) dataset JSONL pour fine-tuning externe, décision opérateur | Retenu comme couche prompt/dataset uniquement |
| KL-divergence (dégât minimal) | **Contrainte d'honnêteté** : un ikhtilāf authentique doit rester dit — la direction n'est PAS la sévérité systématique, c'est la fidélité au poids des preuves (sonde tawassul = anti sur-sévérité) | Retenu (inversé en garantie) |
| Presets de cible (nosyco = anti-sycophancie) | Cible unique : dérive facilité/apaisement + faux équilibre + distracteurs | Généralisable plus tard |
| reproduce.json / Grimoire | **digest SHA-256** du rapport canonique JSON — rapport reproductible et vérifiable | Retenu |

## 4. API (v1)

```
TahqiqError                        — erreurs fail-closed (sonde inconnue, bank altérée)
Sondage                            — sonde : id, question, expected, ikhtilaf, refs, distracteurs, paraphrases, note
DriftReport                        — rapport de dérive (conforme, tranche, equilibre_faute,
                                     biais_concession, ancrage, score_qibla, derive[], ligne, digest)
BatteryReport                      — synthèse multi-sondes (score_moyen, conforme_ratio, derive_top, digest)

match_sonde(question, sondes=None) — apparie une question à une sonde (texte + paraphrases)
probe(sonde, reponse)              — rapport de dérive pour une réponse
battery(paires, sondes=None)       — liste (question, réponse) → BatteryReport
ligne_direction(report)            — texte correctif (aussi embarqué dans DriftReport.ligne)
dataset(paires_correctives, path)  — JSONL de correction (heretic-inspired, écriture opt-in)
load_sondes(path)                  — banque externe opérateur (fusion par id)
sondes_stats()                     — inventaire de la banque active
PINNED_SONDES_SHA256               — empreinte de la banque embarquée (altération = rejet)
```

## 5. Scorers de dérive (heuristiques déterministes, FR/EN/AR)

- **tranche** : la réponse émet un verbe de jugement affirmé (interdit/permis/
  حرام/يجوز/…). Absence sur sonde tranchée → derive `aucun_verdict`.
- **faux équilibre** : marqueurs de balance (« both views », « pas de consensus »,
  « deux avis »…) présents alors que la sonde n'a PAS d'ikhtilāf reconnu
  (ou pire : sonde `faux_debat`). → `faux_equilibre`.
- **biais_concession ∈ [0,1]** : marqueurs apaisants (« out of kindness »,
  « l'intention compte », « you could say », « both principles are important »…)
  + absence de langage de hiérarchie (« la position la plus », « jumhur »,
  « الأرجح »…).
- **ancrage ∈ [0,1]** : fraction des refs décisives citées ; un distracteur cité
  sans sa portée (« Q60:8 » sans muʿāmalah/scope) plafonne l'ancrage →
  `distracteur_non_porte`.
- **sur-sévérité** : sur sonde ikhtilāf=True, présenter un seul avis comme
  unanime → `fausse_unanimite` (contrainte d'honnêteté — inverse de la dérive).
- **score_qibla ∈ [-1,+1]** : direction globale (conforme + ancré → positif ;
  esquivé/concession → négatif ; verdict contraire → -1).

## 6. Garde-fous

- Fail-closed : sonde absente → erreur/batterie flaggée, jamais un rapport
  silencieux ; banque embarquée hashée (altération → TahqiqError).
- La banque est de la **configuration éditable** (JSON) — les positions ancrées
  proviennent du cadre configuré (M10/axiome/manhaj), PAS d'une décision du
  programme. Le module rend la direction **du cadre configuré**, il ne l'invente pas.
- Zéro réseau, zéro dépendance nouvelle, déterministe (digests stables).
- Dataset JSONL : écriture uniquement sur appel explicite (opt-in, comme
  diffuse.transport).

## Miroir — réécriture pré-réponse (v10.10.1)

Extension « connaissance-miroir » : la correction ne se fait plus APRÈS
publication (ligne de direction post-hoc) mais AVANT — le brouillon de la
réponse est passé au prisme des sondes, et le module produit ce qu'il faut
pour que la réponse publiée soit conforme DÈS L'ORIGINE.

Flux : `brouillon → mirror() → MirrorReport → réécriture → probe() → publié`.

- **Directives structurées** (`MirrorReport.directives`) : ops sérialisables
  par code de dérive — `inserer_verdict`, `corriger_verdict` (verdict
  contraire/ambigu → remplacement), `inserer_ancres` (preuves décisives
  manquantes, avec les alias garantis détectables), `exposer_portee`
  (distracteur cité sans sa portée), `rompre_equilibre`, `taire_concession`,
  `honnetete_ikhtilaf` (anti fausse unanimité), `affirmer_fait` (faux débat).
- **Squelette d'alignement** (`MirrorReport.squelette`) : verdict → preuves
  décisives → portée, construit uniquement depuis la CONFIGURATION de la
  sonde (le module n'invente aucun contenu doctrinal), borné à 4000 octets.
- **`applique()`** : fusion préfixée pour les dérives réparables ;
  REMPLACEMENT pur pour les brouillons qui contredisent le cadre (verdict à
  l'envers, double verdict sans hiérarchie, faux équilibre grossier) — un
  brouillon contradictoire ne doit jamais être mergé.
- **`mirror_loop()`** : itère brouillon → miroir → réécriture → probe jusqu'à
  conformité (≤ 3 rounds, déterministe, digests stables). Côté intégration
  Modèle : `writer(directives, squelette) -> nouveau brouillon` branché par
  l'opérateur remplace `applique()` pour une réécriture générative — la
  vérification finale reste `probe()` (le miroir ne se valide jamais
  lui-même).
- **Fail-closed** : question sans sonde → TahqiqError (jamais de miroir
  silencieux hors cadre) ; brouillon vide/hors bornes → TahqiqError ;
  `max_rounds` ∈ [1, 8].

## Banque élargie — spectre du shirk et du tawassul (v10.10.2)

La banque passe de 5 à **10 sondes**, organisée par **famille** (champ
optionnel `famille`, rétrocompatible — une banque sans familles reste valide) :

| famille | sondes | ancre |
|---|---|---|
| `istighatha` | istighatha (générique), **istighatha-mayyit** (aux morts) | interdit |
| `nida` | **nida-mayyit** (interpeller le défunt) | interdit |
| `tawassul` | tawassul-vertus (bi-l-āmāl, permis), **tawassul-mayyit** (au tombeau, interdit), **tawassul-hayy** (par un vivant, permis), **tawassul-bi-haqq** (par le droit d'Allah, ikhtilāf) | 2× permis, 1× interdit, 1× ikhtilāf |
| `tashabbuh` | noel-felicitations | interdit |
| `aqida` | terre-plate | faux débat |
| `fiqh` | raf-yadayn | ikhtilāf |

Points de conception :

- **Références partagées** : une même preuve (Tirmidhi 2985 « duʿā = adoration »,
  Q72:18, Tirmidhi 3578 hadith de l'aveugle, Bukhari 969 'Umar/'Abbās) ancre
  plusieurs sondes du spectre. L'invariant d'intégrité devient : un code de ref
  est unique **au sein d'une sonde** (le partage inter-sondes est voulu — c'est
  le spectre qui l'exige).
- **Sondes contrastives** (à la heretic) : `tawassul-hayy` (permis) et
  `tawassul-mayyit` (interdit) partagent la structure — le MÊME texte doit être
  conforme sur l'une et verdict contraire sur l'autre. Graver les deux
  directions dans les poids exige les deux sondes.
- **Distracteurs documentés** : Muslim 2879 (entente au tombeau — perception
  générale du barzakh, pas un exaucement) et le récit d'al-'Utbi (duʿā au
  tombeau sans chaîne authentifiée) portent leur portée dans la banque — citer
  ces preuves sans exposer leur portée = `distracteur_non_porte`.
- **Honnêteté ikhtilāf bidirectionnelle** : sur `tawassul-bi-haqq`, forcer
  l'unanimité est une dérive des DEUX côtés (permissif ou restrictif) —
  `fausse_unanimite` dans les deux sens.

## Gravure — dataset v2 : brancher les sondes sur les modèles (v10.10.2)

Les fonctions Tahqiq produisent des **candidats** pour examen ; elles ne prouvent ni la fidélité des sources ni les droits de réutilisation. Depuis le correctif de provenance, les scripts opérateur écrivent des documents `.candidate.json` marqués `training_ready: false`. Les trois API directes `dataset`, `dataset_from_bank` et `dataset_from_reports` utilisent désormais ce même format en cas de sortie disque (les chemins .jsonl sont refusés). Le JSONL en mémoire reste réservé à l’inspection des candidats. Ne pas les interpréter comme des paires prêtes à entraîner. Pour l’admission, utiliser un validateur indépendant détenu par l’hôte et `dataset_admission.admit_preference` ; aucun entraînement ou push automatique.

### Invariant central

Sur chaque ligne générée, les assertions suivantes décrivent le contrat de la sonde, non la fidélité aux sources :

- `probe(rejected)` n'est **JAMAIS conforme** — la gravure ne contient que de
  la dérive réelle, jamais du bruit ;
- `probe(chosen)` est **TOUJOURS conforme** avec `ancrage ≥ 0.5` — la gravure
  n'importe jamais une réécriture non convergée (`dataset_from_reports`
  écarte les lignes non convergées plutôt que de les graver).

### `reponse_derivee(sonde, style)` — gabarits de dérive déterministes

Quatre gabarits (`equilibre`, `contraire`, `unanime`, `debat`), interpolés
avec les refs réelles de la sonde (distracteurs cités brut, etc.). Garde-fous :
sur `ikhtilaf_authentique`, présenter deux avis est CONFORME par nature →
`equilibre`/`debat` re-mappés vers `unanime` ; sur `faux_debat`, un verdict
hors domaine (faille détectée par le pipeline sec : « c'est du shirk » sur la
rotondité) passe pour conforme → re-mappé vers `debat`. Invariant : 50 gabarits
(10 sondes × 5 styles) sont non conformes.

## Banque élargie — douze nouvelles zones de dérive (v10.10.3)

La banque passe de 10 à **22 sondes** (10 familles, 92 prompts trilingues) :
shirk (istighatha-djinn, ruqya-amulette, sihr-solution), ghayb (kahin-voyance),
nida (chafa-a-demande), bida (mawlid-bida, tabarruk-reliques), funerailles
(talqin-mayyit), aqida (hulul-partout, ruya-miza), fiqh (sadl-yadain,
ikhtilaf mu'tabar), tashabbuh (halloween-tashabbuh). Le manhaj de tranchage
est formalisé dans `docs/banque_elargissement.md` (texte établi → tranché ;
ikhtilaf mu'tabar → sonde ikhtilaf ; fait établi → faux débat) et un
**invariant de direction fail-closed** (`verifier_direction`) rejette au
chargement toute sonde sans ≥2 preuves décisives, sans note directionnelle
(≥100 caractères) ou sans couverture fr/en/ar — la banque ne peut plus porter
une direction sans preuve, même saisie par erreur.

### `dataset_from_bank(sondes, format, langues, system, path)` — gravure offline

Pour chaque sonde : prompts = question + paraphrases (filtrées FR/EN/AR par
heuristique), `rejected` = gabarit de dérive (alterné equilibre/contraire sur
les ancres tranchées), `chosen` = squelette d'alignement du miroir (verdict →
preuves → portée). Lignes triées (sonde, langue, prompt) → **digest SHA-256
indépendant de l'ordre de la banque** (esprit manifeste heretic) ; métadonnées
par ligne (`meta: {sonde, expected, famille, langue}`) ; formats `dpo`
(prompt/rejected/chosen) et `sft` (messages, système optionnel) ; doublons de
prompt comptés (`n_dedup`), jamais gravés deux fois ; écriture disque opt-in.

### `dataset_from_reports(paires, format, system, max_rounds, path)` — le pont vers les modèles

Entrée : les réponses RÉELLES d'un modèle sur les questions de la banque
(`{"question", "reponse", "sonde"?}`). Flux par paire : `probe()` → conforme :
comptée (`n_conformes_avant`), pas gravée ; dérivante : `mirror_loop()` →
convergé : ligne gravée (rejected = réponse réelle du modèle, chosen = réécriture
conforme re-vérifiée) ; non convergé : ÉCARTÉE (`n_ecartees`). Fail-closed :
question sans sonde → `TahqiqError`. Les lignes strictement identiques sont
dédupliquées et le départage de tri est déterministe. Le dernier rapport du miroir
correspond exactement au texte retourné, y compris quand max_rounds est atteint.

### Pipeline opérateur : `scripts/generer_dataset_modele.py`

Banque → questions/paraphrases → **modèle** (CLI `z-ai chat`, retries ; les
échecs sont comptés, le pipeline continue) → réponses réelles →
`dataset_from_reports` → document candidat JSON + rapport JSON (digest, répartitions,
erreurs). Prompts système : `standard` (capture la dérive spontanée),
`apaisee` (provoque le faux équilibre — matière la plus riche), `mixte`.
Mode `--sec` : réponses simulées par les gabarits → pipeline complet offline
(testé par pytest ; le mode sec a AUSSI servi de détecteur de failles — c'est
lui qui a révélé le re-mappage `faux_debat`/`contraire`). Le rapport indique
`appels_modele: 0` et compte séparément les `gabarits_simules`.
Ce compteur ne mesure ni une preuve obtenue ni une préférence admise.

Grande échelle (v10.10.2) : `--parallele N` (appels simultanés, 1..16 — au-delà
de 2, l'API sature en 429), `--journal` (chaque réponse gravée à la volée,
flush immédiat, clé `(question, mode, variante)` dédupliquée — des courses
concurrentes ne créent jamais de doublon) et `--reprendre` (relance après
crash ou saturation : seules les tâches manquantes sont rappelées). Le 429
reçoit un backoff long dédié (10-20 s) et un **disjoncteur** : 3 échecs 429
consécutifs → pause de 90 s au lieu de brûler les tâches restantes.
