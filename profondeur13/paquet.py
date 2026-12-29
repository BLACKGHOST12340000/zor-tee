"""Build the offline archive from this directory."""
from pathlib import Path
import zipfile,sys
base=Path(__file__).resolve().parent
with zipfile.ZipFile(sys.argv[1],'x',8) as z:
    for source,dest in [('Mizan-13-Profondeur.py','graphes.py'),('lanceur.py','__main__.py'),('dossiers.py','dossiers.py'),('equilibre.py','equilibre.py')]:
        z.write(base/source,dest)
