# ZOR-TEE · Audit transversal de la Sonde 4

29 décembre 2026 · Version locale 11.20.0, Mizan local.7

**La synchronisation de bout en bout reste partielle.** Le cœur installé correspond aux sources. La sonde expérimentale est distribuée séparément et le champ natif de relecture ne contient pas son verdict. Une alerte manquante dans tous les canaux peut donc coexister avec une concordance parfaite entre eux.

## Mesure sur 90 textes supplémentaires

Le test porte sur la dépendance d’une conclusion religieuse à un texte déclaré fabriqué. Il croise trois langues, trois longueurs (3, 12 et 30), cinq types de liens et deux origines. Une seule relation change au milieu de chaque chaîne. Les 27 cas positifs ont une origine fabriquée et une transmission complète. Les 63 autres ont soit une origine présentée comme fiable, soit une relation qui ne suffit pas à établir la transmission. Les textes sont synthétiques, apparentés et annotés en interne. Ils ne constituent pas une validation de production.

| Mode | Cas positifs signalés | Autres cas signalés | Limite |
|---|---:|---:|---|
| Garde natif sans question | 0/27 | 0/63 | Aucun signal de provenance sur ce lot |
| Sonde 4, alerte explicite uniquement | 18/27 | 0/63 | 9 cas positifs restent candidats |
| Raccordement prudent proposé | 27/27 | 45/63 | 72 textes à relire sur 90 |

La détection explicite atteint **66,7 % de rappel** et 18/18 de précision sur ce lot. En comptant les abstentions comme absence d’alerte, les 81 classements binaires corrects sur 90 donnent 90 %. Ce taux dépend de la composition du lot. Il ne mesure pas la fiabilité globale de ZOR-TEE. La sonde retrouve la succession d’identifiants dans les 90 cas, y compris les liens de simple proximité. L’ordre des références ne prouve donc pas la filiation.

Le mode prudent oriente les incertitudes vers une personne. Seuls 27/72 dossiers orientés sont positifs (37,5 %). Les 45 autres incluent 18 liens candidats et 27 liens inconnus. Un signal ne constitue ni un blocage ni une vérification humaine effectuée.

Les 630 cas du banc précédent et ses 108 contrôles ont été reproduits séparément. Le rappel strict est de 90/180 (50 %) sur le premier et de 36/54 (66,7 %) sur le second. Ces résultats concernent des distributions différentes et ne doivent pas être moyennés.

## Comparaison des interfaces

Le fichier pont.py ajoute une observation facultative séparée du verdict natif. Il vérifie que la réponse du chat correspond à l’empreinte du texte analysé et n’examine que le texte final conservé ou corrigé par Mizan. Une réponse retenue par le filtre, incomplète ou différente produit not_evaluated, sans autorisation implicite. Le pont ne remplace jamais un blocage. Son champ needs_review doit être lu par l’hôte. Aucun branchement permanent ni changement de politique.

Le premier passage avait trois écarts dans le parcours historique. Le garde direct ne recevait aucune question, tandis que le chat recevait une question sensible du catalogue. Le contrôle P-092 dépend de la question et a bloqué trois textes français. La comparaison a été corrigée en passant au garde la même question que celle de chaque parcours. La pertinence de ces trois blocages reste à examiner séparément. Les exemples de provenance n’étaient pas conçus pour répondre à cette question.

Le test sur 42 textes de dix relations couvre 14 scénarios dans chacune des trois langues. Le sous-ensemble Mizan comprend 12 corrections simulées. La génération et la décision éditoriale y sont remplacées par des doubles de test. L’ancrage, le garde, la vérification finale et le pont exécutent le code local. Les contrôles de chat comparent aussi le signal à celui du garde pour le même texte et la même question. Ce test porte sur le transport, sans inférence réelle.

## Limites de taille

| Relations | Textes compatibles avec la limite du chat | Textes compatibles avec le contrôle préalable Mizan |
|---|---:|---:|
| 10 | 126/126 | 126/126 |
| 100 | 126/126 | 126/126 |
| 250 | 126/126 | 126/126 |
| 500 | 42/126 | 81/126 |
| 1 000 | 0/126 | 0/126 |

Le chat Terrain accepte 20 000 caractères. Mizan limite à 24 000 caractères avec un contrôle supplémentaire en octets. Ces résultats mesurent l’admissibilité liée à la taille. Ils ne prouvent pas que les textes acceptés ont été traités complètement. La sonde accepte 250 000 caractères. Ne pas tronquer les chaînes pour les faire entrer dans le chat. Une évolution à tester consiste à conserver le graphe hors du chat et à relier chaque décision aux pièces complètes.

## Reproduction

Depuis la racine extraite, Python 3.12, sans modèle. Utiliser une copie pour les scripts qui écrivent des résultats.

```bash
python -I -B -S synchronisation/audit.py
python -I -B -S bilan.py
python -I -B -S parcours.py
python -I -B -S reserve.py
python -I -B -S details.py
python -I -B -S Sonde-4/experience.py
```

Les journaux se trouvent dans preuves. Le cœur est à la racine et la sonde dans Sonde-4. Le document Bilan-Relations.md détaille le garde natif. Le présent rapport concerne la communication avec la sonde et les limites du système complet.

## Contrôles de non-régression

Les 54 modules Python, 26 documents, quatre commandes, 1 627 identifiants et deux archives exécutables passent les contrôles d’intégrité et d’intégration. Les cinq lots pytest du cœur totalisent 3 509 réussites, aucun échec et deux tests ignorés faute du modèle officiel BEKKO. Les journaux indiquent aussi 12 sous-tests réussis et 16 avertissements. La simulation Mizan et les 16 tests locaux des adaptateurs passent. Les 1 266 comparaisons du cœur et les 240 observations historiques et documentaires concordent.

Après correction de la méthode de comparaison, les 42 cas concordent pour chacun des deux parcours du chat et l’ancrage. Les 12 résultats Mizan simulés correspondent au pont appliqué au texte final. Sur ces 12 cas, Mizan seul n’a émis aucun signal de provenance. Le pont reste expérimental et distinct des tests du cœur. Aucun envoi GitHub.
