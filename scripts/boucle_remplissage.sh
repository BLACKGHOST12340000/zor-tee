#!/usr/bin/env bash
# Boucle de remplissage gravure : passes --reprendre successives jusqu'à
# complétude du journal.
# Discipline observée en grande échelle : le quota API s'ouvre par fenêtres
# courtes (~quelques dizaines d'appels) séparées de cooldowns (~2-3 min, 429).
# Donc : portillon par ping — une passe ne démarre QUE dans une fenêtre
# ouverte, et chaque passe est bornée dans le temps.
set -u
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [ "$#" -lt 1 ] || [ "$1" != "--collecte" ] || [ "$#" -gt 3 ]; then
  echo "Usage : $0 --collecte [journal] [sortie.candidate.json] (appels modèle)" >&2
  exit 2
fi
JOURNAL="${2:-gravure_collecte_journal.jsonl}"
SORTIE="${3:-gravure_collecte.candidate.json}"
case "$SORTIE" in
  *.candidate.json) ;;
  *) echo "Sortie refusée : extension .candidate.json obligatoire." >&2; exit 2 ;;
esac
case "${JOURNAL##*/}" in
  journal.jsonl|*_journal.jsonl) ;;
  *) echo "Journal refusé : nom journal.jsonl ou suffixe _journal.jsonl obligatoire." >&2; exit 2 ;;
esac
# CIBLE = tâches totales de la banque ACTIVE (prompts × modes × candidats),
# recalculée à chaque lancement — suit automatiquement l'élargissement de la
# banque (v10.10.3 : 92 prompts × 2 × 3 = 552) ; surchargeable via CIBLE=N.
CIBLE="${CIBLE:-$(python3 -c "
import sys
sys.path.insert(0, sys.argv[1])
from zor_tee import tahqiq as T
print(sum(len(s.texts()) for s in T._active()) * 6)
" "$ROOT/src")}"
LOG="$(mktemp "${TMPDIR:-/tmp}/gravure_boucle.XXXXXX")" || exit 1
PING="$(mktemp "${TMPDIR:-/tmp}/gravure_ping.XXXXXX")" || exit 1
trap 'rm -f -- "$PING"' EXIT
echo "Journal de collecte : $LOG"

attendre_fenetre() {
  for i in $(seq 1 12); do
    if timeout 60 z-ai chat -p "Réponds : ok" -o "$PING" 2>/dev/null; then
      echo "    fenêtre ouverte (cycle $i)"
      return 0
    fi
    sleep 75
  done
  return 1
}

for passe in $(seq 1 15); do
  n=$(grep -c . "$JOURNAL" 2>/dev/null)
  n=${n:-0}
  echo "=== passe $passe : $n/$CIBLE ==="
  if [ "$n" -ge "$CIBLE" ]; then
    echo "COMPLET — $CIBLE/$CIBLE engrangées"
    break
  fi
  if ! attendre_fenetre; then
    echo "    fenêtre toujours fermée (~15 min de ping) — nouvelle tentative à la passe suivante"
    continue
  fi
  REPRISE=()
  if [ -f "$JOURNAL" ]; then REPRISE=(--reprendre); fi
  timeout 1200 python3 -u "$ROOT/scripts/generer_dataset_modele.py" \
    --mode mixte --candidats 3 --parallele 1 "${REPRISE[@]}" \
    --journal "$JOURNAL" --sortie "$SORTIE" >> "$LOG" 2>&1
  n2=$(grep -c . "$JOURNAL" 2>/dev/null)
  n2=${n2:-0}
  echo "    -> $n2/$CIBLE"
  if [ "$n2" -eq "$n" ]; then
    echo "    aucun progrès — cooldown 120 s avant nouveau portillon"
    sleep 120
  fi
done
n=$(grep -c . "$JOURNAL" 2>/dev/null)
echo "=== fin de boucle : ${n:-0}/$CIBLE, candidats non attestés ==="
