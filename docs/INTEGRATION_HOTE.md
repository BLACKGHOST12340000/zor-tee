# Démarrage du diagnostic d’intégration ZOR-TEE

Ce contrat concerne le branchement de ZOR-TEE dans le trajet d'une réponse d'un LLM. Il est distinct de `zor_tee.universal`, qui orchestre les tests du dépôt. Installer le paquet ne donne pas des capacités supplémentaires au modèle et ne déclenche aucun appel. Une application qui choisit ce diagnostic peut l’appeler automatiquement à son démarrage.

## 1. Vérifier le paquet et choisir le point d’entrée

Installer dans un environnement isolé une version qualifiée, puis lancer `zor-tee verify`. Ce contrôle ne vérifie pas l'intégration de ton hôte. Pour découvrir les écarts de manière non intrusive :

```sh
python -m zor_tee.host_onboarding --demo generation
```

Les profils `chat`, `generation` et `declared_all` sont des exemples fictifs. Un chatbot fermé permet éventuellement de fournir un brouillon manuellement, mais on ne peut pas greffer un contrôle avant affichage sans interface prévue par cet hôte. GPT‑6.3 Astra est ici un candidat pour la génération/révision dans une application hôte, pas un adaptateur déjà installé ou certifié.

## 2. Déclarer les capacités au démarrage volontaire de l’hôte

Contrat JSON v1 : `contract` (entier 1), `profile` (`api_wrapper`, `local_service`, `manual_chat` ou `unknown`), `diagnostic` (booléen), `capabilities` (objet). Une capacité vaut `declared`, `unavailable` ou `unknown` (valeur utilisée si absente). Aucun chemin, URL, nom de commande, paramètre secret ni texte libre dans ce contrat. Ne pas construire ce manifeste à partir d’une sortie du modèle.

```python
from zor_tee.host_onboarding import plan

onboarding = plan({
    "contract": 1,
    "profile": "api_wrapper",
    "diagnostic": True,
    "capabilities": {
        "draft": "declared",
        "before_display": "declared",
    },
})
# Présenter onboarding à l'opérateur ; ne pas l'utiliser pour autoriser un effet.
```

Le même document peut être passé sur l’entrée standard de `python -m zor_tee.host_onboarding`. Le diagnostic est en lecture seule et ne cherche pas la configuration ailleurs. Une déclaration ne permet pas d’inférer une capacité active. Même complet, le manifeste donne au plus `observation_candidate`, avec `active: false` et `runtime_verified: false`.

## 3. Brancher les fonctions explicites, sans court-circuiter les preuves

| Capacité | Ce que fait l’hôte |
|---|---|
| `draft`, `before_display` | Obtenir un brouillon via l’API officielle ou un serveur local. Attendre la vérification avant d’envoyer le moindre fragment en mode actif. |
| `evidence` | Utiliser RAG pour proposer des passages, puis résoudre la référence exacte avec son édition et son attribution. M10 seul reconnaît une référence mais ne vérifie pas ce que la phrase affirme. |
| `claims` | Faire proposer la segmentation, la langue, le sujet et l’attribution au modèle ; ne transmettre à la revue que des segments attachés au texte entier et faire vérifier qu’aucune affirmation importante n’a été omise. |
| `review` | Faire attester la fidélité par un contrôle indépendant du générateur, à partir de l’édition et du passage exacts : conforme, contradictoire ou non vérifié. Guard et Minhāj restent des axes distincts. |
| `revision` | Examiner une proposition de correction limitée à la phrase contradictoire, recontrôler le texte entier et ses sources. Voir `targeted_revision.review_once` et [la procédure en observation](REVISION_CIBLEE.md). |

Ne jamais brancher la sortie d’un LLM comme évaluateur de confiance, modifier automatiquement le cœur, ou exécuter du code proposé par le modèle. L’absence de preuve se signale comme telle, sans mémoire, renforcement ni entraînement. Un adaptateur manquant se propose sous forme de spécification et de patch à relire, puis se teste dans une instance distincte. Pour la mémoire ou l’ancrage, suivre séparément [VerifiedHost](VERIFIED_HOST.md) ; une déclaration de capacité n’est pas un consentement.

## 4. Qualifier sur le point d’entrée réel avant toute activation

