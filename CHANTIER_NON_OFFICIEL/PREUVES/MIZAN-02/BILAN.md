# MIZAN-02 — 1er janvier 2027
Base distante MIZAN-01 : c7c2a79808b98eba2f82954096b6cfb49e494732.
Candidat distant mizan-hardening : cfbe6f6c544b08f6aae7cd1f70eb1f939908317a.
Arbre local et distant : eba012049bf329fa877074bfdf92aa98493f4a0a.
Master vérifié inchangé : 26d2c9b5774c87e9dd42fce0d2a62630080ed5d2 (11.23.1).
6 fichiers modifiés/ajoutés.
30 tests ciblés réussis ; 4342 tests complets réussis ; deux ignorés ; 22 sous-tests réussis ; aucun échec.
Plan passif de la grille fictive (15 profils, trois répétitions, 45 présélection, 120 confirmation, 30 réserve, plafond entrée 2048) :
- appels réservés : 2925 adaptatif contre 5580 grille entière sur confirmation et réserve ;
- tokens du moteur principal réservés : 13248000 contre 20551680 ;
- réduction théorique des réservations : 47,58 % et 35,54 %.
Ces chiffres ne sont pas des consommations mesurées. Les budgets des callbacks externes sont exclus. Tests de transport simulés pour les sept adaptateurs ; aucune activation réelle.
Le candidat issu de la calibration v4 est sauvegardable par save_checked uniquement après confirmation et réserve. Refaire la calibration lors du changement de code.
Reprise depuis le commit de base distant : git apply --check correctif.patch ; git apply correctif.patch.
Rejouer : PYTHONPATH=src python -m pytest tests/test_mizan02.py ; PYTHONPATH=src python -m pytest tests research/terrain_campaign/test_replay.py.
