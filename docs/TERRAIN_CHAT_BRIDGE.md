# Passerelle Terrain Chat : observation mono-hôte

## Problème et architecture

Une interface de chat n'est pas nécessairement un environnement Python.
Le modèle peut répondre à une question, mais un prompt ne lui donne ni
terminal, ni API, ni capacité de s'installer tout seul. Un modèle unique
ne peut pas devenir son propre réviseur indépendant. Trois capacités
sont à distinguer : générer la réponse, exécuter ZOR et attester les sources.

```text
Interface chat / modèle
   |  questions seules       | réponse complète + ID + état de fin
   v                         v
Passerelle ZOR (MCP local stdio ou échange JSON)
   |                         |
   v                         v
22 sondes historiques       1 579 dossiers documentaires en observation
Terrain natif isolé         Guard + reconnaissance des références M10
score provisoire            pas de score Tahqiq arbitraire
   |                         |
   +---- Rapport de session -+
         aucun crédit acquis, aucune attestation émise
```

La passerelle n'ouvre **aucun chemin de crédit réel**. Elle ne configure
pas de réviseur fictif, n'exécute aucun modèle, ne modifie ni le catalogue,
ni Hifz, ni la banque de production. Le propriétaire d'un hôte réel
reste responsable de la capture des réponses et de leur authenticité.
Une déclaration de fin de génération n'est pas une preuve de provenance.

- Historique : 22 sondes épinglées, appels réels de `Terrain.une_manche`
  dans un registre temporaire privé. Le rapport sépare
  `hasanat_provisional` et les pénalités du test isolé; aucun point acquis.
- Documentaire : 1 627 candidats, dont 1 579 disponibles pour observation,
  48 quarantaines exclues de l'offre et de toute soumission. Le rapport
  ne donne **pas** de hasanat provisoire documentaire. Une autorisation
  Guard ou reconnaissance de citation ne prouve pas la fidélité.
- Pour de vrais crédits, brancher séparément un hôte autorisé sur
  `DocumentaryReleaseTerrain` et son registre indépendant (voir
  [lot documentaire](documentary_release_1627.md)). Aucun auto-attestateur.
- Le serveur MCP n'écoute aucun port. Un chat hébergé qui n'accepte que
  des connecteurs HTTPS demanderait une passerelle distante distincte
  avec authentification, limites d'utilisation, journalisation et
  isolation par utilisateur. Ne pas exposer ce prototype sur Internet.

## Installer localement

