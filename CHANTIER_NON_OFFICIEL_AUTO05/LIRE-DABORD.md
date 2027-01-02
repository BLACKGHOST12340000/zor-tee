# ZOR-TEE — nouveau chantier non officiel AUTO-05 / profil universel

Référence officielle de démarrage : `master`, version 11.23.1, commit
`fbd4bf05f0b1773a477beb7fb922381fc6882a4d`.
Branche de travail : `auto05-universal`. Aucune écriture sur master pendant
ce chantier. Les anciens dossiers `CHANTIER_NON_OFFICIEL` restent historiques,
complets et non réécrits. L'intégration officielle est une décision ultérieure
du propriétaire, après preuves et non-régression.

1. Lire `ETAT.json`, `PLAN.md`, `PROTOCOLE.md` et les preuves des étapes.
2. Vérifier le SHA officiel, l'état Git et les manifestes avant modification.
3. Faire le test avant, corriger localement, tester après, garder les échecs
   de montage et limites, puis enregistrer un commit de chantier.
4. Ne jamais activer un profil candidat ni prétendre à une qualification réelle
   sans les reçus, la télémétrie et la revue indépendante requis.

Le profil universel signifie interopérabilité sur plusieurs moteurs et hôtes,
pas un contournement de leurs contrôles. Il doit respecter leurs limites,
les règles Guard, la provenance, les abstentions et l'indépendance de revue.
