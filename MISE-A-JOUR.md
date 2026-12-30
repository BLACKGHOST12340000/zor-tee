# Avis de version · ZOR-TEE 11.22.0

Les versions antérieures à 11.22.0 doivent d’abord être mises à jour manuellement. Les utilisateurs peuvent également suivre les Releases dans les préférences de notification GitHub du dépôt.

## Activation

Les avis sont désactivés par défaut. Configurer ces variables dans le lanceur du serveur MCP ou le profil de terminal. Utiliser un dossier local privé, absolu et distinct par agent. Exemple Linux ou macOS :

    export ZOR_UPDATE_CHECK=1
    export ZOR_NOTICE_ACK=1
    export ZOR_NOTICE_DIR="$HOME/.zor-notices-agent1"
    mkdir -p -m 700 "$ZOR_NOTICE_DIR"

Sous PowerShell :

    $env:ZOR_UPDATE_CHECK="1"
    $env:ZOR_NOTICE_ACK="1"
    $env:ZOR_NOTICE_DIR=Join-Path $HOME ".zor-notices-agent1"
    New-Item -ItemType Directory -Force $env:ZOR_NOTICE_DIR

Redémarrer le serveur. Le diagnostic python -m zor_tee.update_notice affiche un état JSON sans confirmer un avis. La commande zor-tee affiche le lien sur un terminal interactif. Pour désactiver les requêtes, retirer ZOR_UPDATE_CHECK puis redémarrer.

## Agents de chat

À chaque ouverture de session, terrain_start peut retourner update.message. Relayer ce texte avec son lien. Si update.ack_required est vrai, appeler terrain_ack_update avec version égale à update.latest uniquement après le relais. Un autre client Python peut appeler zor_tee.update_notice.pending() puis acknowledge(version) dans le même processus. En cas d’expiration, consulter à nouveau. La confirmation consigne la déclaration du client, sans preuve de lecture humaine. Elle peut se répéter après une interruption ou sur plusieurs clients concurrents.

Sans ZOR_NOTICE_ACK, le message est réservé dès sa première émission et peut se perdre en cas d’interruption. Sans dossier, la déduplication simple dure un processus. En mode confirmé, une erreur de stockage entraîne persistence=unavailable et des rappels possibles.

## Connexion et limites

À l’usage, le client consulte api.github.com puis raw.githubusercontent.com pour lire pyproject.toml à un commit précis de master. Les serveurs voient les métadonnées HTTP et l’adresse IP habituelles. Aucun texte de conversation transmis. Un cache par processus limite les consultations à une heure après succès, cinq minutes après erreur. Délai de socket de trois secondes par requête, sans garantie de durée totale. Les quotas GitHub et le mode hors ligne peuvent produire unavailable. Aucun service permanent. Incrémenter la version stable X.Y.Z pour chaque publication. Seule la plus récente observée est signalée.

Le lien ZIP est lié au commit observé. Vérifier la provenance avant installation manuelle. Aucun téléchargement automatique du programme, aucune signature de l’éditeur déduite du SHA.

## Réparation locale

Une seule réparation active par magasin. Une demande concurrente est suspendue avec busy. Trois propositions fraîches maximum par incident non résolu, débitées avant appel au générateur. Une correction validée et enregistrée libère le compteur. Les suggestions en cache sont revalidées. Le registre authentifié repair-budget.json conserve au plus 512 incidents en attente. À saturation ou après épuisement, budget_exhausted appelle une revue humaine. Conserver le registre pour le diagnostic. Un brouillon différent ou un autre magasin peut ouvrir un nouveau budget. Une restauration manuelle peut réinitialiser les compteurs. Les anciennes empreintes changent avec la version. Conserver les anciens reçus séparément et recalibrer avant usage.
