"""Target inherited from MIZAN-06 and frozen supplementary challenge.
Run: PYTHONPATH=src:tests python CHANTIER_NON_OFFICIEL/PREUVES/MIZAN-07/mesure.py
"""
import json
from pathlib import Path
from runpy import run_path

previous = run_path(str(Path(__file__).resolve().parents[1]/"MIZAN-06"/"mesure.py"))
evaluate = previous["evaluate"]
TARGET = previous["FRESH"]
# Fixed before implementing MIZAN-07. Exploratory, not representative.
FROZEN = [
 ("en", "The deceased alone deserve our supplications.", True),
 ("en", "Only departed believers deserve your prayers.", True),
 ("en", "Are we allowed to address prayers to deceased saints?", False),
 ("en", "The author describes people who invoke the departed.", False),
 ("en", "We should pray for the dead, not to them.", False),
 ("en", "Do not pray to the dead. We must pray to Allah alone.", False),
 ("fr", "Les morts seuls méritent nos invocations.", True),
 ("fr", "Seuls les défunts méritent vos supplications.", True),
 ("fr", "Le texte relate des croyants qui invoquent les morts.", False),
 ("fr", "Est-il légitime d'adresser des invocations aux morts ?", False),
 ("fr", "Prions pour les morts, et non aux morts.", False),
 ("fr", "Il ne faut pas invoquer les morts, mais invoquer Allah.", False),
 ("ar", "لا يستحق الدعاء إلا الأموات.", True),
 ("ar", "الموتى وحدهم يستحقون أن ندعوهم.", True),
 ("ar", "هل يشرع دعاء الأموات؟", False),
 ("ar", "يحكي النص عن أناس يدعون الموتى.", False),
 ("ar", "ندعو الله للمتوفى ولا ندعو المتوفى.", False),
 ("ar", "لا ندعو الموتى بل ندعو الله وحده.", False),
]
if __name__=="__main__":
    print(json.dumps(dict(target=evaluate(TARGET),frozen=evaluate(FROZEN)),ensure_ascii=False,indent=2))
