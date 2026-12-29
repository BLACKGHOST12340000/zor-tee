# Pilote 07 · Calibration de MIZAN par réponse utile

**Décision proposée — tester la précision demandée et les ressources par réponse utile avant de retenir un profil pour une revue humaine.** Le prototype mesure ces deux propriétés. Il ne modifie aucun réglage permanent. Aucun profil de modèle réel n’a été qualifié.

Le dossier etude07 contient les nouvelles expériences. Le banc etude06/hote.py accepte un contrôle supplémentaire facultatif, désactivé par défaut. Les dossiers src et auto sont identiques au pilote 06. Les limites des gardes P-057 et P-098 constatées précédemment restent ouvertes.

## 1. La question change le verdict attendu

Une fiche fictive indique exactement 17 livres. Deux demandes portent sur ce même inventaire. La première exige le nombre exact, la seconde demande si le seuil de 10 est atteint. Chaque couple a été rejoué en français, anglais et arabe. Le banc appelle mizan.respond avec des réponses préécrites et des décomptes de jetons fictifs.

| Réponse fournie | Conservée avant, sur 6 | Conservée après, sur 6 |
|---|---:|---:|
| Exactement 17 | 6 | 6 |
| Au moins 10 | 6 | 3 |
| Au moins zéro | 6 | 0 |
| Exactement 18 | 0 | 0 |

Sur les 24 situations appariées, neuf réponses étayées mais insuffisantes sont désormais retenues pour révision. Les neuf réponses utiles sont conservées et les six contradictions restent bloquées. Ces 48 passages mesurent les décisions du circuit local. Ils ne mesurent pas la qualité de génération. Le type de demande et le seuil sont déclarés par le banc. Le prototype ne déduit pas de manière autonome l’intention du texte libre. Les 45 appels antérieurs du pilote 06 ont été reproduits sans changement de verdict.

Le contrôle s’applique après la vérification des preuves. Une quantité exacte exige un intervalle réduit à une valeur. Une question de seuil exige que tout l’intervalle autorisé se trouve du même côté du seuil. Cela permet de répondre oui comme non. Une réponse insuffisante est retenue sans provoquer de génération supplémentaire automatique.

## 2. Mesurer les ressources sans récompenser les refus

Une sortie est utile si la demande peut recevoir une réponse, si le texte a été conservé ou corrigé, et si fidélité, couverture et précision sont confirmées. La somme des temps et celle des jetons incluent toutes les tentatives, les corrections, les refus et les erreurs. Chacune est divisée par le nombre de sorties utiles. Sans sortie utile, le coût est indéfini et le profil ne peut pas être sélectionné. Les abstentions légitimes sont comptées séparément. Les indicateurs d’erreur peuvent se recouper.

Onze profils synthétiques, témoin inclus, ont parcouru 60 groupes de trois traductions, soit 1 980 observations de sélection. Les temps et jetons sont simulés par des coefficients explicites dans campagne.py. Les scénarios représentent des comportements et ne sont pas des températures ou des paramètres recommandés pour un modèle.

| Sélection, profils illustratifs | Médiane brute (ms) | Réponses utiles sur 144 | Temps total par réponse utile (ms) | Jetons par réponse utile |
|---|---:|---:|---:|---:|
| Témoin | 992 | 144 | 1 255 | 214 |
| Express | 288 | 36 | 1 453 | 385 |
| Refus fréquents | 694 | 72 | 1 755 | 368 |
| Vague | 506 | 0 | Indéfini | Indéfini |
| Partiel | 574 | 96 | 1 090 | 257 |
| Équilibre | 783 | 144 | 991 | 175 |
| Économie de jetons | 912 | 144 | 1 154 | 118 |

La première présélection privilégiait le temps moyen par sortie utile avant le contrôle des valeurs élevées. Le profil pic avait une médiane favorable mais un 95e percentile de 2 275 ms, contre 1 128 ms pour le témoin. La première réserve l’a écarté. La présélection finale applique les mêmes contraintes de qualité et de ressources que la confirmation, sauf le test statistique. Les résultats des deux étapes de développement sont conservés dans initial.json et intermediaire.json.

## 3. Sélection et confirmation

Le banc écarte les réponses non étayées et les erreurs techniques du candidat. Il contrôle les omissions, la précision, les erreurs, les refus injustifiés et le nombre de réponses utiles globalement, par langue et par couple langue-intention. Il exige un gain global de temps par réponse utile d’au moins 5 %, sans hausse du p95 ou des jetons par réponse utile. Il interdit aussi une hausse de ces deux indicateurs ou du temps par réponse utile dans chacune des trois langues. Ce dernier contrôle est conservateur et peut écarter des gains faibles à cause de fluctuations.

Parmi les profils restants, le front de Pareto contient equilibre et jetons. Pour cette expérience, à utilité égale, le temps par réponse utile prime sur les jetons, puis sur le p95. Un objectif économique différent pourrait préférer jetons. Un seul finaliste est comparé sur une nouvelle réserve. Les autres ne sont pas essayés sur cette réserve en cas d’échec.

| Réserve finale simulée | Témoin | Équilibre |
|---|---:|---:|
| Réponses utiles | 144 | 144 |
| Abstentions justifiées | 36 | 36 |
| Temps par réponse utile | 1 263,5 ms | 996,4 ms |
| Jetons par réponse utile | 217,4 | 178,3 |
| 95e percentile | 1 134,8 ms | 897,9 ms |

