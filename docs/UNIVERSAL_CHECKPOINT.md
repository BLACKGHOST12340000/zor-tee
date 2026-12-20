# Reprise et rapport d'Universal
Un PASS persisté concerne le plan Universal enregistré, non toute la suite
pytest. La reprise compare la racine, la version du paquet, le commit local
d'un checkout Git propre, le plan complet (ordre, IDs, types, commandes et
délais) et l'état d'opt-out de diffusion. Sans contexte établi, ou s'il a
changé, les étapes sont rejouées : un rapport historique devient PARTIAL avec
`context_status=unverified_or_changed`, sans compter d'anciens résultats.

Un lancement dans un export sans Git ou dans un arbre modifié peut rendre son
résultat d'exécution en cours, mais ne profite pas d'une reprise ni d'un PASS
historique assuré. Un fichier d'état legacy n'est pas une preuve de validation :
le prochain lancement valide son format puis rejoue. Un fichier illisible
n'est pas écrasé. Ne pas changer les dépendances, la configuration externe
ou le checkout pendant un audit ; les dépendances externes ne sont pas figées
par ce checkpoint.

Les réglages effectifs de sémantique et de limite de clauses de Guard font partie du contexte. Cela ne certifie pas l’identité de toutes les dépendances facultatives : utiliser `--reset` après un changement d’environnement non représenté par ces réglages.