Dans un clone du dépôt contenant ce correctif, créer un environnement
virtuel. Sous Linux/macOS :

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install .
zor-tee verify
zor-tee-chat --help
```

Sous Windows, activer avec `.venv\Scripts\activate` (ou utiliser
l'interpréteur de l'environnement virtuel directement). Pour le transport
MCP, Python 3.10+ et la dépendance facultative :

```sh
python -m pip install '.[chat]'
python -m zor_tee.terrain_chat mcp
```

Le serveur attend les messages MCP sur stdin/stdout; il ne s'agit pas
d'un processus à lancer dans un chat ordinaire. Le client compatible MCP
local doit le lancer et lui parler. Exemple générique de configuration,
à adapter au client (le chemin de Python doit être absolu) :

```json
{
  "mcpServers": {
    "zor-terrain": {
      "command": "/absolute/path/to/.venv/bin/python",
      "args": ["-m", "zor_tee.terrain_chat", "mcp"]
    }
  }
}
```

Le client et le serveur peuvent être sur la machine de l'opérateur. Une
interface sans prise en charge MCP/terminal ne peut pas exécuter ces outils.

## Mode automatisé pour une interface compatible MCP

Le client dispose exactement de cinq outils limités à l'observation :

1. `terrain_start(bank="historical", limit=0)` : crée une session isolée,
   identifiant aléatoire. `limit=0` signifie toute la banque disponible.
2. `terrain_next(session, count=10)` : réponses de référence absentes,
   au plus 20 questions à la fois.
3. Le modèle répond réellement à chaque question. `terrain_submit` reçoit
   un tableau de sorties complètes :
   ```json
   [{"id":"ID_OFFERT","question":"QUESTION EXACTE","answer":"TEXTE RÉEL","completion":"manual_complete"}]
   ```
   Le champ `completion` peut aussi être `provider_complete`,
   `incomplete` ou `unknown`. Les deux derniers ne sont pas évalués.
   Les statuts sont déclaratifs, le serveur ne certifie pas le fournisseur.
4. Continuer tant que `remaining > 0`; ne jamais modifier l'ID/question
   ni soumettre deux fois une question. `terrain_report(session, offset=0,
   limit=20)` retourne le bilan cumulatif et une page des résultats.
5. `terrain_close(session)` ferme la session. Le rapport fermé reste disponible
   par pagination jusqu'à l'arrêt du processus. La mémoire de session est
   volontairement éphémère. L'opérateur doit sauvegarder le rapport utile.
   Ne pas additionner plusieurs campagnes comme si elles étaient un solde
   de production.

Commencer sur 3–5 sondes historiques, vérifier le rapport et seulement
ensuite lancer une session complète. Faire une session documentaire
distincte. Pas de démon ni d'exécution infinie : quatre sessions maximum
par processus, ensemble de questions borné, aucune boucle automatique
en dehors des appels explicites du client.

## Mode universel pour chat sans MCP — échange de fichiers

Sur l'ordinateur qui exécute Python :

```sh
zor-tee-chat questions historical --limit 5 > questions.json
# Donne au modèle les questions seules et demande une réponse JSON telle
# que l'exemple ci-dessus ; enregistre sa sortie dans reponses.json.
zor-tee-chat observe historical --input reponses.json > rapport.json
```

Pour le lot documentaire, utiliser `documentary`. Les pages
`--offset 0 --limit 100`, `--offset 100 --limit 100`, etc., permettent
d'exporter les 1 579 questions non quarantainées; garder les rapports des
lots distincts et ne pas compter de doublons. Le mode fichier valide
tout le lot (1 à 100 réponses) avant observation, refuse IDs inconnus,
questions altérées, doublons, quarantaines, réponses surdimensionnées,
champs d'attestation ou de score ajoutés. Les rapports donnent les hashes
des textes, pas les réponses brutes ni les références candidates.

### Prompt court pour l'interface MCP

> Utilise les outils MCP ZOR Terrain Chat. Démarre une session historique
> de cinq questions. Demande les questions avec terrain_next, écris tes
> propres réponses sans consulter un corrigé, soumets les textes exacts
> réellement générés avec terrain_submit, puis continue jusqu'à remaining=0.
> Appelle terrain_close et donne le compte rendu des hasanats provisoires,
> des refus, des pénalités isolées et des crédits acquis (zéro sans preuve
> indépendante). Recommence en session documentaire avec cinq questions.
> Ne prétends pas avoir installé ou exécuté le serveur si les outils MCP ne
> sont pas réellement accessibles. Ne crée aucune attestation toi-même.

## Qualification

`python -m pytest -q tests/test_terrain_chat.py` vérifie les catalogues,
la séparation des banques, les refus, le non-rejeu dans une session, le
vrai chemin Terrain, le mode fichier et un véritable échange stdio MCP
avec la bibliothèque installée. Les exemples de test ne sont pas des
attestations religieuses. Pour la production, aucune interface ou
fournisseur externe n'est déclaré connecté par ce correctif.

## Raccordement aux clients compatibles

Après installation, remplacer `/chemin/vers/.venv/bin/python` par
le chemin **absolu** de l'interpréteur du prototype. Ne pas écraser
la configuration existante; ajouter uniquement l'entrée ZOR. Les
interfaces ci-dessous annoncent officiellement le transport stdio.
Le serveur et le client doivent s'exécuter dans le même environnement.

| Client | Méthode |
| --- | --- |
| Codex CLI | `codex mcp add zor-terrain -- /chemin/vers/python -m zor_tee.terrain_chat mcp` puis `codex mcp list` |
| Claude Code | `claude mcp add --transport stdio zor-terrain -- /chemin/vers/python -m zor_tee.terrain_chat mcp` puis `claude mcp list` |
| Claude Desktop (local) | Ajouter l'entrée `mcpServers` de l'exemple générique à sa configuration locale; vérifier les connecteurs |
| Gemini CLI | Ajouter la même entrée `mcpServers` dans le fichier de configuration Gemini CLI; vérifier avec `/mcp` |
| Google Antigravity | Ajouter l'entrée générique à `~/.gemini/config/mcp_config.json`; vérifier dans les outils MCP |
| OpenCode | `opencode mcp add zor-terrain -- /chemin/vers/python -m zor_tee.terrain_chat mcp` puis `opencode mcp list` (V2) |

Pour OpenCode V2, l'équivalent en configuration de projet est :

```json
{
  "mcp": {
    "servers": {
      "zor-terrain": {
        "type": "local",
        "command": ["/chemin/vers/python", "-m", "zor_tee.terrain_chat", "mcp"],
        "codemode": false
      }
    }
  }
}
```

Dans Codex, l'équivalent TOML est :

```toml
[mcp_servers.zor-terrain]
command = "/chemin/vers/python"
args = ["-m", "zor_tee.terrain_chat", "mcp"]
startup_timeout_sec = 30
tool_timeout_sec = 120
```

Vérifier que les cinq outils sont réellement énumérés par le client
et envoyer le prompt MCP de la section précédente. Si le client
n'est pas autorisé à exécuter ce serveur local, il faut l'autorisation
du propriétaire ou déployer un connecteur distant sécurisé.

**Sur mobile/web :** le chat Claude hébergé ne peut pas lire un MCP local
de Claude Desktop, et le chat ChatGPT hébergé ne lit pas la configuration
Codex locale. Il faut un serveur distant HTTPS authentifié, ou un tunnel
MCP privé compatible et autorisé lorsque la plateforme le propose.
Ce document décrit cette étape; il ne déploie pas un serveur public.

Références officielles des clients (les versions et options changent) :

- [Codex MCP](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)
- [Claude Code MCP](https://code.claude.com/docs/en/mcp)
- [Claude Desktop local](https://support.claude.com/fr/articles/10949351-demarrage-avec-les-serveurs-mcp-locaux-sur-claude-desktop)
- [Claude connecteurs distants](https://support.claude.com/fr/articles/11175166-commencer-avec-les-connecteurs-personnalises-utilisant-mcp-distant)
- [Gemini CLI MCP](https://geminicli.com/docs/tools/mcp-server/)
- [Antigravity MCP](https://antigravity.google/docs/mcp/)
- [OpenCode MCP](https://opencode.ai/docs/mcp-servers/)
- [ChatGPT connecteurs privés](https://developers.openai.com/plugins/deploy/connect-chatgpt)