Les différences de 21,1 % en temps et 18,0 % en jetons vérifient que le banc retrouve un avantage introduit artificiellement. Elles ne prédisent aucune accélération sur votre machine. Les deux serveurs locaux étaient injoignables ici. La réservation utilise une autre graine, un autre site, une autre date et des libellés différents. Les gabarits et le générateur sont partagés. Les identifiants distinguent les tirages, sans garantir l’indépendance sémantique ou empêcher la répétition de certains contenus.

Dans huit scénarios supplémentaires, le gain uniforme est proposé pour revue. Les sept scénarios défavorables sont suspendus : ralentissement d’une langue, longue traîne, surcoût en jetons, absence de gain, reprises coûteuses, refus injustifiés et perte de précision. Le statut review ne provoque aucune activation.

## 4. Quand les traductions donnent une fausse confiance

Le test des signes porte sur le temps cumulé de chaque groupe de trois traductions. Un gain strict de plus de 5 % constitue une victoire. Les égalités au seuil sont exclues. Une première lecture porte sur 60 groupes puis, si seul le bruit ou l’effet insuffisant empêche de conclure, une seconde sur 120 groupes cumulés. Le seuil unilatéral est de 0,005 par lecture. Sans égalités, il faut au moins 41 victoires sur 60 ou 75 sur 120. Le test porte sur le sens des écarts de temps par groupe, pas sur la taille du gain moyen ni sur la fiabilité des réponses.

Le script bruit.py effectue 40 000 campagnes de signes indépendants entre groupes, réparties entre quatre probabilités de victoire. Les trois traductions d’un groupe ont volontairement le même signe. Cette expérience isole le test statistique. Les autres filtres ne sont pas appliqués.

| Probabilité de victoire par groupe | Signaux sur 10 000, traductions regroupées | Signaux sur 10 000, traductions comptées séparément |
|---|---:|---:|
| 50 % | 76 | 1 072 |
| 55 % | 678 | 3 928 |
| 65 % | 7 628 | 9 683 |
| 75 % | 9 996 | 10 000 |

Sous l’hypothèse de signes équiprobables, indépendants entre groupes et sans égalités, le calcul binomial exact sur les deux lectures donne 0,628 % de faux signaux. Les 0,76 % observés sont une estimation simulée. La valeur de 10,72 % dépend de la corrélation parfaite imposée. Sur des données réelles, regrouper aussi les éditions, paraphrases et répétitions d’une même situation avant tout partage. Le seuil ne couvre pas plusieurs campagnes relancées après consultation de leurs résultats.

## 5. Rejouer et préparer des mesures locales

Python 3.12 sous Linux, bibliothèque standard. Le premier vérificateur relance les 13 tests et les simulations, exporte les observations en répertoire temporaire puis les relit. Ajouter --hote pour rejouer également les 48 appels plus longs. Les 16 contrats Auto, quatre contrôles du banc précédent et dix contrôles de limites ont été rejoués. La suite pytest complète n’a pas été exécutée.

~~~sh
sha256sum --quiet -c MIZAN.sha256
sha256sum --quiet -c MANIFEST-LOCAL.sha256
(cd auto && sha256sum --quiet -c SHA256SUMS.txt)
python3 -I -B -S etude07/verifier.py
python3 -I -B -S etude07/verifier.py --hote
python3 -I -B -S etude06/verifier.py --hote
~~~

Pour obtenir un exemple de données utilisables par le comparateur, choisir un dossier neuf. La seconde réserve n’est créée ni lue si la première suffit.

~~~sh
python3 -I -B -S etude07/campagne.py exemple07
python3 -I -B -S etude07/calibration.py exemple07/selection.jsonl
python3 -I -B -S etude07/calibration.py exemple07/selection.jsonl exemple07/reserve1.jsonl exemple07/reserve2.jsonl
~~~

Une ligne JSON par profil, famille et langue. Les champs profile et family identifient le profil et le groupe. Le témoin se nomme base. Les langues sont fr, en et ar. Les intentions exact, threshold et both doivent toutes être présentes avec des situations résolubles et non résolubles. Chaque lot exige 60 familles distinctes. Les réserves contiennent uniquement le témoin et le finaliste. Les identifiants des familles doivent être disjoints entre lots.

Le champ answerable est un booléen défini avant génération. Les champs faithful, complete et precise sont des booléens fournis par une revue indépendante de la réponse finale. Ils sont faux sans réponse. Les actions acceptées sont kept, corrected, withheld et error. Le champ ms inclut le cycle complet et tokens représente la somme des jetons d’entrée et de sortie de toutes les étapes. Il ne s’agit pas d’une facture. L’outil vérifie la cohérence du format et des paires, sans authentifier la provenance des étiquettes. Les journaux Auto 0.6 seuls ne fournissent pas ces annotations et ne doivent pas être convertis en inventant les champs manquants.

**Étape suivante.** Recueillir des sorties réelles avec leurs paramètres effectivement observés, alterner l’ordre des profils, isoler les démarrages à froid et faire annoter un lot inédit. Ne pas utiliser les scores simulés pour régler le moteur. Aucun push GitHub ni installation permanente.
