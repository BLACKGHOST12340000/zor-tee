# Recherche bibliographique Bekko (expérimentale, locale)

Cette commande indépendante est inactive sans appel explicite. Elle ne modifie
ni le RAG habituel, ni le Guard, ni Hifz, ni l'ancrage. Elle n'appelle aucun
LLM, ne produit pas de réponse, ne télécharge rien et n'enregistre ni les
notes ni les résultats. La recherche lit seulement les notes et le modèle
choisis pour cet appel. Par prudence, ne passez pas de requête sensible sur
une machine partagée : un argument CLI peut figurer dans l'historique du
terminal ou être visible pendant l'exécution.

## Préparation manuelle

Installez les dépendances facultatives avec `pip install "zor-tee[bekko]"`,
ou `pip install ".[bekko]"` dans le checkout. Python 3.11 ou plus récent est
recommandé pour les wheels des dépendances ; les dépendances ordinaires de
ZOR-TEE restent inchangées.

Placez **vous-même** les deux artefacts suivants dans un dossier local :

- [Modèle officiel ONNX](https://huggingface.co/hotchpotch/bekko-embedding-v1-a8m/blob/6c49828/onnx/model.onnx)
  sous le nom `model.onnx`.
- [Tokenizer officiel](https://huggingface.co/hotchpotch/bekko-embedding-v1-a8m/blob/6c49828/tokenizer.json)
  sous le nom `tokenizer.json`.

La taille et le SHA-256 des fichiers sont contrôlés avant l'inférence. Aucun
poids n'est distribué avec ZOR-TEE. Le [modèle Bekko](https://huggingface.co/hotchpotch/bekko-embedding-v1-a8m)
est annoncé sous licence MIT ; le runtime ONNX, Tokenizers et NumPy ont leurs
propres licences. Ces licences ne régissent pas vos documents ou métadonnées.

## Exemple

Préparez un fichier `notes.json` (1 à 128 notes). Sur chaque entrée, le
libellé et la description doivent être rédigés dans la langue de la requête.
Le texte de la note peut être dans une autre langue. Fournissez les
métadonnées, n'inventez pas les repères et ne mélangez pas des versions
différentes d'une même référence sous un identifiant commun.

```json
[
  {
    "reference": "demo:pomme",
    "text": "Une pomme est un fruit du pommier.",
    "label": "Pomme et pommier",
    "description": "Fruit du pommier dans un verger."
  }
]
```

```sh
zor-tee-bekko --experimental --model-dir ./bekko-local --notes ./notes.json \
  --language fr --query "Quel fruit pousse sur un pommier ?"
```

Equivalent : `python -m zor_tee.bekko_search` avec les mêmes options. Langues
des métadonnées : `fr`, `en`, `ar`, `es`, `tr`, `id`. Le Guard contrôle
la requête et vérifie, avec Manhaj, les notes et les métadonnées avant le
classement. Les notes hors limite (2 000 caractères, 512 jetons maximum)
ne sont pas tronquées silencieusement. Les limites et preuves manquantes ne
déclenchent ni appel externe ni recherche de secours.

Le classement hybride compare la recherche lexicale (3 et 4 caractères
consécutifs à l'intérieur des mots) aux vecteurs Bekko. Il renvoie au plus
deux **identifiants déclarés non vérifiés**, jamais le texte des notes.
Le `score_classement` est un score de pertinence, **pas** une probabilité
de vérité, d'authenticité ou de fidélité à la source. Un résultat vide est
possible. Le réglage est celui de la maquette documentaire, mais cette
commande vérifie en plus les métadonnées et ne garantit aucune précision
sur des notes différentes. N'en faites ni un validateur ni un entraînement.

### Lot de requêtes, sans service ni stockage

Pour traiter **1 à 16** requêtes dans une même langue, créez un fichier
`questions.json` contenant une liste JSON, par exemple :

```json
["Quel fruit pousse sur un pommier ?", "Quel arbre donne des pommes ?"]
```

```sh
zor-tee-bekko --experimental --model-dir ./bekko-local --notes ./notes.json \
  --language fr --queries questions.json
```

Utilisez soit `--query`, soit `--queries`, jamais les deux. Le fichier de
requêtes est limité à 128 Kio. Les résultats sont dans `resultats`, dans
l'ordre initial, avec un `index` à partir de 1 sans copie du texte. Une
requête bloquée ou non analysable reste sans candidat et le lot continue.
Une erreur commune (fichier illisible, modèle absent ou non conforme) fait
échouer le lot sans résultats. La durée de la commande inclut le chargement
du modèle ; pour ce lot uniquement, le modèle, les contrôles des notes et
leurs vecteurs sont réutilisés en mémoire. Le Guard contrôle chaque requête,
même identique à une autre, et rien n'est conservé par le pilote après
l'invocation.