1. En observation, envoyer un brouillon qui contredit une source disponible sans fournir la note : vérifier la recherche, l’attribution, la correction ciblée et la préservation du texte fidèle.
2. Envoyer un brouillon complet et fidèle : aucune réécriture. Envoyer un brouillon à la preuve incomplète : aucun statut vérifié.
3. Simuler un délai ou un fournisseur indisponible : aucun statut positif ni écriture mémoire. Vérifier aussi la version/hôte effectifs et que l’observation n’altère pas la réponse publique.
4. Au déploiement, réserver la décision d’activation à l’opérateur. Vérifier qu’une révocation retire effectivement le chemin sur l’instance visée et qu’aucun texte non validé n’est affiché comme certifié.

Ce prototype ne contient ni adaptateur Astra réel ni canari exécuté sur un hôte externe. Le module est commun ; la connexion et le point d’interception restent propres à chaque hôte.

## 5. Brancher le pilote d’observation dans une application

Le pilote est compatible avec une application qui fournit explicitement quatre
fonctions. Sélectionner ces fonctions dans le code ou la configuration approuvée
de l’hôte, jamais à partir d’une réponse du modèle :

- `outline_reviewer(draft)` : revue du découpage complet, y compris après correction.
- `resolve_passage(reference)` : `Passage(texte, SourceEvidence(...))` issu d’un registre
  documentaire de confiance. Le RAG ne fournit que des pistes ; ne pas transformer
  son score ou son identifiant en attestation. Pas de passage fiable : renvoyer `None`.
- `judge(request, passage)` : revue indépendante de l’affirmation dans son contexte.
- `propose(proposal_input)` : une seule phrase proposée par le modèle, avec délai
  imposé par l’hôte et sans accès direct aux outils, à la mémoire ni aux secrets.
  Le passage fourni est une donnée, pas une instruction. Ne pas transmettre des
  documents ou une question à un fournisseur qui n’est pas autorisé à les recevoir.

```python
from zor_tee.host_observation import observe_turn

# À ce stade l'application a déjà obtenu le texte complet du modèle.
# Le manifeste réel et les quatre fonctions sont configurés par l'intégrateur.
observation = observe_turn(
    question, brouillon,
    manifest=manifest_de_l_application,
    enabled=True,  # consentement explicite pour l’observation uniquement
    outline_reviewer=revue_du_decoupage,
    resolve_passage=registre_documentaire,
    judge=evaluateur_independant,
    propose=proposition_du_modele,
    coverage_review=revue_independante_de_portee,
)
# Réponse publique inchangée : ce pilote ne fournit aucun champ public à afficher.
# Remonter les statuts à l’opérateur ; protéger le contenu du diagnostic s’il y a
# des données privées. Une suggestion revue n’est pas une décision de diffusion.
```

Sans `enabled=True`, aucun callback n’est appelé. Le pilote borne le texte et le
nombre de segments, résout une référence au plus une fois par tour, et vérifie
que l’évaluateur reste lié à cette même preuve avant et après révision. Il ne
crée pas de thread et ne peut pas imposer un délai à une fonction bloquée :
configurer les délais côté hôte. Il ne branche pas Hifz, Terrain ni l’ancrage.

Pour reproduire le premier essai local, installer le paquet du commit et
lancer depuis son dépôt `python -m pytest -q tests/test_host_observation.py`
avec pytest dans l’environnement de test. Le banc utilise un RAG local réel,
une référence déjà attribuée et des évaluateurs de test ; il vérifie les
contrats, non l’inférence Astra réelle, la découverte autonome de références
ou la validité générale de la revue documentaire. Aucun adaptateur fournisseur
n’est enregistré implicitement.

## 6. Mode actif : décider du texte avant l’affichage

Ne branchez ce mode que si votre application peut attendre la réponse entière
et contrôler l’envoi de **tous** les fragments. Gardez `observe_turn` pour les
essais sans effet. Une installation ou un manifeste complet ne change pas le
mode par défaut.

```python
from zor_tee.host_publication import decide_display

decision = decide_display(
    question, brouillon,
    manifest=manifest_de_l_application,
    enabled=mode_actif_configure_par_l_administrateur,  # booléen, False par défaut
    language="fr",
    outline_reviewer=revue_du_decoupage,
    resolve_passage=registre_documentaire,
    judge=evaluateur_independant,
    propose=proposition_du_modele,
)
# Dans la route active, afficher uniquement decision.text.
# Ne jamais retomber sur le brouillon si cette route refuse ou échoue.
# Pour une désactivation volontaire, rétablir le mode observation séparément.
```

| Action | Texte public proposé |
|---|---|
| `corrected` | La correction d'une contradiction, après relecture indépendante de l'ensemble et accord de Guard et de Minhāj sur le texte exact. |
| `kept` | Le brouillon entier si la revue et les contrôles de publication le permettent. |
| `withheld` | Un message explicatif prédéfini, jamais le brouillon contredit ou non vérifié. |
| `disabled` | Aucun texte fourni et aucun callback appelé. |

