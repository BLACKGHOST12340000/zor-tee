# Qualification v26 : Tawhid et ancrage axiomatique

Base GitHub `c7cb478854eb7d277bc7d3e052fa78835b643c5c` (v11.18.0).
Archive reçue SHA-256 : `92edd34072dcb20b4f075fa6b16b098fd955e7279ccdcb5e93426c4558b4feb5`.

## Module et garanties

- Les trois catégories, les sept conditions de la shahada et la règle d'Asma wa Sifat de la livraison sont conservées. Les 42 libellés d'attributs présents dans les 15 scènes du noyau sont extraits dynamiquement, pas dupliqués dans le code et ne constituent pas une liste exhaustive des Noms d'Allah.
- Chaque accès passe par les deux sceaux canoniques existants d'Axiome et vérifie aussi les octets effectivement lus. JSON dupliqué, altération, fichier absent, fichier symbolique et dérive de politique sont refusés. Le module ne modifie pas les deux axiomes ni le démarrage historique ; son utilisation est explicite.
- L'empreinte locale couvre désormais 23 fichiers distincts, sans retirer les composants de v25 (y compris le stockage local). Les deux axiomes doivent correspondre à leurs sceaux même lors de l'initialisation d'une nouvelle session. Les identifiants/grades M10 en mémoire restent couverts.
- `verify_integrity()` vérifie les 9 identifiants de références de la livraison, les 15 références des scènes sources et les 26 textes (11 textes de la livraison + 15 scènes). Si un contrôle échoue, aucune empreinte Tawhid validée n'est retournée. Les références reconnues et l'autorisation Guard ne sont pas une certification théologique ni une attestation indépendante.
- `persist_snapshot()` stocke l'instantané complet contrôlé, ses deux empreintes et son rapport dans le journal HMAC strict (secret externe >=16 octets, jamais sauvegardé dans le journal). La politique attendue et le dernier point de contrôle sont revérifiés dans le verrou d'écriture, et le checkpoint retourné correspond à l'entrée écrite (pas à une écriture concurrente).
- Une nouvelle écriture dans un journal non vide nécessite le dernier checkpoint conservé indépendamment. La suppression ou le retour arrière du dossier entier après redémarrage reste indétectable si l'opérateur ne conserve pas ce checkpoint hors du journal. Le dossier doit être local et de confiance, comme dans v25.

## Utilisation

```python
from zor_tee import tawhid

report = tawhid.verify_integrity()
assert report["ok"]
print(report["snapshot"]["attributes_count"])  # 42
print(report["tawhid_sha256"])
```

Pour le journal strict, fournir le secret de l'opérateur depuis un stockage
privé. Ne pas l'écrire dans le dépôt, les prompts ou les rapports :

```python
import os
from zor_tee import tawhid

secret = os.environ["ZOR_HOST_JOURNAL_SECRET"].encode("utf-8")
first = tawhid.persist_snapshot("tawhid_journal.jsonl", secret=secret)
# Conserver first["checkpoint"] séparément, dans un emplacement fiable.
second = tawhid.persist_snapshot(
    "tawhid_journal.jsonl",
    secret=secret,
    expected_checkpoint=first["checkpoint"],
)
```

À la reprise, charger le dernier checkpoint sauvegardé indépendamment et le
passer à `expected_checkpoint`. En cas de refus ne pas effacer le journal pour
contourner le contrôle. Les anciennes sessions d'observation v25 ont une autre
empreinte de politique : démarrer une nouvelle session v26 pour continuer ;
garder les rapports v25 pour l'historique.

## Contrôles

- 25 fichiers JSON inchangés octet pour octet (axiomes, références, corpus et catalogue). Guard, Axiome, Manhaj, M10, Terrain et règles de crédit inchangés.
- 42 libellés dérivés, 3 catégories, 7 conditions, 9/9 références du module reconnues et 15/15 des scènes reconnues, 26/26 textes autorisés. Tests d'altération (dont clés dupliquées et symlinks), refus de sources manquantes/Guard, dérive avant journal, checkpoint périmé et rollback.
- Tests ciblés demandés : 33 réussis. Wheel installée : `zor-tee verify` 8/8, contrôle Tawhid et deux écritures HMAC avec checkpoint indépendant vérifiées.
- Sur une copie installée, modification du noyau et substitution par un lien symbolique : démarrage d'une nouvelle session host refusé et rapport Tawhid invalide, sans écrire d'observation.
- Rejeu des captures existantes Sol 6.1 sur le CLI installé, sans nouvelle génération : 22/22 historiques observées (15 autorisations Guard, 7 refus, 28 points provisoires, pénalité de test -180), 1 579/1 579 documentaires observées (1 513 autorisations, 66 refus), résultats v25 identiques, zéro crédit acquis, checkpoints et pagination vérifiés.
- Suite intégrale finale : **2 823 réussis, 2 ignorés, 22 sous-tests réussis**, aucun échec en 281,09 secondes. Exécution vérifiée sur Python 3.12/Linux.
