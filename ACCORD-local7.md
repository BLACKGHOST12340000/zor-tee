# MĪZĀN local.7 — accorder le modèle, les messages et les paramètres

**Objectif.** Détecter un écart entre le profil demandé et les données observées sur le moteur avant d’évaluer une réponse. Le fonctionnement reste expérimental. Les appels existants à calibrate et save sont compatibles et gardent leurs possibilités antérieures. Pour exiger les nouvelles garanties, utiliser calibrate_checked et save_checked ensemble. La version du paquet reste 11.20.0 pour compatibilité.

## 1. Démarrage local

Décompresser dans un répertoire neuf. Ne pas recopier les reçus, journaux ou états de local.6. Les modifications de Guard affectent aussi l’ancrage commun du projet. Redémarrer le processus après tout changement de version. Les configurations livrées utilisent des identifiants et des empreintes fictifs. Elles n’ouvrent aucune connexion. Depuis la racine sous Linux avec Python 3.12, exécuter les commandes suivantes.

```bash
sha256sum -c MIZAN.sha256
export PYTHONPATH="$PWD/src" ZOR_DIFFUSE=0
python3 -B -S -m zor_tee.mizan mizan/pilote.json --train 60 --reserve 30 --repeats 3
python3 -I -B -S ajuster_mizan.py mizan/universel.json
python3 -I -B -S essai_mizan.py
```

Le premier programme Python vérifie le plan, affiche la famille, le rôle, les paramètres natifs et les coûts. Le deuxième affiche binding et profile pour le témoin, utilisables par le collecteur de mesures. Le dernier simule deux campagnes et vérifie la reprise. Aucun ne mesure un modèle chargé. Les scripts d’anciennes versions dans essais/ et qualification_locale/ restent des archives de travail.

## 2. Établir le témoin du modèle réel

Copier hors du paquet le plan adapté au runtime. Renseigner le modèle exact, les empreintes des poids et du gabarit, la quantification, la version du moteur, la famille et la fenêtre de contexte réellement allouée. Inclure le tokenizer, les options de raisonnement, les jetons spéciaux et la version du gabarit dans la provenance du modèle. Déclarer uniquement les paramètres observables et supportés. Conserver le profil de référence du modèle. Voir MIZAN.md pour les sept traductions. Le rôle vient de tafakkur.MODEL_PROFILES. Il vaut notamment system pour generic, developer pour gpt et system_instruction pour gemini. Ce sont des conventions du projet. S’assurer que l’adaptateur cible les accepte.

Pour un modèle qui raisonne, séparer les essais d’effort des essais de plafond. Compter les jetons de raisonnement selon la convention du moteur. Ne pas appliquer le pilote court à un modèle dont le témoin nécessite davantage de jetons. Un témoin à température zéro exclut top_p, top_k et min_p. Garder le contexte de recherche documentaire et les budgets de revue constants.

## 3. Réduire la grille avec les mesures du témoin

Le collecteur hôte doit alimenter un tableau JSON local, sans texte. Pour chaque appel du témoin, conserver la liaison et l’empreinte de profil relevées **pendant la collecte**. Les champs input et output sont des comptes entiers positifs. Exemple de structure à compléter avec les vraies empreintes.

```json
[{"binding":"EMPREINTE_DE_LA_LIAISON","profile":"EMPREINTE_DU_TEMOIN","input":1680,"output":420,"finish":"stop","action":"kept"}]
```

Ne pas retirer après coup les réponses incomplètes pour faire accepter une campagne. Si le témoin est interrompu, revoir d’abord son plafond et la charge. Réserver des questions distinctes pour la calibration et la validation. Les mesures déclarées dans ce fichier sont sous la responsabilité de l’hôte et peuvent être incomplètes ou erronées. Elles ne sont ni signées ni authentifiées par le script.

```bash
python3 -I -B -S ajuster_mizan.py mon-modele.json mesures.json
python3 -I -B -S ajuster_mizan.py mon-modele.json mesures.json --plan-only > plan-etude.json
python3 -B -S -m zor_tee.mizan plan-etude.json --prompt-tokens 1680
```

Avec --plan-only, choisir un nouveau nom de sortie et vérifier le code retour avant utilisation. Le script conserve exactement le témoin et cherche de part et d’autre le plafond le plus proche déjà présent dans la grille. Il écarte les plafonds inférieurs à la plus longue réponse observée ou incompatibles avec le plus long message, réserve comprise. Il refuse de créer un plan sans alternative. Les longueurs passées ne garantissent pas les longueurs futures. Les axes autres que output restent constants dans cette première étude.

Pour approfondir ensuite, tester séparément température, top_p, répétition ou effort quand disponibles, avec une nouvelle réserve par campagne. Les interactions peuvent être étudiées en fournissant des tuples de Settings distincts à calibrate_checked, témoin en premier. Tant que la qualité et la stabilité ne sont pas vérifiées, aucune de ces modifications ne doit devenir le profil actif.

## 4. Contrat d’intégration avec l’hôte