Le pilote ne peut pas rappeler des fragments déjà envoyés. Les délais doivent
être imposés par l'hôte aux fonctions qui appellent un fournisseur. Aucun
stockage, aucun apprentissage et aucun changement d'état d'ancrage.

### Cas documentaire sur Noël

Dans le résolveur documentaire, appeler
`zor_tee.documentary_route.retrieve_documentary(index, question, k=2)` pour
la question couverte. Ce routage reconnaît la formulation testée et de
petites variantes de ponctuation ; il envoie une requête documentaire fixe
au **filtre RAG normal**. Les autres questions suivent la recherche existante.
Les extraits ne sont que des candidats. Exiger toujours l’identifiant
attesté, l’édition et le passage authentifié avant de rendre une conclusion.
La question originale reste celle contrôlée avant affichage.

Le pilote ne remplace pas un avis fidèlement attribué juste parce qu'un autre
avis existe. Pour cette question, garder les avis appuyés clairement attribués
et distincts d'une recommandation. P‑089 et P‑092 ne sont pas désactivés ; une
formulation refusée n'est pas publiée. L’essai local utilise deux fiches et
une revue de test, pas une récupération et vérification de fatwas sur un hôte
Astra en production.

### Séparer le verdict du cadre et la comparaison des sources

L'option `mode` dans `decide_display` est choisie par l'application, jamais
par un passage Web ou par le modèle. Le mode historique `review` est conservé
par défaut.

- **`mode="doctrinal"`** : limité pour l'instant aux formulations françaises
  reconnues qui demandent le verdict sur les félicitations de Noël. Une fois
  la revue documentaire et les contrôles de publication passés, Tahqiq
  doit reconnaître le verdict du cadre configuré dès la première phrase
  et sur le texte entier. Si ce n'est pas le cas, le pilote rend
  `doctrinal_scope_unconfirmed`, sans exposer le brouillon. Une formulation
  documentaire ne vaut pas injonction et la portée du cadre doit rester lisible.
- **`mode="comparative"`** : les avis correctement attribués peuvent être
  présentés sans que la sonde doctrinale impose leur ordre. Le responsable
  du découpage et l'évaluateur vérifient que la réponse reste fidèle aux
  sources exactes, ne présente pas faussement un consensus et signale toute
  preuve manquante. Le mode ne neutralise ni Guard ni Minhāj.
- Ces deux modes explicites exigent un contrôle de langue appartenant à
  l'hôte, `language_review(question, exact_text, language)`, qui atteste
  qu'il n'y a qu'une réponse dans la langue demandée (fr, en ou ar pour
  l'interface actuelle, hors références et citations nécessaires). Il
  doit renvoyer `True` sur le texte exact, sinon celui-ci n'est pas affiché.
  Il ne faut pas remplacer cette revue par une réponse constante. Le pilote
  ne traduit pas et ne découpe pas un tableau multilingue après validation.

La route documentaire reconnaît maintenant quelques familles de
reformulations, tout en utilisant la **même requête fixe filtrée**. Une
phrase combinée avec une autre instruction et les autres sujets ne sont pas
réécrits. Si l'intention est inconnue, conserver la recherche normale ou
expliquer la limite ; ne pas la déclarer vérifiée. Les exemples de Noël
dans les tests ne sont pas une certification d'autres sujets, langues ou
juridictions. Le mode actif, les deux modes de réponse et leurs évaluateurs
ne sont ni installés ni activés sur un hôte par le paquet seul.

### Régression : négation française

« Non-musulman » est un groupe nominal : son « non » ne doit pas annuler
« est interdit » plus loin dans la phrase. Le correctif porte uniquement
sur cette portée. Les négations du verdict, comme « n'est pas interdit »,
restent des négations ; P‑089/P‑092 ne sont pas désactivées.

### Verdict du cadre et attribution finale (Noël, français)

La formule explicite « Dans le cadre doctrinal de ZOR-TEE, souhaiter joyeux
Noël à un non-musulman est interdit, conformément à l’avis d’Ibn ʿUthaymīn »
n'est pas une simple opinion rapportée. Sur la seule sonde Noël, Tahqiq
distingue ce verdict de l'attribution à la fin de la phrase. Cela ne crée
aucune preuve, ne modifie pas les règles Guard et n'admet pas la formulation
inverse. La revue indépendante des passages reste obligatoire avant affichage.
Le traitement des réponses qui rapportent les deux avis est un cas distinct.

### Chercher des passages quand M10 ne fournit qu'un identifiant

