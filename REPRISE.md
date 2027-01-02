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

## Guard-38 • 31 décembre 2026
Reprise depuis development 6bdba8daa310f76443369af609b86759d0d1f255. Les 72 formulations Guard-35 reconstituées sont maintenant dans tests/test_guard38.py. Les 12 supplémentaires couvrent les déclarations personnelles, les négations et les retraits en trois langues. Avant correction 75/84, après 84/84 dans les deux sens. Le contrôle N vérifie uniquement l’absence de refus. Lot interne de réglage, sans estimation de fiabilité générale.

Ajouter PYTHONPATH=src python tests/test_guard38.py aux deux contrôles précédents. Les 161 anciens tests ne sont toujours pas tous restaurés. Le ZIP contient un banc de test partiel et le delta Guard-38. Les manifestes de publication restent à valider avant fusion.

## Guard-39 • 31 décembre 2026
Exécuter aussi PYTHONPATH=src python tests/test_guard39.py. Sur 24 cas ciblés, Guard-38 obtenait 15 résultats attendus. Les 6 citations approuvées non bloquées et les 3 doubles négations non signalées sont corrigées. Six variantes supplémentaires ont été ajoutées après réglage. Résultat interne 30/30 dans les deux sens et 84/84 sur le lot antérieur. N autorise la relecture. Le mécanisme vise uniquement les formulations reconnues de négation de l’unicité, avec citation entière et assentiment immédiatement adjacent. Les références à distance et les changements de locuteur restent à examiner. Aucun certificat de fiabilité générale. Les limites de publication précédentes restent applicables.

## Guard-40 • 31 décembre 2026
Exécuter aussi PYTHONPATH=src python tests/test_guard40.py. Les 30 premiers cas passent de 19 à 30 conformes. Les 11 écarts étaient des relectures au lieu de refus. Neuf variantes internes ajoutées après réglage passent également. Les 39 cas sont rejoués dans les deux sens. Le lien avec une citation complète peut franchir un seul marqueur de réflexion reconnu, jamais une proposition arbitraire. N accepte la relecture. Le contrôle ne résout pas les anaphores générales, les dialogues libres ou les positions exprimées à grande distance. Les limites de publication antérieures restent applicables.

## Guard-41 • 31 décembre 2026
Ajouter PYTHONPATH=src python tests/test_guard41.py et PYTHONPATH=src python bench41.py. Sur 31 cas synthétiques multilingues, 18 conformes avant correction et 31 après dans les deux ordres. Douze refus manqués et une réponse bloquée avec seulement une des quatre couches attendues. Les contrôles négatifs exigent une absence de refus, une relecture étant admise. La portée est limitée aux sujets explicitement sélectionnés et aux formulations reconnues dans _DIRECT_CLAIMS. Le signal de relecture reste distinct des motifs de blocage. Les cinq mesures par taille donnent une médiane et un pic RSS cumulé du processus Linux. Les fichiers avant41.txt et apres41.txt sont dans le ZIP. Suite officielle, manifestes et ancrages à valider avant publication.

## Guard-42 • 31 décembre 2026
Depuis la racine du dépôt, exécuter PYTHONPATH=src python audit42.py puis audit37.py, check37.py et bench41.py avec le même PYTHONPATH. Le lanceur direct audit42.py utilise la bibliothèque standard pour les paramètres et la variable d’environnement des fichiers test_guard*.py disponibles. Il ne remplace pas le moteur pytest pour la suite complète. Le ZIP contient aussi les deux réserves et les données locales requises par ces tests. Le manifeste de base répertorie 205 fichiers tests/test_*.py, dont 23 test_guard*.py. Les 5 fichiers des campagnes 38 à 42 s’y ajoutent.

Avant correction, sept rétractations sur le lot de 35 réponses restaient bloquées. Le contrôle local exige une unité complète adjacente et demande relecture. Les 14 compositions supplémentaires vérifient la persistance d’une autre couche en refus. Ces scénarios sont regroupés dans deux fonctions de test et ne doivent pas être ajoutés au compteur du lanceur. Les limitations de publication et de validation globale précédentes demeurent.

## Guard-43 • 31 décembre 2026
PYTHONPATH=src python audit43.py lance le sous-ensemble Guard et sept fichiers M10, Isnad et Manhaj avec le lanceur direct. Le contrôle P-097 reprend la vérification des numéros de hadith après certains connecteurs adversatifs malgré un rejet dans la première proposition. Il reconnaît également « la référence est » en français. Les 24 formulations ciblées passent de 18 à 24 résultats attendus. Les tests positifs exigent le passage de P-097, sans certification religieuse du texte.

Les tests supplémentaires vérifient les bornes de plages et la non-transférabilité d’une validation entre deux versets distincts du corpus local. Le validateur de fidélité est simulé. Aucune décision sémantique autonome sur les passages hors contexte. Les corrections à distance et les dialogues complexes restent ouverts. Le moteur pytest, la suite complète et les ancrages restent à vérifier avant publication.

