# Terrain V2 : reçu de livraison et quota partagé, essai local

L'essai lance deux processus HTTP Terrain et un troisième processus HTTP
pour la livraison, sur la boucle locale d'une seule machine. Les deux
processus Terrain partagent deux fichiers SQLite privés (notation simulée
et quota) ; le service de livraison a un fichier SQLite distinct. Tout
est jetable. Le plafond de campagne est de deux crédits par profil :
créneaux occupés = réservations en attente + crédits confirmés. Aucun
renouvellement journalier implicite n'est testé.

La livraison transporte de vrais octets HTTP. Le reçu n'existe ni après la
mise en file, ni après une seule écriture HTTP : seul l'observateur de
confiance du banc confirme le texte exact lu. Avec le mode Chromium, cet
observateur vérifie aussi le DOM avant confirmation. Cette confirmation
locale n'est ni une authentification de client de production, ni une
preuve de lecture par un humain. N'exposer aucun de ces points d'entrée.

Le rétablissement consulte le reçu persistant sans redemander un envoi.
Une panne de livraison conserve un créneau incertain. Un refus documentaire
ou un retrait concluant le libère. Le banc simule aussi un arrêt de
comptabilité après crédit, puis redémarre le processus : le quota rejoint
l'état du registre sans ajouter un nouveau crédit. Ce n'est pas une
garantie générale de livraison une seule fois, ni une transaction atomique
entre tous les fichiers. Une panne entre réservation du quota et début de
revue peut laisser un créneau en attente jusqu'à résolution ou retrait
explicite. Le banc ne valide ni plusieurs machines, ni un quota distribué
de production, ni un service de livraison externe.

## Reproduction

Depuis la racine du dépôt, dans un environnement Python avec pytest :

```sh
ZOR_DIFFUSE=0 PYTHONPATH=src python research/terrain_delivery/integration.py
```

Pour vérifier aussi le DOM, installer Playwright dans cet environnement
et préciser le chemin de Chromium :

```sh
TERRAIN_CHROMIUM=/usr/bin/chromium ZOR_DIFFUSE=0 PYTHONPATH=src \
  python research/terrain_delivery/integration.py
```

Aucun modèle génératif appelé et aucune donnée utilisateur. Aucun
changement de Guard ou Minhāj, aucun push, aucun point réel.
