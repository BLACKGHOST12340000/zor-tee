"""Entrée autonome. Aucun paquet tiers ni serveur."""
import sys
import dossiers,equilibre,graphes
from pathlib import Path
if len(sys.argv)<3 or sys.argv[1] not in ('chaines','chat','equilibre'):
    raise SystemExit('Modes : chaines DOSSIER | chat DOSSIER [--reponses ...] | equilibre DOSSIER [--reponses ...]')
mode=sys.argv.pop(1)
if mode=='chaines':
    if len(sys.argv)!=2:raise SystemExit('Dossier neuf requis')
    graphes.bench(Path(sys.argv[1]))
elif mode=='chat':dossiers.main()
else:equilibre.main()
