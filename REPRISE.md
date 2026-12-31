# Guard-37 • reprise du 31 décembre 2026

Base officielle 11.22.0 au commit 0e07db588f639c40838d1b0816c7258f71c0aa54. Guard-32 repris depuis son archive, 33 à 36 reconstruits depuis le journal, 37 repris depuis le delta. Pas de garantie d’identité avec l’ancienne archive 36. Les 14 sources et tests modifiés ont été comparés aux objets GitHub de guard-hardening, commit 2a47227432c664a7a309d0f4f29047ff0bdee919.

À la racine du dépôt ou dans projet, sous Linux avec Python 3.11+, exécuter
```
PYTHONPATH=src python audit37.py
PYTHONPATH=src python check37.py
```
Les contrôles supplémentaires de 48 verdicts et 20 décisions nécessitent les fichiers cand32.jsonl et cand32.externe dans ../base, fournis dans le ZIP uniquement. Le lot externe est ajusté avec trois écarts connus aux étiquettes initiales, deux relectures et un refus documentaire. Les tests simulent le changement de règles en mémoire, l’observation de publication et la recherche web. Le benchmark est indicatif.

CLI guard et batch guard renvoient 3 pour relecture, 1 pour refus prioritaire et 0 pour accord. Hifz applique Guard même en mode de confiance des signatures. Les données en attente sont recontrôlées au chargement, sans décision humaine persistante. Redémarrer après modification des règles. Ne pas partager les magasins entre versions.

Candidat uniquement. Les manifestes et ancrages de publication restent à actualiser et vérifier selon la procédure du projet. Rejouer la suite complète, les 2 499 verdicts historiques et la combinaison Guard-31 avant publication. Les anciens 161 tests et 72 formulations ne sont pas intégralement récupérés. Ne pas fusionner dans master avant validation.
