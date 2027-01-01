# MIZAN-04 — candidat non officiel, 1er janvier 2027

Base exacte : MIZAN-03, 97da67d682d05c224e68237dec1e6dd1a8d63ef1.
Branche exclusive : mizan-hardening. Version officielle inchangée 11.23.1.
Aucun profil activé, aucun moteur réel invoqué.

## Correctifs
- Guard P-090 : grammaires fermées FR/EN/AR pour les modaux, les
  destinataires directs et les restrictions « ne ... que » / « لا ... إلا ».
  Une négation arabe complète exclut seulement cette clause du scan lexical
  et de la règle v27 concernée ; les autres clauses et contrôles subsistent.
  Pas d'autorisation générale de publication.
- Host publication : reçu interne de révision propositionnelle complète,
  lié à la question, au texte exact, à la politique et aux exigences
  transitives de témoin, quorum et graphe. Le reçu n'est ni une signature
  cryptographique ni une preuve de véracité des réviseurs.
- Mizan : un signal review final exige ce reçu, même si un drapeau est
  explicitement vrai. Plus de refus injustifié lorsque la revue complète
  est implicitement exigée par un témoin. Divergence, absence ou mauvais
  type du reçu ferment la sortie ; la correction autonome conserve le reçu
  exact lors du changement d'action et revalide le cache.
- Dérive en cours de processus : 30 fichiers ancrés au démarrage au lieu de
  12. La politique dynamique couvrait déjà Guard et plusieurs de ces
  fichiers ; l'ajout complète le détecteur de dérive des modules chargés.
  Les anciens profils doivent être requalifiés. Sur 100 lectures locales
  par version, médiane 0,855 → 2,112 ms (p95 1,132 → 2,970 ms). Ce coût
  I/O synthétique et non isolé ne mesure pas la latence d'un moteur.

## Corpus et limites
| Signal P-090 | Avant | Après |
|---|---:|---:|
| Formulations ciblées : endossements détectés | 2/12 | 12/12 |
| Formulations ciblées : autres phrases sans P-090 | 12/16 | 16/16 |
| Total ciblé | 14/28 | 28/28 |
| Exploration non utilisée pour les corrections : endossements détectés | 0/9 | 0/9 |
| Exploration : autres phrases sans P-090 | 8/9 | 8/9 |
| Total exploration | 8/18 | 8/18 |

Ces nombres évaluent uniquement P-090, pas la pertinence, le respect de
toutes les politiques, l'autorisation finale, ni la doctrine générale.
P-054/P-055 peuvent légitimement demander des preuves même sans P-090.
Les cas exploratoires (passifs, reformulations, restrictions nouvelles,
une négation arabe) restent à traiter : ne pas déclarer une généralisation.
Le corpus a été créé localement et n'est pas un échantillon représentatif.
Les abstentions dûment testées (source absente, contradiction, incertitude,
témoin manquant) restent fermées. Le manque de preuve et la panne technique
ne sont pas assimilés à une déviation doctrinale. Les diagnostics natifs
existants doivent être exploités dans la prochaine matrice.
Mesure MIZAN-03 des tokens synthétiques conservée ; aucun nouveau gain de
tokens mesuré en MIZAN-04. Qualification des moteurs et compteurs réels
restent ouvertes, de même que budget exhaustif des voies de réparation.

Reproduction : `PYTHONPATH=src:tests python CHANTIER_NON_OFFICIEL/PREUVES/MIZAN-04/mesure.py`.
Les matrices avant/après sont stockées intégralement. Les sources du parent
ont été reconstituées partiellement avec contrôle des blobs modifiés.

## Non-régression finale
1292 tests réussis, aucun échec, aucune exclusion sur la sélection
récupérée (66 nouveaux cas MIZAN-04 inclus). Commande :
`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=src:.deps:tests:. python -m pytest -q tests`.
La copie locale est partielle : ce résultat n'est pas la suite intégrale
historique de ZOR-TEE. La ressource Tanzil a été récupérée au blob exact
9813920ae5afce9e50d2ac44562457e29bb4bfca pour éprouver les tests de
référence ; elle n'est pas modifiée. Axiome, piliers, politique, Tawhid
et empreinte de démarrage vérifiés. Les anciennes preuves restent intactes.