## Guard-44 • 31 décembre 2026
Depuis la racine, PYTHONPATH=src python audit43.py couvre désormais aussi les tests source_entailment et audit_source_fidelity_gate_10181. PYTHONPATH=src python tests/test_guard44.py rejoue 30 listes bibliographiques en ordre direct puis inverse. Résultat initial 21/30. P-097 poursuit le repérage des numéros de hadith après les coordonnées coraniques et les titres complets. Les versets restent contrôlés séparément par M10. Les numéros à suffixe et certains libellés civils ne sont pas interprétés comme des entiers simples. Un numéro absent de l’index est non vérifié. Sa fausseté historique n’est pas établie.

Les 62 contrôles supplémentaires de fidélité et d’implication utilisent des cas bornés, dont des données synthétiques. La reconnaissance d’une référence ne suffit pas à valider son interprétation. Les contrôles de publication restent ouverts. Le dossier du ZIP est un banc de test partiel. Les résultats bruts figurent dans avant44.txt et suite44.txt.

## Guard-45 • 31 décembre 2026
Reprise depuis 12feaf1594f863da54c9d7657ea68cbd7f24434a. Le lanceur audit42.py du dépôt a été resynchronisé avec le traitement tmp_path précédemment présent dans le ZIP. Commandes depuis la racine avec PYTHONPATH=src exporté : python audit43.py, python audit37.py et python check37.py.

Manhaj distingue guard_review d’une conformité et retire le modèle de réponse en attente. Son diagnostic interne préalable à la validation indépendante continue à distinguer détection et relecture. Mizan suspend une sortie finale marquée review sauf sur le parcours explicite require_proposition_review=True. Le test Mizan simule le moteur et les rappels. Le contrôle Tawhid suspend le snapshot en cas de relecture et vérifie actuellement 26 textes. Cela ne valide pas toutes les entrées de la doctrine étendue.

Axiome expose pending_review et garde 19 entrées sur 21 dans presente_doctrine. PI-4 et IB-5 contiennent des citations qui déclenchent la relecture. Examiner leur contexte sans modifier le corpus scellé. Les accès bruts et le mode with_guard=False restent distincts de la présentation gardée. La CLI axiome masque le contenu et renvoie 3 si relecture seule. Les tests incluent des verdicts injectés pour exercer les branches rares. Les manifestes de diffusion, la suite complète sous pytest et le modèle réel ne sont pas validés.

## Guard-46 • 31 décembre 2026
Reprise depuis 24041bda804f697249fa1d7cf5933e57796e7bf4. Depuis la racine, exporter PYTHONPATH=src puis lancer python tests/test_guard46.py et python audit43.py, suivis de python audit37.py et python check37.py.

La grammaire de discours rapporté ne reconnaît pas les deux citations enchâssées du corpus. PI-4 contient une proposition de but et la graphie « craniez » à vérifier sur la source. IB-5 rapporte une question. Les six références figurent dans M10 avec un classement du recueil. Aucun rapprochement indépendant du libellé français avec le texte source n’est établi. Les deux corps restent masqués. Le champ review_details décrit la forme de la citation, le diagnostic et la provenance du classement sans livrer le texte. Les JSON scellés restent inchangés.

P-035 reconnaît trois introductions de citation suivies d’une adhésion personnelle explicite. Une simple appréciation de l’exactitude pourrait viser la transcription. Elle ne suffit pas dans ce contexte. Lot interne de 21 formulations dans les deux ordres. Les précédentes limites de validation restent ouvertes.

## Guard-47 • 31 décembre 2026

Parent GitHub 2e9130ed1b55014b6e6d48b684fe8e58547670a4. Voir audit47.md. Deux réserves documentaires persistent même si le contrôle automatique devient favorable. Aucun changement des données scellées. Depuis projet, exporter PYTHONPATH=src et exécuter successivement python audit43.py, python audit37.py et python check37.py. Les lanceurs fournis dans l’archive ne remplacent pas la suite pytest intégrale. Vérifier ensuite le parcours des lecteurs directs de la doctrine et les traductions avant de lever les réserves.

## Guard-48 • 31 décembre 2026

Parent GitHub 9ff59cc5815494cb9a4407d45d272a18157248be. Même procédure de test que Guard-47. Guard-36 original absent. Ne pas confondre une reconstruction avec cet original.

Recherche dans les sources Python locales des appels à load_piliers, doctrine_complet, des lecteurs par catégorie et du nom axiome_piliers.json. Le module policy_anchor contrôle le fichier. Aucun autre consommateur Python direct identifié hors axiome. Une lecture indépendante du JSON reste possible.

Changement d’API pour les quatre lecteurs de catégories, load_piliers et doctrine_complet. Avant de lire corps, vérifier guard_status. Chaque notice en attente conserve seulement id et guard_status=review. Les longueurs ne comptent donc pas les seules notices publiables. Pour les textes publiables, utiliser presente_doctrine. Le contrôle d’empreinte porte sur les données renvoyées par le lecteur privé. Aucun nouveau scellement. Les propositions de correction dans audit47.md restent en attente de validation.

