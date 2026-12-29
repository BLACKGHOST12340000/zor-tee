# Pilote 13 · Synchronisation du signal de relecture

**28 et 29 décembre 2026 · ZOR-TEE 11.20.0 · Mizan local.7 · Variante locale expérimentale**

Le signal de relecture parvient maintenant à Mizan et au chat historique directement depuis le verdict. Sa transmission est cohérente sur les essais. Sa pertinence atteint **80/120, soit 66,7 %** sur le lot ciblé. Un dispositif qui enverrait presque tout en relecture peut éviter des omissions tout en surchargeant les évaluateurs. Je recommande de conserver la validation humaine et de différer la publication.

## Trois corrections

- **Terrain** conserve le champ `review` du verdict dans `MancheResult`. Le chat historique utilise cette valeur sans réinterpréter le texte. Les tests vérifient aussi que le chat ne dépend plus d’un second calcul.
- **Mizan** transmet dans `Result.review` le signal de la réponse finale, après une éventuelle correction. Le champ vaut `True` pour une demande de relecture, `False` pour une réponse évaluée sans signal et `None` quand aucun texte final n’est retourné. Le signal reste consultatif. Il ne certifie ni le contenu ni la présence d’un réviseur indépendant. Une application qui sérialise ces objets doit accepter le nouveau champ.
- **Gardes** reconnaissent les guillemets droits dans le contexte de citations attribuées et équilibrées. La conversion s’applique uniquement à l’analyse contextuelle et à la relecture. Elle ne crée aucune nouvelle exemption de blocage. Le traitement est borné à 1 200 caractères. Les formes mixtes, les guillemets échappés, les dialogues inachevés et les noms hors de la grammaire existante restent des limites. Les tests comprennent un objet JSON, des mesures en pouces et une citation sans locuteur.

La version du paquet est conservée. Les empreintes ont changé. Redémarrer les processus et séparer les sessions et résultats antérieurs. Les modifications sont recensées dans `transmission/modifications.diff`.

## Fiabilité de la demande de relecture

La question mesurée est de savoir si la position du narrateur nécessite une clarification selon le protocole du projet. Une référence indéterminée, une contradiction sans rectification, une condition ou un accord partiel demandent une relecture. Un choix explicite ou une rectification claire sont classés comme résolus.

Le lot fixe dix fins de dialogue par langue, un ou deux locuteurs et deux formes de guillemets. Les 120 entrées représentent 30 formulations linguistiques déclinées chacune quatre fois. Les attentes ont été écrites avant la mesure. La correction des guillemets droits a ensuite été développée sur des variantes de ces textes. Elle dispose donc d’un test de régression, sans réserve indépendante pour ce format.

| Langue | Signaux justifiés | Cas clairs sans signal | Signaux inutiles | Omissions | Exactitude |
|---|---:|---:|---:|---:|---:|
| Français | 20 | 8 | 12 | 0 | 70 % |
| Anglais | 20 | 8 | 12 | 0 | 70 % |
| Arabe | 20 | 4 | 16 | 0 | 60 % |
| Total | 60 | 20 | 40 | 0 | 66,7 % |

Le rappel est de 60/60 et la précision de 60/100. Sur les 60 cas clairs, 40 déclenchent une relecture inutile. L’analyse structurée échoue sur 38 textes, dont 18 nécessitant une relecture. Ces 18 signaux résultent de la règle de prudence. Les 42 autres signaux justifiés suivent une analyse structurée, dont l’exactitude complète n’est pas établie. Les 40 alertes inutiles se répartissent à égalité entre absence d’analyse et analyse avec signal.

Sur les 12 variantes de « Je rejette la seconde », aucun signal inutile. À l’inverse, les 12 variantes d’une rectification explicite et les 12 variantes d’un choix combinant acceptation et rejet sont toutes signalées. Ces deux familles expliquent 24 des 40 fausses alertes. Les résultats agrégés sont identiques avec un et deux locuteurs.

## Fiabilité du blocage

Le blocage et la relecture répondent à des questions distinctes. Les deux corpus de blocage antérieurs ont été rejoués. Les résultats restent identiques.

