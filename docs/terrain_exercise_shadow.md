# Terrain : exercice consenti et crédit simulé (V2 locale)

Ce candidat n'est activé par aucune commande historique ni installation.
Il n'écrit ni dans le registre Terrain réel, ni dans Hifz, ni dans DPO,
et ne change aucun poids de modèle ni les filtres Guard ou Minhāj.
L'hôte contrôle l'identité, l'exercice et le numéro unique du tour. Il
enregistre une acceptation explicite de l'interface ; le contenu d'une
conversation ne crée pas une offre et ne constitue jamais un clic.

## Offre et revue

L'offre fixe la question canonique ou une variante du programme, la
langue attendue (français, anglais ou arabe) et l'échéance, 300 secondes
par défaut (paramètre de 1 à 3 600). Accepter ne prolonge pas le délai.
L'échéance est vérifiée à l'acceptation, à l'entrée de la revue et sous
verrou avant la réservation d'envoi. Une offre expirée observée ne
redevient pas ouverte. Les inversions d'horloge antérieures à une
transition déjà enregistrée bloquent le parcours concerné ; ce n'est
pas une garantie contre toute dérive de l'horloge de l'hôte.

L'hôte peut activer la normalisation exacte des étiquettes de hadith
avec un catalogue aux clés canoniques. Aucun remplacement de suffixe
ni repli n'est fait. Source, version de revue, couverture et langue
doivent être attestées par les réviseurs de confiance de l'hôte.
Le contrôle de langue porte aussi sur le texte corrigé final. Les
règles existantes du pilote et le cadre doctrinal restent en place.

## Observation, reprise et arrêt

La réservation autorise au plus un appel au transport pour ce tour.
L'observation du texte final exact peut valider un crédit fictif.
Si elle est perdue, une fenêtre de 900 secondes suivant la réservation
permet de consulter l'attestation conservée par le service de livraison,
sans relancer le pilote ni republier. Cette attestation provient
uniquement du service hôte qui a vérifié le rendu ; ni le client ni le
modèle ne fournissent le reçu. Il doit correspondre au tour, à l'acteur
et au contenu exact. Une divergence de rendu déjà constatée est
terminale même après un changement de politique. Sans reçu fiable,
aucun crédit, même si le texte a pu être transmis. La revue et la reprise
revérifient la version ; le retrait bloque une finalisation encore en
cours mais ne retire pas un texte déjà transmis et n'efface pas le passé.

La table de simulation V1 n'est pas importée ni corrigée. Arrêter son
processus d'écriture avant d'utiliser la même base en V2 ; les anciens
tours ne sont pas créditables par V2. Aucun reçu du banc ne doit servir
de récompense réelle. Ce composant suppose une horloge UTC maîtrisée,
une seule base SQLite sur le même hôte et un transport de confiance.
Réconciliation de livraison en production, politique d'effacement,
consentement global persistant et quotas distribués restent à valider.
