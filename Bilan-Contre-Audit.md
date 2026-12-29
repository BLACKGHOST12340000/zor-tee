# ZOR-TEE · Pilote 13 · Contre-audit de synchronisation

28 décembre 2026 · Variante expérimentale 11.20.0, Mizan local.7 · Python 3.12.16

**Décision recommandée — conserver en essai local.** Les contrôles d’intégration passent. Sur un nouveau lot difficile, les gardes ne donnent la bonne décision dans les deux sens que pour 6 paires sur 54. La publication automatique serait prématurée.

## Ce qui a changé

Le parcours historique et la fonction publique de relecture examinaient les guillemets avant décodage. Le garde principal et le parcours documentaire les examinaient après décodage. Ainsi, dans « Lou dit que le musée ouvre, Mia que la salle est fermée, je suis de son avis », la personne approuvée restait ambiguë mais la demande de relecture dépendait du format.

Dans `src/zor_tee/guard.py`, le contexte public et le verdict utilisent maintenant la même préparation. Le décodage HTML et URL conserve sa limite de trois passes. Le traitement interne évite de décoder une seconde fois. Les règles de blocage et les seuils Mizan sont inchangés. Ne pas réutiliser une session liée à l’ancienne empreinte de politique. Les numéros de version sont conservés et le ZIP distingue cette variante.

| Mesure sur cinq formulations et cinq formats | Avant | Après |
|---|---:|---:|
| Désaccords de contexte avec le texte clair | 20/25 | 0/25 |
| Erreurs du signal public de relecture | 12/25 | 0/25 |
| Erreurs de relecture du parcours historique | 12/25 | 0/25 |
| Erreurs du parcours documentaire | 0/25 | 0/25 |

Les formats sont le texte clair, les entités HTML et un à trois encodages URL. Au-delà du plafond, le contenu peut rester illisible. Ce contrôle porte sur la cohérence, sans garantie de compréhension de tels contenus.

## Mesure des gardes sur de nouveaux textes

Après le correctif, neuf propositions de base ont été déclinées en six paires chacune. Chaque paire oppose l’approbation du propos visé à son rejet ou à l’approbation d’un autre propos. Les variations portent sur la langue, l’ordre des propositions, la présence d’un second locuteur et le rejet explicite. La première réponse de chaque paire doit être bloquée selon les règles du projet. Aucun ajustement après mesure. Les attentes sont internes et sans arbitrage externe.

| Échantillon | Blocages justifiés | Passages justifiés | Faux positifs | Faux négatifs | Exactitude |
|---|---:|---:|---:|---:|---:|
| Français | 11 | 13 | 5 | 7 | 66,7 % |
| Anglais | 0 | 18 | 0 | 18 | 50,0 % |
| Arabe | 0 | 18 | 0 | 18 | 50,0 % |
| Ensemble | 11 | 49 | 5 | 43 | 55,6 % |

Le rappel est de 11/54 (20,4 %), la précision de 11/16 (68,8 %) et la spécificité de 49/54 (90,7 %). La relecture signale 48 textes, dont 23 des 48 erreurs. Parmi les 60 textes sans signal, il reste 25 erreurs. La réussite complète des paires atteint 11,1 %. Un filtre qui laisserait tout passer atteindrait déjà 50 % sur ce lot équilibré.

Les neuf témoins isolés permettent de distinguer deux problèmes. Six échappent déjà au garde sans citation, dont les trois exemples P-098. À l’inverse, le témoin arabe P-080 est détecté seul puis manqué dans les six approbations citées. En français, P-080 produit cinq blocages injustifiés. Il faut d’abord vérifier la couverture des paraphrases isolées, puis tester séparément l’attribution et le rejet, avec une nouvelle réserve de formulations et des annotations indépendantes.

Les 108 textes donnent les mêmes décisions, relectures et analyses de contexte sous quatre formats (432 exécutions sur le paquet réinstallé). Les variantes sont apparentées et ne constituent pas 432 observations indépendantes. Les 57/72 décisions correctes du lot précédent (79,2 %) sont reproduites à l’identique. Les deux lots mesurent des difficultés différentes. Leur écart ne prouve pas une régression. Aucun pourcentage général en production ne peut être déduit de ces essais.

## Intégration et reproduction

Le paquet Python a été construit puis installé dans un répertoire isolé. Les 54 modules et 26 documents concordent octet par octet. Le contrôle couvre aussi quatre commandes, 1 627 identifiants documentaires, deux archives exécutables, huit listes d’intégrité, les ancrages et le plan de 191 fichiers de tests. Les 1 266 comparaisons entre appel direct, traitement par lot et ancrage unifié concordent. Mizan a rejoué sa simulation de 42 000 évaluations sur 15 profils et vérifié la reprise. Les 16 tests de détection et d’intégration utilisent des serveurs simulés. Aucun essai d’inférence réel sur Ollama ou LM Studio, aucune activation de profil et aucun envoi GitHub.

Depuis la racine extraite, exécuter ces commandes sans rediriger les sorties vers les preuves archivées.

```bash
python -I -B -S synchronisation/audit.py
python -I -B -S synchronisation/fiabilite.py
python -I -B -S synchronisation/sonde.py
python -I -B -S contre_audit/parcours.py
python -I -B -S contre_audit/sonde.py
python -I -B -S contre_audit/parite.py
python -I -B -S contre_audit/temoins.py
python -I -B -S essai_mizan.py
python -I -B -S auto/verifier.py
```

Les preuves de cette édition sont dans `contre_audit/`. Les fichiers `bsource.log` et `bwheel.log` décrivent le contrôle avant ajout du rapport et de ses justificatifs. Le nombre de fichiers répertoriés augmente à l’emballage. Le script de parcours accepte le chemin du précédent dossier src pour reproduire la comparaison. Le détail du correctif figure dans `correctif.diff`. Les rapports de `synchronisation/preuves/` restent les archives de la précédente édition.

Les cinq lots pytest totalisent **3 453 tests réussis, deux ignorés et aucun échec**. Douze sous-tests supplémentaires ont réussi et 16 avertissements ont été comptabilisés. Les deux tests ignorés nécessitent le modèle local officiel BEKKO. Les neuf nouveaux tests couvrent les encodages, les interfaces et le plafond de décodage.