L’hôte fournit les fonctions ci-dessous. Aucun callback n’est chargé depuis le JSON. L’exemple est un schéma d’intégration, les fonctions en français sont à raccorder au moteur et aux réviseurs de confiance.

```python
from pathlib import Path
from zor_tee import mizan as m

engine, profiles = m.decode_plan(Path("plan-etude.json").read_bytes())
cost = m.plan_cost(engine, profiles, len(train), len(holdout), repeats=3,
                   max_prompt_tokens=max_entree_mesuree)
if not cost["balanced"] or not cost["within_limit"]:
    raise ValueError("Adapter les tailles des jeux avant toute génération")

trial = m.calibrate_checked(
    engine, profiles, train, holdout, count_tokens=compter_messages_finaux,
    invoke=appeler_moteur, observe=lire_execution, review=revue_independante,
    assess=noter, retrieve=chercher_passages, gate=porte_partagee,
    repeats=3, budget=cost["budget"], token_budget=cost["token_budget"],
    seconds=delai_campagne, peak_limit_ms=plafond_pic, p99_limit_ms=plafond_p99)
checkpoint = m.record_trial(engine, trial, journal_path, key=cle_journal,
                            expected_checkpoint=dernier_point_externe)
if trial.decision == "proposed":
    receipt = m.save_checked(dossier_neuf, engine, trial, key=cle_profils)
    assert m.restore(dossier_neuf, engine, receipt, key=cle_profils) == trial.proposed
```

- **compter_messages_finaux(system, user)** utilise le tokenizer et le gabarit réels, le rôle attendu et tous les jetons spéciaux. Interdire la troncature silencieuse. Les passages font partie du message utilisateur sérialisé.
- **appeler_moteur(request, role, parameters)** transmet les deux messages séparément et les paramètres natifs reçus. Retourner Completion avec le vrai statut et le véritable nombre de jetons. Pour Ollama, lire parameters["options"]["num_predict"]. L’adaptateur strict a déjà appelé request.parameters(engine). Éviter de le refaire dans ce callback.
- **lire_execution(request_id)** rend m.Observation(engine, request_id, role, system, user, prompt_tokens, parameters, truncated). Utiliser les données effectives de la requête associée, obtenues du serveur ou d’un instrument de confiance indépendant du brouillon. Le champ parameters doit présenter les valeurs effectivement appliquées sous la forme native exacte du contrat Mizan, y compris les champs de transport attendus. Une variation de type numérique peut entraîner un refus. Ne pas recopier les valeurs attendues pour simuler une confirmation. Si le fournisseur ne permet pas cette observation, rester en étude. Éviter toute conservation durable des messages dans le collecteur.
- **revue_independante**, **noter** et **chercher_passages** suivent MIZAN.md. L’évaluateur reçoit uniquement une réponse conservée. Une correction ou un refus interrompt la campagne. Une dérive dans le callback apparaît sous generation_failed sans texte dans respond, puis unavailable pour l’évaluateur. Conserver séparément des compteurs techniques, sans brouillon ni secret.
- **porte_partagee** peut être m.HostGate(1) partagé par toutes les campagnes du même hôte. Le délai de campagne est coopératif. Imposer aussi un délai et une annulation par appel dans l’adaptateur. Conserver séparément la clé du journal, celle des profils, le dernier point externe et le reçu. Ne pas stocker de clé dans les plans.

La liaison couvre le moteur déclaré, les modules et l’ancrage de politique. La comparaison des messages vérifie leur contenu et le rôle déclaré au point d’observation. Elle ne prouve ni l’exécution interne des poids ni l’attention du modèle aux consignes. Le journal enregistre host_readback et balanced_positions dans les limites de la campagne stricte. Ces indicateurs ne constituent pas une attestation distante. Un objet Trial reste une donnée de l’hôte de confiance. Un profil sauvegardé n’est jamais activé automatiquement.

## 5. Critères de décision et reprise

Le nombre de questions d’apprentissage doit être multiple du nombre de profils, la réserve doit être paire. Le mode strict refuse une grille déséquilibrée avant toute génération. Utiliser par exemple 60 et 30 pour trois profils, pas pour huit. Pour huit profils, choisir par exemple 64 et 32. La commande de diagnostic peut aussi afficher balanced=false sans lancer de campagne. Le mode historique continue d’accepter les anciennes tailles et signale l’équilibre dans trial.limits.

Conserver tous les seuils de qualité. À qualité égale, exiger les gains de vitesse documentés dans MIZAN.md. Contrôler séparément les écarts par question et la fréquence des refus. Comparer le débit de réponses acceptées, les tokens/s du moteur, la médiane, les p95 et p99, les pics et la mémoire à matériel, charge, jeux et ordre comparables. Mesurer le transport côté hôte, la durée du callback comprend des contrôles locaux. Garder une réserve neuve pour confirmer chaque choix. Si le pilote n’apporte pas de bénéfice convaincant, conserver le témoin. Pour revenir à local.6, redémarrer dans l’ancienne installation intacte avec ses propres données.
