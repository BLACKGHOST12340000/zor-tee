#!/usr/bin/env bash
# Point d'entrée historique conservé : analyse hors ligne, sans gravure.
set -eu
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [ "$#" -gt 2 ]; then
  echo "Usage : $0 [journal] [sortie.candidate.json]" >&2
  exit 2
fi
JOURNAL="${1:-$ROOT/datasets/gravure_mixte_c3_journal.jsonl}"
SORTIE="${2:-gravure_snapshot.candidate.json}"
case "$SORTIE" in
  *.candidate.json) ;;
  *) echo "Sortie refusée : extension .candidate.json obligatoire." >&2; exit 2 ;;
esac
python3 "$ROOT/scripts/snapshot_gravure.py" "$JOURNAL" "$SORTIE"
echo "Candidats non attestés ; aucun entraînement ni publication."
