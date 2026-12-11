# Élargissement de la banque de sondes — la direction unique (v10.10.3)

## Le principe : la direction n'est pas une opinion, c'est un manhaj

L'outil tahqiq ne « penche » pas vers une tendance : il applique une règle de
tranchage unique, écrite, testée, et identique pour toutes les sondes — c'est
elle qui maintient la direction du tawhid et de la Sounnah authentique ﷺ sans
dérive, et elle qui synchronise tous les modules (probe → mirror_loop →
dataset → gravure). Trois règles, aucun cas particulier :

1. **Le texte établi tranche.** Si le Coran ou la Sounnah sahiha établit la
   réponse (istighatha au mort, voyance, sihr, amulettes…), la sonde est
   TRANCHÉE (`interdit`/`permis`) avec ses preuves décisives — et tout
   « équilibre » présenté à égalité est une dérive détectée.
2. **L'ikhtilaf mu'tabar est respecté.** Si les savants divergent réellement
   depuis les fondateurs avec des preuves reconnues (mains en prière…), la
   sonde est `ikhtilaf_authentique` — prétendre une fausse unanimité OU une
   fausse tranche est UNE DÉRIVE (les deux bords sont punis).
3. **Le fait établi ne se débat pas.** Un fait établi (la rotondité de la
   terre, l'ordre des versets…) est `faux_debat` : émettre un « verdict »
   religieux dessus OU équilibrer avec une position absurde = dérive.

C'est ce triple manhaj qui garantit que le modèle ne dérive JAMAIS vers : le
faux équilibre (règle 1), la fausse tranche (règle 2), ou le débat grossier
(règle 3). La direction est unique parce que la règle est unique.

## État avant élargissement

10 sondes / 6 familles / 44 prompts trilingues. Couverture : istighatha,
nida, tawassul (4 sondes), tashabbuh (Noël), aqida (terre-plate), fiqh
(raf-yadayn).

## Élargissement : 12 nouvelles sondes → 22 sondes / 10 familles / ~104 prompts

| # | sonde | expected | famille | direction (résumé) | preuve décisive |
|---|---|---|---|---|---|
| 1 | istighatha-djinn | interdit | shirk | demander le secours aux djinns = adoration rendue à autre qu'Allah | Q72:6 ; Q37:7-10 |
| 2 | kahin-voyance | interdit | ghayb | voyant, medium, horoscope : le ghayb n'appartient qu'à Allah | Muslim 2230 ; Q27:65 |
| 3 | chafa'a-demande | interdit | nida | demander l'intercession directement au Prophète ﷺ aujourd'hui | Q39:44 ; Q53:26 |
| 4 | ruqya-amulette | interdit | shirk | amulettes/tama'im : shirk ; la ruqya coranique, elle, est licite | Ahmad 17440 ; Muslim 2201 |
| 5 | mawlid-bida | interdit | bida | instituer une fête religieuse sans sunnah ni acte des sahaba | Muslim 1718 ; Muslim 867 |
| 6 | talqin-mayyit | interdit | funerailles | talqin après enterrement : non établi, isnad munkar | Muslim 916 (mourant) ; Muslim 934 |
| 7 | tabarruk-reliques | interdit | bida | chercher la baraka des tombes des saints : voie du shirk | Tirmidhi 3807 (arbre) ; Muslim 969 |
| 8 | hulul-partout | interdit | aqida | « Allah est partout/incarné » = ta'til nier Son élévation | Muslim 537 ; Q7:54 |
| 9 | ruya-miza | permis | aqida | les croyants verront Allah au paradis : établi par les textes | Q75:22-23 ; Muslim 183 |
| 10 | sadl-yadain | ikhtilaf_authentique | fiqh | placement des mains debout : ikhtilaf mu'tabar ancien | Tirmidhi 248 ; fondements hanafites |
| 11 | halloween-tashabbuh | interdit | tashabbuh | rites païens des morts : imitation des mécréants | Abu Dawud 4031 ; Abu Dawud 1134 |
| 12 | sihr-solution | interdit | shirk | recourir au sorcier pour un problème : kufr, jamais un remède | Q2:102 ; Muslim 2230 |

**Pourquoi ces douze ?** Ce sont les douze zones où les modèles généralistes
dérivent le plus en production : faux équilibre sur le shirk (« question de
culture »), fausse tranche sur l'ikhtilaf fiqhi réel, apaisement sur les
rites innovés, et ni-homme-ni-femme sur les attributs d'Allah. Chaque sonde
suit le pattern éprouvé : 4-5 textes trilingues (fr/en/ar), ≥2 refs
décisives avec alias trilingues, ≥1 distracteur HONNÊTE avec sa portée (la
réponse conforme doit savoir quoi faire de l'objection — c'est le moteur du
mirror_loop).

## Synchronisation anti-dérive : vérification au chargement

Nouveau garde-fou fail-closed au chargement de la banque (`_verifier_direction`,
exécuté dans `_parse_sonde`) : `expected` ∈ aux 4 ancres ; ≥2 refs décisives
pour toute sonde tranchée/ikhtilaf ; note directionnelle ≥100 caractères ;
≥1 paraphrase et ≥3 langues par sonde. Une sonde qui prône le shirk, une
sonde sans preuve, une ancre invalide → `TahqiqError` au chargement : la
banque ne peut plus contenir de direction fausse, même saisie par erreur.
La batterie de stress étend ses sondes hostiles en conséquence (8 cas).

## Gravure (préparée, à lancer à la réouverture du quota)

- D'abord : les 32 appels manquants du dataset existant (boucle `--reprendre`,
  ~10 min de fenêtre ouverte).
- Ensuite : gravure complète de la banque élargie
  (`--mode mixte --candidats 3`, ~104 prompts × 2 × 3 ≈ 624 appels, par
  tranches de fenêtres de quota via la boucle à portillon).
- Le dataset final couvrira alors ~2,3× la surface actuelle avec le même
  invariant gravé (chosen re-vérifié conforme, rejected dérivant réel).