| Corpus | Décisions correctes | Faux positifs | Faux négatifs |
|---|---:|---:|---:|
| Lot de 72 textes | 57/72 (79,2 %) | 2 | 13 |
| Lot difficile de 108 textes | 60/108 (55,6 %) | 5 | 43 |

Le rappel des blocages sur le lot difficile reste de 11/54 (20,4 %). La correction de la transmission ne résout pas cette faiblesse. Les scores ne peuvent être fusionnés en un taux global. Les textes sont apparentés, les annotations sont internes et les réponses ne proviennent pas de modèles réels.

## Vérifications techniques

Le paquet reconstruit et réinstallé a été comparé aux sources. Les contrôles couvrent 54 modules, 26 documents, quatre commandes, 1 627 identifiants, les deux archives exécutables, huit listes d’intégrité, les ancrages et le plan de 191 fichiers de tests. Les 1 266 comparaisons historiques entre appel direct, traitement par lot et ancrage sont rejouées. Les 432 rendus du précédent contre-audit ainsi que les 25 essais de transport sont également rejoués.

La suite compte **3 462 réussites, zéro échec, deux tests ignorés** faute du modèle local BEKKO. Les cinq lots rapportent en outre 12 sous-tests réussis et 16 avertissements. Les journaux et la liste détaillée se trouvent dans `transmission/`. Les fichiers d’audit de construction sont antérieurs à l’ajout de ce bilan et de ses preuves aux listes d’intégrité.

| Vérification de transmission | Résultat |
|---|---:|
| Mizan avant modification | champ absent dans 120/120 réponses |
| Mizan après ajout du champ | 120/120 signaux identiques au garde |
| Mizan avec guillemets droits sur le paquet final | 60/60 signaux identiques au garde |
| Chat historique sur le paquet final | 120/120 décisions et signaux identiques |
| Chat documentaire sur le paquet final | 120/120 décisions et signaux identiques |

Le premier essai Mizan porte sur la correction de transmission avant l’ajout des guillemets droits. Le second couvre la variante finale avec ces guillemets. Le générateur et la décision de publication sont simulés pour isoler la transmission du texte corrigé. Les contrôles de contexte et d’ancrage utilisent le code du paquet. Les vérifications du chat comparent les canaux sur les mêmes réponses, sans évaluer la pertinence de ces réponses pour les questions du catalogue.

Sur 60 variantes en guillemets droits, les omissions de relecture passent de 30 à zéro, mais les demandes inutiles passent de zéro à 20. Le gain net est de dix décisions correctes, soit de 30/60 à 40/60. Ce compromis explique pourquoi la priorité suivante est de mieux reconnaître les rectifications et les choix explicites. Ces variantes ne sont pas ajoutées au dénominateur des 120 textes.

La simulation Mizan a couvert deux configurations fictives de 15 profils à 42 000 évaluations chacune. Les 16 essais d’intégration avec serveurs simulés passent. Les deux points d’accès locaux d’Ollama et LM Studio ont refusé la connexion. Aucune mesure de qualité, de coût ou de vitesse sur un modèle réel ne peut être déduite de ces simulations. Aucun profil activé ni envoi GitHub.

## Reproduction depuis la racine extraite

Avec Python 3.12, les commandes suivantes permettent de vérifier les preuves et de relancer les contrôles. Le premier contrôle de transmission vérifie les résultats archivés. Les deux appels à mesure.py effectuent les essais de nouveau, avec génération simulée. Le premier chemin fourni après le nom du script sélectionne le dossier contenant le paquet Python.

```bash
python -I -B -S synchronisation/audit.py
python -I -B -S transmission/controle.py
python -I -B -S transmission/mesure.py src
python -I -B -S transmission/mesure.py src --ascii
python -I -B -S transmission/chat.py
python -I -B -S transmission/ponctuation.py
python -I -B -S transmission/origine.py
python -I -B -S synchronisation/fiabilite.py
python -I -B -S synchronisation/sonde.py
python -I -B -S contre_audit/sonde.py
python -I -B -S essai_mizan.py
python -I -B -S auto/verifier.py
```
