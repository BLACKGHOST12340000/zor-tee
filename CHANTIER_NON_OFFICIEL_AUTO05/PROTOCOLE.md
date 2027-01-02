# Protocole de travail

- `master` immuable pendant le chantier ; version paquet 11.23.1 inchangée.
- Conserver des références Git exactes, les mesures et tests avant/après.
- Vérifier la régression fonctionnelle, le corpus et les ancrages Guard séparément.
- Panne technique, refus légitime, refus injustifié et autorisation ne sont pas
  interchangeables ; ne pas mesurer une abstention technique comme un succès.
- Opt-in strict : aucun déploiement externe ni appel moteur réel implicite.
- Le stockage externe doit être dans un domaine de restauration indépendant et
  administré par l'hôte de confiance. Un registre restauré avec le fichier local
  n'est pas une garantie anti-rollback.
- Le profil universel est une intention portable ; les options/calibrations et
  attestations sont propres au moteur, poids, version, template et tokenizer.
- Séparer développement, validation et réserve ; ne pas ajuster le gold aux résultats.
- Garder les journaux originaux localement ; publier des preuves reproductibles
  sans secrets, et uniquement sur la branche de chantier tant que non autorisé.
- Publication finale : suite exhaustive, audit structurel source et wheel,
  contrôle des manifestes et décision du propriétaire.