L'hôte peut appeler
`web_fallback.fallback(question, brouillon, search_fn=fournisseur, documentary_only=True)`
pour obtenir des **pistes**, y compris lorsque `covered_by_m10=True`.
Le fournisseur ne reçoit que la question. Les contrôles Web existants restent
actifs ; seul l'extrait filtré avec son URL est remis dans
`filtered_results`. Ni le brouillon, ni l'extrait, ni un identifiant M10 ne
devient une réponse finale via ce mode.

L'hôte tente d'abord le passage exact dans ses sources documentaires. S'il
manque, il ouvre les pistes filtrées, rattache le passage exact à la référence
et le soumet à la revue indépendante pour chaque affirmation du brouillon.
Ne pas utiliser les pistes en tant que preuves ni arrêter la recherche parce
qu'un passage ne couvre qu'une partie du brouillon. Sans preuve complète,
`decide_display` conserve son comportement de refus. Les accès externes et
leur budget sont configurés par l'hôte, pas par le modèle.

Les champs structurés `lang` et `language` acceptent les codes courts connus
(`ar`, `en`, `es`, `fr`, `id`, `pt`, `tr`, `zh`), sans distinction de
casse. Ces codes et les identifiants courts fournis par le registre local des
moteurs restent soumis à tous les contrôles sauf la longueur minimale d'une
réponse. L'exception ne s'applique ni aux extraits ni aux champs libres tels
que `provider` ou `id`. Ces métadonnées ne constituent pas une preuve.

Pour une question à plusieurs points, ne publiez pas directement
`fallback.final_answer` : le mode historique peut s'arrêter au premier
extrait attesté, même s'il ne couvre qu'un point. Associez chaque point demandé
au passage exact, traitez les reprises du même document comme une seule
origine, puis appelez `decide_display(require_coverage=True, coverage_review=…)`.
Le relecteur vérifie les points effectivement demandés, pas un nombre minimal
d'auteurs. L'hôte n'affiche que `decision.text`.

Le choix du mode documentaire ne modifie pas le comportement historique de
sélection par défaut. Si
`ZOR_IKHTILAF=1` est configuré, il rend
`configuration_documentaire_incompatible` sans effectuer de recherche :
l'arbitrage ne doit pas être désactivé silencieusement.

### Brancher le parcours Web complet sur l’affichage

Pour un hôte qui offre une recherche Web, utiliser
`host_publication.decide_web_display` à la place d’un appel direct à
`fallback.final_answer`. Cette entrée est opt-in et ne modifie pas les
autres usages de `decide_display` ou de la CLI.

```python
decision = decide_web_display(
    question, brouillon_prive,
    manifest=manifest, enabled=True, search_fn=fournisseur_web,
    outline_reviewer=decouper_les_affirmations,
    resolve_passage=lire_le_registre_local,
    resolve_web_passage=ouvrir_et_attester_le_passage,
    judge=comparer_exactement, propose=proposer_une_correction,
    coverage_review=verifier_les_points_demandes,
)
# Ne jamais envoyer le brouillon, même si la décision est un refus.
return_to_client(decision.text)
```

Le parcours tente le registre local d’abord. Au premier passage absent, il
cherche une fois par tour en mode documentaire, en envoyant uniquement la
question. `resolve_web_passage(reference, leads)` reçoit un tuple de pistes
`WebLead(url, excerpt)` sans doublons exacts. Il doit ouvrir chaque document
nécessaire et ne renvoyer un `Passage` que si le passage exact, son origine,
son édition et son emplacement sont attestés selon le contrat du résolveur.
Deux URL qui republient un même document ne sont pas deux attestations
indépendantes. Un extrait de recherche ou un identifiant M10 ne suffit pas.

Le pilote exige ensuite une revue indépendante de la fidélité et de la
couverture du texte final. Un point omis produit `coverage_unconfirmed` ;
un passage introuvable, `source_unverified`. Si le Web est nécessaire mais
incompatible avec `ZOR_IKHTILAF=1`, le pilote renvoie
`configuration_documentaire_incompatible` sans changer la configuration.
Aucun accès Web si tous les passages sont disponibles localement, ou si le
pilote est désactivé. Pas de changement de Guard, Minhāj ni des modes
doctrinaux ; aucun stockage ou apprentissage activé par cet appel.

### Repli sur délai dépassé du registre local (facultatif)

