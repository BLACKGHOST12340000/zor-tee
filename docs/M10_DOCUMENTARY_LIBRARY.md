# M10 : bibliothèque documentaire arabe (lots 1–4)

**État actuel : 36 ouvrages, 279 fichiers identifiés, 137 503 pages physiques, 83 fiches.** Le registre est un catalogue documentaire, non une indexation intégrale des PDF ni une admission active. Pour les hôtes et LLM, suivre [l’ordre de lecture](LLM_READING_ORDER.md). Les fichiers PDF externes doivent être identifiés par la paire `book_id/file` : le nom seul n’est pas unique. La liste des lots ci-dessous est historique.

## Lot 1 – création du catalogue

Ce lot introduit un catalogue local consultable indépendamment du registre
actif M10. Il contient neuf notices d'ouvrages, les empreintes des 36 fichiers
PDF identifiés lors de l'acquisition, et 83 fiches de revue de référence
(dont les 80 références manquantes signalées lors de l'audit).

```sh
python -m zor_tee.cli m10-library
python -m zor_tee.cli m10-evidence bukhari:2856
python -m zor_tee.cli m10-evidence abudawud:1573
```

L'empreinte du fichier JSON est épinglée dans M10 et dans l'ancrage de politique.
Le registre ne contient ni scans, ni textes numériques reproduits, ni décisions
d'attestation indépendantes. Les coordonnées bibliographiques et les constats
de revue sont des pistes vérifiables ; les empreintes identifient les éditions
consultées, elles ne certifient pas leur contenu religieux.

- Les 76 suffixes Muslim sont des candidats dont le découpage imprimé et la
  revue indépendante doivent être confirmés.
- Muslim 963a/963b restent liés au groupe de récits ; aucun alias implicite.
- Abu Dawud 1573 et 4403 restent hors du registre actif : appréciations
  divergentes, distinction entre degré du hadith et degré de son isnad.
- Bukhari 2856 : localisation documentaire d'une référence déjà indexée.
- Tirmidhi 3070 : athar et divergences documentés, pas de nouveau grade.
- Muslim 30b : candidat supplémentaire, pas de nouveau grade.

Aucune modification de `m10_corpus.json`, du whitelist overlay, des grades,
des questions Terrain, des crédits ou des règles Guard. Aucun import automatique,
aucune approbation par identité de recueil. Les prochains lots pourront ajouter
des notices et des preuves référencées sous la même séparation. Une intégration
au registre actif nécessite une décision de confiance explicite sur chaque
référence, après contrôle du texte, de l'édition et du degré.

## Lot 2

Treize notices supplémentaires, dont Kashf ash-Shubuhat, Tahdhib al-Kamal,
Tadhhib Tahdhib al-Kamal, les deux Kitab at-Tawhid d'Ibn Khuzayma et
Ibn Mandah, As-Sunna, Ash-Sharia, Sharh Usul Itiqad Ahl as-Sunna,
Al-Asma was-Sifat, Al-Aqida al-Wasitiyya, Fath al-Majid, Sharh Kitab
at-Tawhid d'Ibn Baz et As-Silsila as-Sahiha. Les deux éditions manquantes
d'Ibn Uthaymin ne sont pas simulées.

Le catalogue comprend maintenant 22 ouvrages et 110 empreintes de fichiers,
et conserve les 83 références du premier lot. Les 12 références Muslim
prioritaires liées aux dossiers Terrain sont localisées dans le fac-similé
Al-Awqaf, avec le numéro individuel de cette édition. Dix correspondances
visuelles de chaîne et récit sont documentées (pas de certification lettre
à lettre ni de revue indépendante). Deux différences sont signalées :
977a (mot supplémentaire dans le texte imprimé) et 2699b (formulation
de l'isnad à distinguer, omission de la mention de l'aide au débiteur).
Le texte intégral et les commentaires éditoriaux ne sont pas reproduits.

Ces douze fiches restent des candidats, distincts du registre actif et des
grades. Les 66 autres références Muslim initiales restent en revue, dont
963a/963b qui doivent toujours être distinguées. Le candidat additionnel
30b n'est pas qualifié par ce lot. Aucun crédit ou admission n'est déclenché.

## Lot 3

Douze dernières notices déjà acquises : Madarij as-Salikin, Musnad Ahmad,
Al-Muwatta, As-Sunan as-Sughra, Sunan Ibn Majah, Sahih Ibn Khuzayma,
Al-Ihsan fi Taqrib Sahih Ibn Hibban, Tafsir al-Quran al-Azim, Jami al-Bayan,
Maalim at-Tanzil, Al-Minhaj Sharh Sahih Muslim et Al-Waraqat.

Cumul des trois lots : **34 ouvrages sur 36**, 274 fichiers identifiés par
empreinte SHA-256 et 136 087 pages PDF physiques répertoriées (y compris
préfaces, annexes, notes et index). Les deux ouvrages manquants d'Ibn
Uthaymin sont explicitement hors catalogue. Les PDF eux-mêmes ne sont pas
redistribués et leurs empreintes ne certifient pas l'authenticité religieuse.

Seize autres variantes Muslim sont localisées dans l'édition Al-Awqaf,
dont 30b au p. 36, entrée [144] : le récit de Muadh sur les droits,
distinct de 30a. La référence 233a présente une différence de formulation
entre le témoin imprimé et le texte numérique. Cumul des lots 2–3 : 28
variantes localisées individuellement, dont 25 concordances visuelles
et 3 différences. Les 2 suffixes combinés 963a/963b restent hors de cette
qualification individuelle.

Le catalogue documentaire conserve 83 fiches. Il ne modifie ni le corpus
actif, ni les grades, ni les admissions Terrain. Les deux références Abu
Dawud en désaccord et toutes les variantes en revue restent sans nouvelle
admission. Les 25 correspondances demandent encore une revue indépendante.

## Lot 4 – clôture de l'acquisition documentaire

Les deux ouvrages d'Ibn Uthaymin ont finalement été obtenus dans des
éditions arabes anciennes identifiées, distinctes des éditions récentes
commercialisées par la fondation officielle :

- Al-Qawl al-Mufid ala Kitab at-Tawhid, Dar al-Asima, première édition,
  1415 H, trois volumes (et fichier de couverture). La reproduction
  manuscrite d'autorisation d'édition se trouve en p. 2 du premier volume.
  L'introduction des éditeurs explique la transcription et leur takhrij.
- Al-Qawaid al-Muthla, Maktabat as-Sunna, deuxième édition 1414 H/1994,
  contrôle du titre, du nom de l'auteur et de l'éditeur, préface reproduite
  attribuée à Ibn Baz en p. 3. L'édition indique les droits réservés à
  l'éditeur ; les fichiers ne sont pas redistribués.

Cinq PDF ouverts, empreintes et tailles vérifiées. Le catalogue cumule
désormais **36 ouvrages sur 36**, 279 fichiers, 137 503 pages PDF physiques
et 83 fiches de références. Les notices de l'édition acquise et celles
des éditions actuelles sont séparées ; l'attestation individuelle de
chaque citation et les permissions de redistribution restent distinctes
de l'acquisition. Aucun PDF ou commentaire moderne n'est reproduit dans
le dépôt. Aucun changement des identifiants actifs, des grades, des
admissions Terrain ou des crédits.

## Revue ciblée après l'audit global (lot distinct)

`zor-tee m10-reference-status <textid>` expose la présence exacte dans l'index,
l'origine du degré (exclusion explicite, grade opérateur, valeur héritée du
recueil, ou aucune) et l'état documentaire. Un suffixe absent n'hérite pas
d'un grade dans cette interface. L'API historique de couverture ne change
pas; aucune des étiquettes de ce rapport ne constitue une attestation
indépendante ni une décision de crédit.

`zor-tee m10-review-queue` relit les 17 fragments épinglés du lot Terrain
et recense les références à revoir : identifiants exacts absents, références
externes à vérifier séparément, exclusions explicites et grades disputés
déjà indexés. Les 46 dossiers signalés dans la photographie initiale
(37 précontrôles réussis, 9 quarantaines) restent des brouillons, pas une
nouvelle banque. Les 14 références exactes absentes ont une fiche
documentaire, dont les 12 variantes Muslim localisées (10 concordances
visuelles, 2 différences) et deux Abu Dawud avec divergence de degré.
Ne pas promouvoir ces références automatiquement. Les 11 références
externes ne sont pas des hadiths et exigent leur propre type de preuve.

Les deux commandes sont en lecture seule. Une attestation indépendante
reste indispensable, notamment pour toute admission ou tout crédit.

Les localisateurs des 14 hadiths et 11 sources externes sont détaillés
dans [le registre de revue ciblé](M10_REFERENCE_REVIEW_LOT.md).