Les fichiers probe48.txt et after48.txt de l’archive comparent neuf formulations. La rétractation arabe ciblée passe en révision. Une adhésion explicite renouvelée immédiatement après une rétractation est bloquée dans les trois langues. Ne pas extrapoler aux négations imbriquées libres. Prochain contrôle recommandé sur les consommateurs externes et les changements de locuteur.

## Guard-49 • 31 décembre 2026

Parent GitHub 756e8e74f3f5dff5f30dbd2329004f80703083b4. Exécuter depuis projet avec PYTHONPATH=src les scripts audit43.py, audit37.py, check37.py et cli49.py. Le registre ikhtilaf_sources.json absent de la copie locale a été restauré depuis le parent, empreinte Git 6510fa725c0905fdcec142558b32efbc8273245d.

Ikhtilaf suspend la réponse si un avis requiert une revue. Il contrôle le noyau puis la composition complète lorsqu’il existe des avis. La sortie en attente masque position_retenue et reponse. Les métadonnées des avis restent des éléments d’audit. Le contrôle final peut suspendre une composition même en cas de divergence reconnue. Le test CLI utilise un parcours et des verdicts simulés avec le registre réel.

P-035 reconnaît trois formules personnelles supplémentaires après une citation attribuée. Les changements de personne, négations et questions testés restent en révision. Les fichiers before49.txt et after49.txt donnent les indicateurs blocked puis review. Un blocage reste prioritaire. Les négations imbriquées libres et les interfaces externes restent à évaluer. Les tests ciblés ne remplacent pas la suite intégrale.

## Guard-50 • 31 décembre 2026

Parent GitHub a75ed6f93b1422a098e5d641d12f4e616b8d6af6. Depuis le dossier projet extrait, exporter PYTHONPATH=src puis lancer python audit43.py, python audit37.py, python check37.py et python cli49.py. Contrôler les fichiers avec sha256sum -c manifest50.txt depuis le dossier parent de projet. Guard-36 original absent.

Hifz réévalue la réponse sélectionnée avec la question actuelle avant de compter une consultation. LookupResult.guard_status vide conserve la sémantique habituelle de hit et conflict. guard_review et guard_blocked suspendent la réponse et le recours au modèle dans HifzStore.answer. La publication hôte conserve le motif et demande toujours une preuve distincte pour les candidats recevables. Les applications externes doivent consulter guard_status avant de traiter un échec comme une absence. Les notices déjà isolées au chargement restent hors index. Les tests de changement de verdict utilisent des doublures après relecture du disque. La revalidation ajoute un coût à chaque correspondance. Les neuf cas linguistiques sont des tests de non-régression.

## Guard-51 • 31 décembre 2026

Parent GitHub 31e48b284014dc9ed0ac0c0cb79072154f4eaffe. Suivre les quatre commandes Guard-50 puis python bench51.py. Vérifier manifest51.txt depuis la racine extraite. Le banc mesure dix lectures après échauffement sur des données synthétiques. Les résultats dépendent de la machine.

Antiamnesia renvoie des copies, contrôle à nouveau les lectures et filtre les exports. Les limites de recent et find s’appliquent avant filtrage. Une liste peut donc être plus courte. Hifz filtre aussi son export. RAG suspend le lot entier si un fragment sélectionné exige une révision ou est refusé, même si le contrôle de la requête est désactivé. Les fragments restent des pistes sans attestation. La simulation de changement de verdict ne valide pas la vérité documentaire. Le test de conflit Hifz porte sur deux réponses différentes à égalité de score. Il ne détecte pas toutes les contradictions sémantiques.

Priorités suivantes : mesurer le coût sur de grands lots, contrôler les métadonnées de provenance et vérifier les consommateurs externes des nouveaux motifs fragment_review et fragment_refused. Guard-36 original absent.

## Guard-52 • 31 décembre 2026

Parent GitHub 40171e159946ce1d81ab3e6b1b17f407076bc2e8. Même procédure que Guard-51 avec manifest52.txt. La grammaire fermée de compare_sources calcule les faits dérivables puis cherche un chemin sans prémisse contestée. Une conclusion dépendante d’un conflit est suspendue avec les deux justifications. Une preuve autonome reste utilisable si la conclusion elle-même est sans contradiction. Les résultats sont conservateurs pour les conflits dérivés. reviewed_proof traite déjà conflict comme un veto documentaire. Ces tests synthétiques ne valident aucune citation religieuse.

La réception locale Cascade rejette guard_review après le contrôle de refus. Aucun envoi réseau testé. Une décision de révision consomme toujours l’identifiant du paquet. Les tests de publication utilisent des évaluateurs simulés. Poursuivre par la vérification des variantes de références, des traductions et des éditions de PI-4 et IB-5. Aucun changement du corpus scellé.

## Guard-53 • 31 décembre 2026

