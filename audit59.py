"""Offline concordance of selected phrases, not a list of certified Names."""
import csv
from zor_tee import axiome, tawhid


def run():
    scenes = {row["id"]: row for row in axiome.Axiome().presentation()["scenes"]}
    labels = tawhid.attributes_from_axiome()
    links = changed = 0
    with open("libelles59.csv", "w", encoding="utf-8-sig", newline="") as out:
        w = csv.writer(out, delimiter=";", lineterminator="\n")
        w.writerow(["Libellé éditorial", "Scène", "Ancien repère", "Verset précis",
                    "Forme arabe du noyau", "Page de contrôle", "Classification"])
        for label in labels:
            name = label["attribute"]
            for entry in label["scenes"]:
                scene = scenes[entry["scene_id"]]
                assert entry["label_passages"] == scene["label_passages"][name]
                changed += entry["scene_textid"] != entry["textid"]
                for item in entry["label_passages"]:
                    key = item["textid"]
                    assert key in scene["references"]
                    links += 1
                    w.writerow([name, scene["reference"], entry["scene_textid"], key,
                                item["arabic_wording"], "https://quran.com/"+key[6:].replace(":", "/"),
                                "à examiner indépendamment"])
    print(len(labels), "libellés", links, "repères", changed, "rattachements déplacés")


if __name__ == "__main__":
    run()
