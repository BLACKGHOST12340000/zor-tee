# Bilan ciblé AUTO-05A

- 134 tests réussis : Evolution, registre, ancrages, profil universel,
  contrôles Mizan (19 nouveaux tests de registre, 25 du profil universel).
- 50 tests réussis : AUTO-03 et AUTO-04 (4 nouveaux cas d'intégration Mizan
  dont relecture complète du point valide et refus avant tout envoi si le
  fichier et pin du client sont restaurés, le registre est perdu ou préparé).
- Quatre frontières de panne simulées : avant/après préparation, avant/après
  finalisation. Reprise exacte ou refus sans écrasement de pin.
- 1 627 verdicts Guard identiques bit à bit à la référence officielle :
  1 473 autorisations, 115 relectures, 39 refus. Voir AUTO-05C.
- Mécanisme optionnel, sans service externe ni profil actif. Le backend
  SQLite est une référence ; la sécurité contre une restauration du registre
  lui-même dépend du déploiement indépendant par l'hôte. Le coût doit être
  mesuré. Le corpus des tests utilise des fixtures et ne qualifie aucun
  moteur réel.
- Journaux de tests ciblés conservés. La non-régression exhaustive relève du
  jalon suivant de qualification du chantier, pas de la publication officielle.