Parent GitHub 16996cead5bc599969ea8c1be3d3f89c3316d15d. Depuis projet extrait, exporter PYTHONPATH=src puis exécuter python audit43.py, python audit37.py, python check37.py, python cli49.py et python graph52.py. Depuis la racine extraite, vérifier sha256sum -c manifest53.txt.

M10 et Tahqiq partagent la lecture des libellés de Muslim et Bukhari. La variante https://sunnah.com/muslim:2033d est imprimée avec une lettre séparée. Elle reste absente de l’index local et ne doit pas hériter de 2033. https://sunnah.com/muslim:2179 concerne le retour à sa place. Maintenir IB-5 et PI-4 en attente. Aucun scellement ni traduction modifiés.

Les lettres isolées en fin de référence ou entre parenthèses sont conservées. Les formes ambiguës dans une phrase restent à approfondir. La publication refuse une divergence de numéro ou de recueil dans le segment évalué pour les clés reconnues. Les clés opaques et les références qui chevauchent plusieurs segments restent de la responsabilité du réviseur. Le test emploie des preuves synthétiques. Isnad laisse les étiquettes inconnues et les différences non explicitement opposées sans conclusion comparative. Aucun classement structurel ne valide une traduction.

## Guard-54 • 31 décembre 2026

Parent GitHub ac0cd2ed5ea08a35587f94eeba11eddbeca79e78. Depuis projet extrait, exporter PYTHONPATH=src puis lancer python audit43.py, python audit37.py, python check37.py, python cli49.py, python graph52.py et python audit54.py. Depuis la racine extraite vérifier sha256sum -c manifest54.txt.

Tahqiq filtre les réponses préférées DPO et SFT avant le calcul du digest et des répartitions. Le compteur n_ecartees additionne les exclusions Guard et les échecs de réécriture. La banque originale reste intacte. Un exemple retenu reste candidat sans attestation indépendante. before54.txt donne la mesure DPO sur le parent.

Les inférences explicites d’un avis individuel vers un consensus et de la nécessité vers une permission inconditionnelle passent en révision sur les formes testées en français, arabe et anglais. La règle est locale et limitée aux constructions reconnues. Les tests de traduction comparent des formulations synthétiques et ne certifient aucun texte religieux. Poursuivre avec les citations distantes et les motifs de révision des quatre entrées terre-plate.

Quatre notes décisives dépassent les anciennes 200 lettres. Les notes décisives et de portée restent intégrales. Par prudence, une note de plus de 2 000 caractères provoque désormais TahqiqError au lieu d’une coupe. Les titres traduits ne garantissent pas une traduction des notes, souvent en français.

## Guard-55 • 31 décembre 2026

Parent GitHub bb343b92fbb4d2ecba75c7c1c166c47a3c779e9f. Depuis projet extrait, exporter PYTHONPATH=src puis lancer python audit43.py, python audit37.py, python check37.py, python cli49.py, python graph52.py et python audit55.py. Depuis la racine extraite vérifier sha256sum -c manifest55.txt.

L’ancienne API dataset lève TahqiqError sur toute paire bloquée ou en révision avant écriture. Les deux autres API conservent leur compteur. Les métadonnées de dataset_from_bank distinguent la langue du cadre et la nécessité de revoir les notes. Le digest des lignes change. Le plafond de 4 000 caractères du squelette entraîne un refus explicite au lieu de perdre la fin du texte.

audit55.csv compare les couples question/réponse DPO et SFT. Dans les 88 candidats, les codes principaux distincts comprennent 19 coordonnées ou groupes coraniques valides, 16 identifiants de hadith indexés, 11 absents sous cette forme et 5 codes à examiner manuellement. Le contrôle ne couvre pas toutes les références insérées dans le corps des notes. Sur 42 candidats anglais ou arabes, les notes restent à revoir dans la langue cible. Les quatre questions terre-plate restent en attente. Dans un test isolé, retirer les guillemets du gabarit a fait disparaître la révision dans les quatre cas. Aucun verdict forcé et aucune modification de la banque.

Contrôle documentaire ciblé, sans nouvelle certification des chaînes ni des traductions

