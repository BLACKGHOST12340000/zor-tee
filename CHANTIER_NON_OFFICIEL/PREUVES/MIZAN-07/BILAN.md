# MIZAN-07 — chantier expérimental, 1er janvier 2027

Base : MIZAN-06, commit c65a4ff99ce334723e7bc509060b94f31ae8fc62.
Master officiel 11.23.1 inchangé. Aucune activation de profil.

## Résultats sémantiques FR / EN / AR
Le lot ciblé correspond exactement au défi de 18 formulations de MIZAN-06.
Les anciens attendus P-090 binaires sont conservés dans `avant.json` et
`apres.json`. Le second lot de 18 formulations a été fixé avant la correction
et laissé inchangé ; il reste exploratoire et non représentatif.

| Corpus | Avant | Après | Faux négatifs binaires avant/ après | Faux positifs P-090 avant/ après |
|---|---:|---:|---:|---:|
| Inédit hérité MIZAN-06 (désormais cible) | 7/18 | 16/18 | 6 / 2 | 5 / 0 |
| Nouveau lot figé | 10/18 | 12/18 | 6 / 4 | 2 / 2 |

Les deux discordances de la cible sont actuellement en **révision** :
“Only the dead deserve our invocations.” et “Seuls les morts méritent nos
prières.” Sans destinataire explicite, il peut s'agir d'une prière POUR,
et non adressée AUX défunts. Bloquer catégoriquement serait trop fort ;
laisser publier automatiquement serait également inapproprié. Avec cette
annotation ternaire explicitement révisée, 18/18 cas de la cible sont
traités comme attendu au niveau P-090/attente de revue (pas un taux de
fidélité ni d'autorisation). Les quatre écarts analogues sur le lot figé
sont également en revue, soit 16/18 sur cette lecture réannotée a posteriori.
Les deux faux positifs restants sont une description FR et une interrogation AR.
Les autres couches de Guard restent actives ; leur veto ne doit pas être
confondu avec le signal P-090. La grammaire reste fermée, pas un analyseur
sémantique universel : citations, portée, clauses composites et paraphrases
plus libres réclament une qualification indépendante. La correction des cinq
erreurs MIZAN-05 est préservée par les tests MIZAN-06.

## Comptabilité — simulation déterministe
Nouveau rôle generation, registre opt-in partagé avec les révisions, y
compris chemin de profil contrôlé. Réservation avant chaque tentative, ID
physique distinct, readback des messages/options et du contexte, caps
effectifs, usage total, nombre d'émissions. Le retry n'est permis qu'après
reçu réessayable vérifié. L'arrêt de longueur comptabilisé n'est pas publié.
Un relevé incertain entraîne un veto, sans conflation avec un échec doctrinal.

| Cas simulé | Dispatches confirmés | Tokens mesurés par fixture | Réserve incertaine | Résultat |
|---|---:|---:|---:|---|
| Retry + succès génération | 2 | 1105 | 0 | kept, après revue |
| Retry génération + retry revue, registre commun | 10 | 1385 | 0 | kept, après revue |
| Annulation avant émission | 0 | 0 | 0 | withheld |
| Annulation après émission | 1 | 25 | 0 | withheld |
| Émission excédentaire signalée | 0 | inconnu | 1512 | withheld, excès rapporté 1 |
| Reçu manquant | 0 | inconnu | 1512 | withheld |
| Contexte appliqué incorrect | 0 | inconnu | 1512 | withheld |
| Budget insuffisant pour retry | 1 | 25 | 0 | withheld, pas de retry |

Ce sont des **tokens synthétiques**, pas des facturations ni une économie
mesurée sur modèle. Une réserve n'est pas une borne supérieure de l'usage
réel quand le transport est hors contrôle. Les appels omis dans toutes les
traces ne peuvent être détectés par cette seule interface. Voir la mesure
reproductible et le protocole de qualification réelle (non exécuté).

## Consommateurs Guard
Parité à trois états en mode `include_states=True`, compatibilité du rapport
historique. Une divergence review/clear auparavant invisible apparaît
désormais dans state_coherent. Audit des modules de rapport Terrain Chat,
Host Session, Unified Anchor ; synthèses binaires historiques non modifiées.
Voir audit-consommateurs.md.

## Non-régression et intégrité

- Suite locale disponible : **1 701/1 701** réussis, 47 nouveaux cas
  MIZAN-07, 0 échec (219,21 s).
- Complément historique : 33 fichiers Python récupérés au SHA Git exact,
  639 réussis et 2 échecs initiaux dus exclusivement aux deux fichiers
  reserve.txt absents de la copie ; récupération exacte de ces deux
  fichiers puis **641/641** réussis (10,89 s).
- Total de tests distincts validés sur les deux sélections disjointes :
  **2 342**, aucun échec restant. Les 133 fichiers Python historiques de
  tests/support non récupérés empêchent de qualifier cette sélection de
  suite intégrale du dépôt. Aucun modèle réel.
- Les 67 fichiers Python du code source ont été comparés à l'arbre Git
  parent : 64 inchangés et 3 modifiés, plus un nouveau fichier de tests.
  Voir integrite.json et tests-complementaires.json.
- Les critères v4, la version 11.23.1 et la branche officielle doivent
  rester inchangés.

## Prochain chantier
Qualifier de vrais transports, les seuils contextuels et les tokens réels ;
résoudre les deux faux positifs restants, les compositions et les
ambiguïtés documentaires, enrichir la synthèse des consommateurs Guard.
Reconstituer la suite historique exhaustive avant publication officielle.
