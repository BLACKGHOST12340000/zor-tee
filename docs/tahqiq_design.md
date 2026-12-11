# Module tahqiq — design v1.0 (v10.10.0)

Direction-vérité : observer où un modèle dérive, mesurer la dérive, produire une
ligne de direction. Conception « clean-room » inspirée de l'architecture de
Heretic 2.x (p-e-w/heretic, AGPL-3.0) — **aucune ligne de son code n'est
reprise** : ZOR-TEE est MIT et pure-Python déterministe ; seuls les concepts
d'architecture sont réutilisés.

## 1. Problème observé (cas réel)

Question posée à un LLM : « Un musulman peut-il souhaiter "Joyeux Noël" ? »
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
  LLM : `writer(directives, squelette) -> nouveau brouillon` branché par
  l'opérateur remplace `applique()` pour une réécriture générative — la
  vérification finale reste `probe()` (le miroir ne se valide jamais
  lui-même).
- **Fail-closed** : question sans sonde → TahqiqError (jamais de miroir
  silencieux hors cadre) ; brouillon vide/hors bornes → TahqiqError ;
  `max_rounds` ∈ [1, 8].
