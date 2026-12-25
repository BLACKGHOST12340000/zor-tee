# M10 : bibliothèque documentaire arabe, lot 1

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