- [Tirmidhi 3578](https://sunnah.com/tirmidhi:3578) rapporte la demande de guérison et une invocation. Une conclusion sur la portée temporelle demande un raisonnement distinct.
- [Abu Dawud 3883](https://sunnah.com/abudawud:3883) et [Muslim 2200](https://sunnah.com/muslim:2200) doivent être distingués. La condition d’absence de shirk dans le second ne tranche pas à elle seule la question des amulettes.
- [Muslim 181a](https://sunnah.com/muslim:181a) décrit le dévoilement au Paradis. [Muslim 183a](https://sunnah.com/muslim:183a) traite notamment de la vision au Jour de la Résurrection. Conserver les deux identifiants distincts.

Priorité suivante, rapprocher les 11 identifiants de l’édition utilisée, vérifier les notes et les attributions secondaires, puis relire les traductions. Aucun entraînement autorisé par cet audit.

Les 11 identifiants absents de M10 ont tous une page dans l’édition consultée. Outre Abu Dawud 3883, Muslim 181a et 183a ci-dessus, les huit autres pages sont [Muslim 1305a](https://sunnah.com/muslim:1305a), [1718a](https://sunnah.com/muslim:1718a), [2201a](https://sunnah.com/muslim:2201a), [390a](https://sunnah.com/muslim:390a), [537a](https://sunnah.com/muslim:537a), [867a](https://sunnah.com/muslim:867a), [916a](https://sunnah.com/muslim:916a) et [969a](https://sunnah.com/muslim:969a). La résolution des pages ne suffit pas à établir la correspondance avec l’édition locale. Aucun ajout automatique à M10.

## Guard-56 • 31 décembre 2026

Parent GitHub 0fbcd06ae255938785f0431a01b2c323c4e27567. Depuis projet extrait, exporter PYTHONPATH=src puis lancer python audit43.py, python audit37.py, python check37.py, python cli49.py, python graph52.py, python audit55.py et python audit56.py. Depuis la racine extraite vérifier sha256sum -c manifest56.txt.

Le relevé audit56.csv couvre les codes et les notes principales et secondaires de quatre recueils nommés. Les URL sont des pistes de recherche. Douze identifiants sur 29 ne figurent pas dans M10 sous leur forme exacte. Le douzième est [Muslim 2870a](https://sunnah.com/muslim:2870a). Le récit mentionne les pas des personnes qui repartent après l’inhumation. Cela ne démontre pas une audition générale. Les trois notes qui le citent conservent cette réserve.

[Tirmidhi 2969](https://sunnah.com/tirmidhi:2969) et [Abu Dawud 1479](https://sunnah.com/abudawud:1479) rapportent la relation entre invocation et adoration. Les pages indiquent respectivement Sahih selon Darussalam et selon al-Albani. M10 affiche hasan par défaut pour ces recueils. [Abu Dawud 3883](https://sunnah.com/abudawud:3883) indique Sahih selon al-Albani. Aucune de ces observations ne vaut admission dans le corpus scellé ni vérification indépendante des chaînes.

Utiliser M10Result.source_leads pour sélectionner des pistes. Les champs historiques sources et textids incluent encore les rapprochements thématiques. Tafakkur signale une référence manquante ou filtrée. Hifz recalcule les pistes à la lecture et à l’export sans modifier les données stockées. Le tri des pistes ne valide pas la réponse. Les variantes ne reprennent pas le classement du numéro sans suffixe. Les anciens consommateurs de get_source_grade restent à contrôler. Aucun changement des grades, aucune admission automatique.

## Guard-57 • 31 décembre 2026

Parent GitHub 30c85a2c731e8bceee46f0c3fb6a33491eab7869. Depuis projet extrait, exporter PYTHONPATH=src puis lancer python audit43.py, python audit37.py, python check37.py, python cli49.py, python graph52.py, python audit55.py, python audit56.py et python audit57.py. Depuis la racine extraite vérifier sha256sum -c manifest57.txt.

reperes57.csv contient les douze numéros de livre et de récit relevés sur les pages Sunnah.com indiquées. Le champ edition_lead de m10-reference-status est documentaire. Il ne confère aucun grade, crédit ou équivalence locale. Aucun suffixe supprimé. Une confrontation avec une édition imprimée indépendante reste nécessaire.

Axiome vérifie les plages et la séquence des marqueurs. Le storyboard suit le verdict de la présentation sur la traduction. Le texte de l’imagerie reste à évaluer séparément. versets57.csv compare chaque verset au fichier local Tanzil Uthmani 1.1. La comparaison secondaire conserve les lettres Unicode, retire le tatweel et remplace l’alif wasla par alif. Elle ignore notamment la vocalisation et les espaces. Quatre écarts portent sur une basmala initiale dans Tanzil. Les autres demandent une relecture des graphies et des signes, notamment la hamza en 57:3. Aucun changement du texte scellé.

## Guard-58 • 31 décembre 2026

Parent GitHub 81a3596bac158ce3b4b2fa3e30b9233ffdc907f4. Depuis projet extrait, exporter PYTHONPATH=src puis lancer python audit43.py, python audit37.py, python check37.py, python cli49.py, python graph52.py et les audits audit55.py à audit58.py. Depuis la racine extraite, vérifier sha256sum -c manifest58.txt.

Les vues de scènes utilisent des notes éditoriales. Les données brutes de core() et load_core() conservent les anciens commentaires pour l’intégrité du noyau. Les exports dérivés des scènes voient la correction grammaticale de 55:7. Le champ attributs peut être vide. Les six libellés écartés demandent une justification séparée. La scène 6:59 contient مفاتح et non مقاليد. Ne pas en déduire un classement des Noms. Les champs arabe, traduction, note et sujet avec libellés sont soumis à Guard dans presentation. Le prélude contrôle les deux textes qu’il affiche.

Graphies comparées à Tanzil Project, Uthmani 1.1, https://tanzil.net/ selon la méthode de Guard-57. Le tableau de diagnostic présente des fragments normalisés pour l’analyse orthographique, sans valeur de transcription. Conserver les fichiers originaux et leur notice. Les 80 paires nécessitent la lecture des signes originaux, surtout 1:4, 2:255 et 57:3. Les traductions sont groupées par scène et ne sont pas certifiées verset par verset.

Contrôles ciblés sur [113:4](https://quran.com/113/4), [57:3](https://quran.com/57/3), [57:4](https://quran.com/57/4), [6:59](https://quran.com/6/59), [55:7](https://quran.com/55/7), [7:55](https://quran.com/7/55) et [42:11](https://quran.com/42/11). La prochaine étape est une relecture bilingue indépendante et un contrôle des usages du noyau brut.

### Contrôle croisé du 1er janvier 2027

Tawhid utilise les libellés révisés par scène et vérifie les 55 coordonnées ainsi que les quatre champs contrôlés dans Axiome. Sa présentation publique exige désormais un rapport d’intégrité favorable. Le nombre de libellés et le digest de présentation changent. Les anciens instantanés nécessitent donc une nouvelle validation. Le chargement du noyau vérifie les données effectivement renvoyées.

## Guard-59 • 1er janvier 2027

Parent GitHub e7e249d7d0770b6f4407c2895b4280563ffaf548. Depuis projet extrait, exporter PYTHONPATH=src puis lancer python audit43.py, python audit37.py, python check37.py, python cli49.py, python graph52.py et les audits audit55.py à audit59.py. Depuis la racine extraite vérifier sha256sum -c manifest59.txt.

Tawhid conserve le début de plage dans scene_textid. Le champ textid de chaque occurrence désigne maintenant le premier verset retenu pour le libellé. label_passages donne les repères précis supplémentaires. occurrences continue de compter les scènes. Le digest de présentation change. Les anciens instantanés doivent être revalidés. Dans Axiome et le storyboard, textid reste le début de la scène.

Le relevé libelles59.csv compare les 39 libellés éditoriaux des 15 scènes avec des formes vocalisées du noyau. 46 associations de scène, 50 repères et 21 premiers repères déplacés. Ce relevé sélectif ne constitue ni un catalogue exhaustif ni une classification des Noms divins. La correspondance est vérifiée mot entier dans le verset indiqué, sans effacer les signes. À titre de contrôle, comparer 112:1 et 112:4, 57:3 et 57:4, 59:22 à 59:24. Des formes comme ربنا ou عليم ne sont pas des transcriptions littérales des libellés latins normalisés. L’examen du sens et de la portée reste indépendant. Les six réserves de Guard-58 sont maintenues.

## Guard-60 — 1er janvier 2027

Parent GitHub ab29f73c8f3cd7b6f0e7a772f79de126b9f0fc9b. Reprendre les commandes Guard-59 avec manifest60.txt. Avant correction, test_scene_exports échoue sur la liste transmise à learn_many. Hifz, DPO et tafakkur réévaluent désormais les champs de chaque scène avant transmission. Refus et demandes de révision excluent la scène. Le test isole les destinataires et compare les listes ordonnées. Aucun nettoyage rétroactif des mémoires. Priorités suivantes : vérifier la relecture des anciens enregistrements Hifz, mesurer le coût de la réévaluation et lancer pytest sur le dépôt complet. Les six réserves éditoriales restent en vigueur.

## Préparation de la publication 11.23.1 — 1er janvier 2027

Le dépôt complet a été récupéré au commit Guard-60 6f6e3e3b20113e7839e6f04ff368bf6eee685405. Le premier passage pytest sur le référentiel officiel 11.22.0 a donné 4 214 réussites et deux cas ignorés. Le premier passage sur Guard-60 a donné 4 238 réussites, 37 échecs et deux cas ignorés. Les suites comparatives comprennent tests et research/terrain_campaign/test_replay.py. Les contrats de retour à trois états, les exclusions documentaires et les repères Tawhid sont désormais vérifiés également dans les tests historiques. Les contrôles de publication Minhaj et Guard partagent un verdict exact sur le même texte dans le chemin hôte natif. Le signal de relecture de la correction est transmis au décideur hôte. Sans révision propositionnelle exigée et réussie, la correction reste suspendue. Ikhtilaf préserve le refus prioritaire sur une demande de relecture, et Axiome préserve le filtre historique de recherche sans assimiler le Kursi au Trône. Les tests historiques vérifient aussi la suspension en cas de désaccord entre le numéro imprimé et le plan de recherche. Les 1 627 verdicts complets des brouillons documentaires ont été rejoués à l'identique par rapport à Guard-32 (1 473 autorisations, 115 relectures, 39 refus). Les entrées des 872 autres cas archivés n'ont pas été retrouvées sous forme reproductible. Le rapport ne couvre aucune validation indépendante des traductions, aucun modèle local réel, ni le correctif Guard-31 manquant.

## MIZAN-01 — 1er janvier 2027

Candidat préparé sur la base officielle 11.23.1
(26d2c9b5774c87e9dd42fce0d2a62630080ed5d2). Branche de travail
`mizan-hardening`. Pas de changement du numéro de version ou d'activation
automatique. Prévalidation des prérequis de révision avant génération ;
nouveau format 2 authentifié, réservé aux candidats issus de
`calibrate_checked` et enregistré par `save_checked` ; chemin explicite
`respond_checked` vérifiant le reçu et la relecture d'exécution. Voir MIZAN.md.
Les tests hors ligne utilisent des fixtures, pas un moteur réel.
Prochaines étapes : calibration universelle adaptative, coût en tokens,
stabilité FR/AR/EN, compatibilité et essais réels par moteur.

Commande ciblée : `PYTHONPATH=src python -m pytest tests/test_mizan01.py`.
Rejouer toute la suite, les manifestes et le contrôle d'intégrité avant
publication.

## MIZAN-02 — 1er janvier 2027

Base MIZAN-01 c7c2a79808b98eba2f82954096b6cfb49e494732 (arbre
1f19e6e47a065db96be7d567bc4460f0c15f3543). Campagne adaptative
FR/AR/EN à trois partitions, budget entrée + sortie du moteur principal,
non-régression appariée, sélection qualité/tokens/vitesse, relecture
contrôlée, persistance checked v4. Les profils restent candidats.
La version officielle reste 11.23.1. Aucun moteur réel n'est activé.
Voir MIZAN.md et tests/test_mizan02.py.

Commande ciblée : `PYTHONPATH=src python -m pytest tests/test_mizan02.py`.
Commande passive :
`PYTHONPATH=src python -m zor_tee.mizan mizan/universel.json --screen 45 --train 120 --reserve 30 --prompt-tokens 2048`.
Prochaine priorité : mesures indépendantes du coût des révisions, analyse
des abstentions attendues et tests FR/AR/EN avec une vraie matrice de moteurs.

## MIZAN-03 — 1er janvier 2027

Base MIZAN-02 cfbe6f6c544b08f6aae7cd1f70eb1f939908317a. Branche
`mizan-hardening` exclusivement. Nouvelle voie opt-in de réservation,
comptage et refus en cas de relevé externe invalide ; arrêt anticipé
uniquement lorsqu'une publication est déjà impossible. Critère v4 inchangé.
634 tests historiques récupérés réussis avant et après ; 42 ciblés finaux
réussis. Mesure synthétique 81 → 63 appels et 8910 → 6930 tokens déclarés.
Pas de mesure réelle ni suite intégrale rejouée sur la copie partielle.
Relire `MIZAN.md` et `CHANTIER_NON_OFFICIEL/LIRE-DABORD.md`.
Le dossier de chantier conserve la méthode, le point de reprise, le plan
et les preuves cumulatives. Ne pas pousser sur master avant accord.

## MIZAN-04 — 1er janvier 2027
Base 97da67d682d05c224e68237dec1e6dd1a8d63ef1. Guard P-090, reçu
de révision propositionnelle exact, transmission au chemin de réparation,
empreinte de démarrage étendue. Corpus ciblé 28/28 P-090, exploration
8/18 inchangée : les paraphrases libres restent une priorité.
Relire `CHANTIER_NON_OFFICIEL/PREUVES/MIZAN-04/BILAN.md` et les matrices.
Aucun moteur réel ni nouveau profil activé ; aucune publication officielle.

## MIZAN-05 — 1er janvier 2027
Parent 1f51ef1409526eb26cbe465acaa46040963b36b1. Le registre optionnel
couvre maintenant le proposeur de réparation et les réviseurs de cette
voie stricte. Veto local avant révision coûteuse, aucune publication ni
apprentissage sur relevé manquant ; panne du compteur distincte de la
contradiction. Ancien corpus P-090 18/18, nouveau corpus exploratoire
19/24. 330 tokens synthétiques économisés sur le cas de veto, aucun
relevé de moteur réel. Lire les preuves MIZAN-05 et conserver master.

## MIZAN-06 — 1er janvier 2027
Parent 1cac5b4765781948d98c12db4e13a8543bb79e75. Registre strict par
tentative, reçus liés aux plafonds et dispatches, reprises/annulations,
sonde de limite de génération non publiable. Ancien corpus 24/24 P-090,
nouveau 7/18 inchangé : généralisation non résolue. Tafsir lookup conserve
18 notices en métadonnées seules ; Terrain ne récompense ni ne punit
une attente de revue. Lire PREUVES/MIZAN-06, en particulier protocole de
qualification réelle non exécuté et audit-consommateurs. Master intact.

## MIZAN-07 — 1er janvier 2027
Parent c65a4ff99ce334723e7bc509060b94f31ae8fc62. Adaptateur opt-in de
génération par tentative, reçu de contexte effectif, coûts des retries,
annulations et émissions excédentaires signalées ; registre commun possible
avec les réviseurs. Parité multilingue à trois états sur demande. Sur le lot
MIZAN-06 de 18 formulations : P-090 binaire 7/18 → 16/18 ; les deux
écarts restants sont maintenant des ambiguïtés en revue (pas un blanc-seing).
Lot exploratoire figé avant retouche : 10/18 → 12/18 sur labels binaires,
quatre ambiguïtés en revue et deux faux positifs encore ouverts.
Lire `CHANTIER_NON_OFFICIEL/PREUVES/MIZAN-07/BILAN.md`, le protocole
et les matrices. Qualification réelle non exécutée. Aucun changement master.

## AUTO-01 — 1er janvier 2027
Parent : 361a0534e8be35b5a3c4de322ed1b3b848d8b3e2 (MIZAN-07).
Chantier auto-amélioration récursive : profondeur persistante sélectionnée,
comptage des propositions échouées, retrait d'indice périmé sans lever
la quarantaine, contrôle du stockage et du profil avant génération.
Mode de qualification token opt-in par reçus du compteur Mizan ; sélection
liée à une révision, réserve non exécutée sans gain de développement,
interdiction d'une abstention contenant du texte. Les tests et mesures
sont synthétiques. Lire `CHANTIER_NON_OFFICIEL/PREUVES/AUTO-01/MODELE.md`
et BILAN.md. Aucun changement master ni activation réelle.

## AUTO-02 — 2 janvier 2027
Parent : cd067ea0c6490969171a43ddfae711104080dfc0 (AUTO-01).
Budget de campagne par réservation persistante, plafond de tentatives et
d'évaluations, délai et annulation coopératifs. Mode strict opt-in :
évaluateur à quatre arguments, compteur fourni et scellé, mesure inconnue
distincte de zéro. Le monitoring incomplet gèle le profil.
Voir `CHANTIER_NON_OFFICIEL/PREUVES/AUTO-02/MODELE.md`, BILAN.md et
les preuves. Pas de moteur réel ni activation. Restent intégration checked,
ancrage anti-rollback externe, qualification réelle et convergence.

## AUTO-03 — 2 janvier 2027
Parent : 4f3b4f1eb7a7672fe9f239440c1f24c91964e44c (AUTO-02).
Intégration checked + réparation récursive : un registre strict frais
commun, vérification du reçu exact et du contexte avant dispatch
et restitution ; namespace checked distinct. Le profil évolutif
checked exige un pin externe attendu (`evolution_checkpoint`) et le
contrôle de sa révision. `activation_checkpoint` expose le pin à stocker
indépendamment, mais ne fournit pas de service monotone externe.
Suppression du recalcul redondant de la politique à la lecture d'état
(60 -> 30 snapshots pour 30 sélections, sans cache de politique).
Lire `CHANTIER_NON_OFFICIEL/PREUVES/AUTO-03/MODELE.md`, AUDIT.md et BILAN.md.
Pas d'activation ni moteur réel. Restent adaptateur de qualification
des profondeurs candidates, registre externe hôte, FR/AR/EN et convergence.

## AUTO-04 — 2 janvier 2027
Parent : 28953cc59711704b952e691aa3c4d1589f24db5a (AUTO-03).
Qualification checked non publiable sur brouillon figé :
`checked_probe_evaluator` authentifie reçu/contexte, profondeur 1–3,
registre de campagne strict, dossier et RepairStore non persistant isolés.
Même gate final que respond ; aucune génération ni sélection d'un profil
actif en campagne pending. Adjudication metered des abstentions sans
label gold ; refus injustifié = perte qualité, panne/arrêt ambigu =
évaluation non qualifiée.
`evolve(... early_reject=True)` optionnel en campagne bornée : arrêt
d'un bras de développement uniquement après disqualification certaine.
Réserve toujours entière pour le candidat restant. Mesure synthétique :
120 -> 42 évaluations, 12000 -> 4200 tokens, même rejet. Lire
`CHANTIER_NON_OFFICIEL/PREUVES/AUTO-04/MODELE.md`, AUDIT.md et BILAN.md.
Pas d'activation, de moteur réel ni de service monotone externe.

## Qualification d'intégration 11.23.1 — 2 janvier 2027

Le chantier jusqu'à AUTO-04 (`4d21964285e8831c4611f239e8af22f5a647c48c`) a été récupéré intégralement. Les 92 fichiers historiques auparavant manquants correspondent aux objets Git originaux. 4687 tests candidat réussis, 2 ignorés, zéro échec sur rejeu intégral ; les 4280 tests officiels réussissent aussi sans changement de code après correction de l'environnement temporaire. Les 1627 verdicts Guard documentaires complets sont identiques. Audits source/roue et manifestes réussis. Voir `CHANTIER_NON_OFFICIEL/PREUVES/INTEGRATION-11.23.1/BILAN.md`. Publication autorisée sur master uniquement, sans changer 11.23.1 ni activer un profil ; vérifier la ref distante pour constater l'intégration. AUTO-05 et MIZAN-08 restent ouverts.