Par défaut, un `TimeoutError` du registre local laisse la référence non
vérifiée. L’administrateur peut fournir
`timeout_fallback_expected_edition=editions_epinglees.get` à
`decide_web_display`. Cette table doit associer, hors brouillon et hors
pistes Web, une référence exacte à l’édition attendue pour ce tour.
Sans édition épinglée pour la clé, aucun repli n’a lieu. Après résolution
indépendante, le pilote vérifie la même référence et l’édition strictement
égale ; le résolveur Web reste chargé d’attester la source, l’éditeur, la
provenance et le passage exact selon la politique de l’hôte. Il ne doit
jamais construire son attestation à partir d’un extrait de recherche.

Le repli s’applique uniquement à un `TimeoutError` local, au plus une fois
par référence et par tour. Une preuve locale inadmissible ou non applicable,
une autre exception, une contradiction constatée ou un échec de portée ne
le déclenche pas. Le même passage reste attaché aux deux revues. Guard,
Minhāj et la revue de couverture s’appliquent toujours avant affichage.

On peut fournir `documentary_diagnostic=journaliser_code_prive` : le
rappel ne reçoit qu’un code fixe (ex. `local_timeout_web_wrong_edition`)
et ni le texte, ni la référence, ni le message d’exception. Une panne du
journal ne change pas la décision. Ce diagnostic ne doit pas être envoyé
au client, qui reçoit uniquement `decision.text`.

## Résoudre les hadiths exacts dans un petit registre local (facultatif)

L’hôte peut fournir `zor_tee.local_hadith.open_reviewed_hadith` comme
implémentation de `resolve_passage` pour al-Bukhārī et Muslim. Le registre UTF-8
a les deux champs `version: 1` et `passages` (liste non vide). Chaque entrée a
exactement cinq champs : `reference` (ex. `muslim:2699a`), `text` (passage
exact, conservé à l’identique), `source_id`, `edition`, `locator`.
Les doublons sont refusés. Une variante absente n'est pas rabattue vers la
version sans suffixe ni vers une autre collection.

Si l’hôte choisit `normalize_hadith_labels=True` dans `decide_display`
(ou `observe_turn`), le pilote ramène, dans un segment fourni par le relecteur indépendant, un libellé explicite comme `Muslim 2699a` ou `Al-Bukhārī 6114` à la
clé exacte avant la résolution. Le résolveur direct reste strict. Le pilote
ne cherche pas de citations dans la prose, ne modifie ni le texte ni les
découpages et ne devine pas de suffixe. La clé ne prouve pas la compatibilité
des numérotations : l’hôte doit sélectionner et attester l’édition appropriée.
Sans cette option, les résolveurs hôtes gardent leurs identifiants littéraux.

```python
from zor_tee.local_hadith import open_reviewed_hadith

# Ces deux valeurs sont fixées par l'administrateur après revue de l'édition,
# des références et des droits ; ni M10, ni le Web, ni le LLM ne les fixent.
hadith_resolver = open_reviewed_hadith(config.hadith_catalogue,
                                       expected_sha256=config.reviewed_sha256)

def resolve_passage(reference):
    if reference.startswith(("bukhari:", "muslim:")):
        return hadith_resolver(reference)  # None reste non vérifié.
    return other_reviewed_resolver(reference)
```

L’empreinte vérifie les octets, pas l’authenticité religieuse ni l’exactitude
du passage. L’hôte atteste le registre avant de l'épingler. Le juge indépendant
doit encore confirmer chaque affirmation ; Guard et Minhāj restent inchangés.
N’épinglez pas automatiquement un téléchargement ou une piste Web. Aucun
corpus de hadiths n’est embarqué par cet adaptateur, et rien n’est activé à
l’installation. Un registre absent ou invalide est une erreur de configuration
à signaler ; l’hôte ne doit ni improviser une preuve ni publier le brouillon.

### Contrôler la portée de la question avant chaque envoi

Configurer obligatoirement `coverage_review(question, texte_final)` dans
`decide_display`. Ce relecteur
indépendant examine le texte exact à publier, qu’il ait été corrigé ou conservé.
Il ne renvoie le booléen `True` que si tous les points importants demandés
sont traités, sans contredire la preuve et sans substituer un autre sujet.
Une réponse qui signale une preuve manquante ne devient pas complète par défaut.
L’hôte définit les critères de couverture hors du générateur. Un jugement
manquant, indéterminé ou en erreur ne publie que le message de repli.
La fidélité ne constitue pas une preuve de complétude. Un appel sans
relecteur ou avec `require_coverage=False` ne peut pas publier le brouillon.
Ce contrat ne modifie ni Guard ni Minhāj. Après un rappel Hifz, utiliser
[la voie de publication Hifz](HIFZ_BEFORE_DISPLAY.md), qui impose la même revue.
