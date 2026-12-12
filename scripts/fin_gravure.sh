#!/usr/bin/env bash
# Finalisation de la gravure — v10.11.1
# Prérequis : journal complet (552/552) via boucle_remplissage.sh.
# Enchaîne : reconstruction intégrale depuis le journal (AUCUN appel API) →
# validations (batterie découvertes, tahqiq, pytest) → commit + push.
set -eu
cd /home/z/my-project/zor-tee

JOURNAL="datasets/gravure_mixte_c3_journal.jsonl"
CIBLE="${CIBLE:-552}"
n=$(grep -c . "$JOURNAL")
echo "=== journal : $n/$CIBLE ==="
if [ "$n" -lt "$CIBLE" ]; then
  echo "INCOMPLET — lancer d'abord : bash scripts/boucle_remplissage.sh"
  exit 1
fi

echo "=== 1. reconstruction intégrale depuis le journal (v10.11.1) ==="
python3 scripts/snapshot_from_journal.py

echo "=== 2. batterie des découvertes (D5 sur le dataset reconstruit) ==="
python3 scripts/batterie_decouvertes_audit.py | tail -2

echo "=== 3. batterie tahqiq ==="
python3 scripts/batterie_stress_tahqiq.py | grep RÉSULTAT

echo "=== 4. suite pytest ==="
PYTHONPATH=src python3 -m pytest tests/ -q --no-header 2>&1 | tail -1

echo "=== 5. commit + push ==="
git add -A
git commit -q -m "gravure: journal complet 552/552 — dataset reconstruit intégrale via dataset_from_reports v10.11.1 (squelette-seul, charpente trilingue) ; validations : batterie découvertes + tahqiq + suite" || true
# Securité (Push Protection) : JAMAIS de token dans les fichiers versionnés —
# GH_TOKEN doit être présent dans l'environnement au moment de l'exécution.
: "${GH_TOKEN:?Définir GH_TOKEN dans l'environnement avant l'exécution}"
GIT_TERMINAL_PROMPT=0 git -c credential.helper='!f() { echo "username=x-access-token"; echo "password=$GH_TOKEN"; }; f' push origin master 2>&1 | tail -1
git log --oneline -1
echo "=== FINALISÉ ==="
