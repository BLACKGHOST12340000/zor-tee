# Qualification ZOR-TEE 11.20.0 — lot v30

Base master : `56c5b60da55844630f12f65ec0688f34b17a8102` (v26).
Archive reçue SHA-256 : `f889be0be0c5e68ed45f65323941cd409c6ff70d52feab91519186af349ce454`.

## Modifications qualifiées

- Version 11.20.0 dans les métadonnées de paquet, la constante de version, les replis des modules, le README et le changelog. Le numéro est une version logicielle, le commit Git conserve son identifiant SHA.
- Audit Guard v27/v29 : déobfuscation ciblée, contrôles des références, phrases et traces, nouvelles sondes de contournement, détection des caractères de contrôle. Les réfutations, mentions pédagogiques et contrastes non religieux restent distincts des recommandations. Les exceptions globales de v28 proposées (un fragment de citation suffisait à effacer plusieurs refus) n'ont **pas** été retenues. F5 est traité localement sur la proposition citée et explicitement réfutée, sans réinitialiser un verdict ni les autres couches. Les citations coraniques entre parenthèses sont reconnues lorsqu'elles sont dans les bornes, sans attestation de leur pertinence.
- Les anciens contrôles v25/v26 sont conservés : fichier local régulier et borné, refus des symlinks y compris ancêtres, sceaux des axiomes et stockage sécurisé. L'ancrage étendu couvre 34 modules (dont `_local_storage.py`) et 6 fichiers de données, plus les tables M10 actives et 12 paramètres effectifs. Une empreinte de politique reste un détecteur local, pas une certification d'un hôte.
- Nouveau `unified_anchor` opt-in : empreinte de la politique et de l'instantané Tawhid vérifié, préambule Axiome et prompt Tafakkur, contrôle des charges utiles JSON et de leurs valeurs textuelles décodées, verdict final si **une réponse finale est fournie**. L'enveloppe distingue préparation et verdict final, lie les empreintes des charges vérifiées et ne crédite, n'atteste ni n'authentifie de génération. Pas d'interception automatique de tous les appels externes.
- Journal : le digest unifié peut lier un couple tête/séquence **déclaré** (64 hex pour la tête non vide). Cela ne vérifie pas un journal réel : utiliser `GuardianJournal` et son checkpoint indépendant pour ce contrôle. Checkpoint unifié HMAC strict par défaut, mode SHA seul explicite `strict=False`, pas de lecture/écrasement d'un checkpoint signé sans secret. Verrou interprocessus, écritures atomiques bornées, refus de double-clé, valeurs non finies et symlinks ; pour avancer un état existant, il faut la dernière empreinte de checkpoint indépendante. Une suppression/rollback complet ne peut être détecté sans cette référence externe. Une modification de politique invalide la reprise locale ; ne pas supprimer les anciennes preuves pour contourner le refus.

## Utilisation locale

```python
from zor_tee import unified_anchor as ua
anchor = ua.compute_unified_digest()
report = ua.build_host_envelope(
    "Combien d'unités comporte le Fajr ?",
    tool_events=[{"fact": "Deux unités avant le lever du soleil."}],
    final_answer="La prière du Fajr compte deux unités.",
)
assert report["final_evaluated"] and report["ok"]
```

Pour un checkpoint, fournir le secret privé stable de l'opérateur (16 octets
minimum), garder le checkpoint hors du dossier contrôlé et passer son hash
à l'écriture suivante :

```python
import os
secret = os.environ["ZOR_HOST_JOURNAL_SECRET"].encode("utf-8")
first = ua.write_checkpoint("unified.json", secret=secret)
second = ua.write_checkpoint(
    "unified.json", secret=secret,
    expected_checkpoint_sha256=first["checkpoint_sha256"],
)
ok, info = ua.verify_checkpoint(
    "unified.json", secret=secret,
    min_seq=2, expected_checkpoint_sha256=second["checkpoint_sha256"],
)
assert ok
```

Le secret et la dernière référence externe ne doivent pas être accessibles
à un modèle, à un dossier partagé non fiable ou au dépôt public.

## Qualification

- Les scripts de sondes fournis sont conservés sous `scripts/` pour reproduction : 120/120 contrôles v27 et 11/11 F1–F5. Des tests supplémentaires couvrent les exemptions dangereuses, les mentions non religieuses, la réfutation, les checkpoints et le verdict final optionnel.
- Les 25 fichiers JSON de corpus, les 22 sondes historiques, les 1 579 dossiers disponibles, les 48 quarantaines et les mécanismes d'admission/crédit sont préservés. Les contrôles Guard ne constituent pas une attestation de fidélité des réponses.
- Comparaison exacte des 4 785 couples question/réponse déjà disponibles (3 158 captures Sol et 1 627 dossiers) : 4 764 décisions **et motifs** identiques, 20 réponses anciennement refusées maintenant admises par les tests syntaxiques ou de contexte (10 Sol 6.1, 4 Sol 6.2, 6 dossiers de la banque), un seul refus conserve son refus avec moins de motifs. Aucun ancien passage n'est devenu un refus. Les 20 changements ont été examinés ; il s'agit notamment de références coraniques entre parenthèses et de doutes procéduraux. Les 6 dossiers concernés restent en quarantaine et ne sont pas réputés attestés.
- Wheel fraîche 11.20.0 : métadonnées et version Python concordantes, SHA-256 3094cb9af28131ab8dd7fe75ebedf006dd4578106a1996b4571fd329dde8137a. CLI verify 8/8, Tawhid intact, checkpoint unifié strict et verdict final testés sur la wheel installée.
- Rejeu des captures Sol 6.1 (pas de nouvelle génération) via `zor-tee-host` installé : 22/22 historiques, 1 579/1 579 documentaires observées ; historique inchangé (15/7, 28 points provisoires, -180 pénalité de test), documentaire 1 523 autorisées et 56 refusées. Journal HMAC, checkpoint externe, anti-rejeu et pagination vérifiés ; zéro crédit acquis.
- Suite intégrale finale : **2 838 réussis, 2 ignorés, 22 sous-tests réussis**, aucun échec (282,15 s, Python 3.12/Linux). Le contrôle de non-régression des paragraphes descriptifs a imposé de limiter F2 au retour à la ligne situé entre un verbe modal et son infinitif, sans fusion générale des paragraphes. Les 9 tests historiques de rejet rapporté passent.
