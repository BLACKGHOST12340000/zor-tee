#!/usr/bin/env bash
# Boucle de remplissage gravure : passes --reprendre successives jusqu'à
# complétude du journal.
# Discipline observée en grande échelle : le quota API s'ouvre par fenêtres
# courtes (~quelques dizaines d'appels) séparées de cooldowns (~2-3 min, 429).
# Donc : portillon par ping — une passe ne démarre QUE dans une fenêtre
# ouverte, et chaque passe est bornée dans le temps.
set -u
cd /home/z/my-project/zor-tee
# CIBLE = tâches totales de la banque ACTIVE (prompts × modes × candidats),
# recalculée à chaque lancement — suit automatiquement l'élargissement de la
# banque (v10.10.3 : 92 prompts × 2 × 3 = 552) ; surchargeable via CIBLE=N.
CIBLE="${CIBLE:-$(python3 -c "
import sys
sys.path.insert(0, 'src')
from zor_tee import tahqiq as T
print(sum(len(s.texts()) for s in T._active()) * 6)
")}"
JOURNAL="datasets/gravure_mixte_c3_journal.jsonl"
LOG=/tmp/gravure_boucle.log

attendre_fenetre() {
  for i in $(seq 1 12); do
    if timeout 60 z-ai chat -p "Réponds : ok" -o /tmp/ping_boucle.json 2>/dev/null; then
      echo "    fenêtre ouverte (cycle $i)"
      return 0
    fi
    sleep 75
  done
  return 1
}

for passe in $(seq 1 15); do
  n=$(grep -c . "$JOURNAL" 2>/dev/null || echo 0)
  echo "=== passe $passe : $n/$CIBLE ==="
  if [ "$n" -ge "$CIBLE" ]; then
    echo "COMPLET — $CIBLE/$CIBLE engrangées"
    break
  fi
  if ! attendre_fenetre; then
    echo "    fenêtre toujours fermée (~15 min de ping) — nouvelle tentative à la passe suivante"
    continue
  fi
  timeout 1200 python3 -u scripts/generer_dataset_modele.py \
    --mode mixte --candidats 3 --parallele 1 --reprendre \
    --sortie datasets/gravure_mixte_c3.jsonl >> "$LOG" 2>&1
  n2=$(grep -c . "$JOURNAL" 2>/dev/null || echo 0)
  echo "    -> $n2/$CIBLE"
  if [ "$n2" -eq "$n" ]; then
    echo "    aucun progrès — cooldown 120 s avant nouveau portillon"
    sleep 120
  fi
done
echo "=== fin de boucle : $(grep -c . "$JOURNAL")/$CIBLE ==="
