# Terrain : pertes de connexion et reprise isolées

Banc expérimental sur une machine, avec cinq processus distincts :
deux relais HTTP sans état, une application Terrain qui détient l'état
et le quota communs, un service de livraison séparé, et son relais.
Les fichiers d'état ne sont pas partagés avec les relais. Toutes les
connexions restent sur la boucle locale ; aucun service réel n'est
touché. La perte est injectée en fermant uniquement la connexion du banc,
avant transmission ou après traitement mais avant retour à l'appelant.

Témoins : coupure avant envoi, perte de la réponse de mise en file, perte
de l'accès au reçu, perte de la réponse après crédit ou réservation,
coupure simultanée des deux relais. La reprise n'envoie pas de nouveau
contenu et retrouve l'état commun. Un créneau en attente compte dans
le plafond. La lecture des octets est faite par le client HTTP du banc ;
cette passe ne réobserve pas le DOM. Aucun crédit réel, aucun déploiement.

Depuis la racine du dépôt, dans un environnement Python avec pytest :

```sh
ZOR_DIFFUSE=0 PYTHONPATH=src python research/terrain_delivery/partition.py
```

## Encore à faire sur deux machines

Relier deux machines de test autorisées par un réseau privé et faire
passer un seul frontal par la liaison intermachines ; la source
d'autorité du quota reste unique. Rejouer les mêmes assertions avant,
pendant et après l'interruption de cette liaison sur le réseau de test.
Puis mesurer des délais et un vrai redémarrage, et vérifier que l'autre
frontal reste joignable. Ces étapes ne sont pas validées par ce dossier :
le banc local ne teste ni latence intermachines, ni synchronisation des
horloges des machines, ni haute disponibilité du stockage. Ne publier
aucun port du banc sur Internet.
