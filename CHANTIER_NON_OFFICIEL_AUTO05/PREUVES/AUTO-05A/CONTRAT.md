# AUTO-05A — registre monotone de référence

## Périmètre et configuration

L'hôte conserve séparément une identité stable de 64 caractères hexadécimaux,
le mapping du registre et le secret HMAC. Le registre doit rester hors du
domaine de restauration ET d'administration du répertoire Evolution. Il ne
contient que des empreintes et identités de transaction. Le backend SQLite
est une référence transactionnelle, pas un service distant installé ou
une protection contre la restauration simultanée des deux fichiers.

Configuration explicitement opt-in (exemple, sans secret ni chemin réel) :

```python
from zor_tee.checkpoint_registry import SQLiteCheckpointRegistry
from zor_tee.evolution import EvolutionStore

registry = SQLiteCheckpointRegistry(registry_path, create=True)  # la première fois seulement
store = EvolutionStore(local_state_path, secret=host_key,
                       context_sha256=checked_context,
                       measure_tokens=True,
                       registry=registry, registry_id=stable_host_id)
store.provision_external()  # uniquement pour une identité et un état vierges
# Aux réouvertures : create=False, ne pas reprovisionner.
# En cas d'interruption confirmée : store.recover_external().
# La reprise d'un checkpoint ne termine ni ne valide une campagne.
```

Les stores historiques restent compatibles en mode local ; ils ne deviennent
pas automatiquement protégés et ne peuvent pas être adoptés via une
reprovision arbitraire. Le nouveau domaine HMAC empêche de relire un fichier
ancré en mode historique. La disparition de tous les fichiers locaux ne peut
pas à elle seule imposer à un hôte mal configuré le mode ancré : l'identité
et l'obligation d'utiliser le registre doivent être conservées par l'hôte.
La migration d'un ancien store exige un protocole de qualification distinct.

## Invariants

1. Une identité déjà provisionnée ne peut être reprovisionnée.
2. Avant chaque mutation et chaque lecture utile, l'empreinte scellée
   doit correspondre au registre. Un état en attente empêche la sélection.
3. Toute mutation n'est finalisée qu'après une préparation CAS du point
   exact, une écriture locale fsync et une finalisation CAS vérifiée.
4. Le journal préparé est durable avant la préparation externe. La reprise
   peut terminer exactement cette transaction sans retour arrière ni remise
   à zéro. Stage absent ou différent, registre indisponible ou état ancien :
   refus. Aucun appel d'inférence ou contrôle Guard n'est modifié.
5. Le compteur externe est par mutation et pas seulement par campagne ;
   les réservations/settlements de budget sont protégés dans une même révision.
6. L'adaptateur doit assurer des lectures fraîches, l'atomicité CAS, la
   monotonie et l'authentification du transport (si distant). Un hôte
   malveillant ou un registre lui-même restauré n'est pas couvert.

Les coûts supplémentaires de lectures, transactions et écritures seront
mesurés à AUTO-05F, sans supprimer les vérifications de sécurité.
