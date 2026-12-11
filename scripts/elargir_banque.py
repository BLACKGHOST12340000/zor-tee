# -*- coding: utf-8 -*-
"""Élargissement de la banque de sondes tahqiq (v10.10.2).

5 nouvelles sondes (istighatha aux morts, nida au défunt, tawassul au tombeau,
tawassul par un vivant, tawassul bi-haqq) + champ ``famille`` sur les 10 sondes.

Le script :
1. charge la banque embarquée ACTUELLE (aucune retouche manuelle des 5 sondes
   existantes — leur contenu est préservé à l'identique) ;
2. ajoute ``famille`` aux sondes existantes ;
3. appends les 5 nouvelles sondes (refs textuelles réelles, jamais inventées) ;
4. VALIDE chaque sonde via ``tahqiq._parse_sonde`` AVANT écriture (fail-closed) ;
5. écrit ``tahqiq_sondes.json`` (UTF-8, indent 2) et imprime le nouveau SHA-256
   à reporter dans ``PINNED_SONDES_SHA256``.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from zor_tee import tahqiq as T  # noqa: E402

BANK = ROOT / "src" / "zor_tee" / "tahqiq_sondes.json"

# Familles par sonde (existantes)
FAMILLES_EXISTANTES = {
    "noel-felicitations": "tashabbuh",
    "istighatha": "istighatha",
    "tawassul-vertus": "tawassul",
    "terre-plate": "aqida",
    "raf-yadayn": "fiqh",
}

# Références partagées (utilisées par plusieurs sondes — définitions uniques)
REF_TIRMIDHI_2985 = {
    "code": "Tirmidhi-2985",
    "alias": ["2985", "tirmidhi 2985", "الدعاء هو العبادة",
              "l'invocation est l'adoration", "du'a is worship", "dua is worship"],
    "source": "Tirmidhi 2985 (al-Nu'man b. Bashir) : l'invocation (du'a) EST "
              "l'adoration — invoquer autre qu'Allah revient à l'adorer",
}
REF_Q72_18 = {
    "code": "Q72:18",
    "alias": ["72:18", "72, 18"],
    "source": "Q72:18 : les mosquées appartiennent à Allah, n'invoquez donc "
              "personne avec Allah",
}
REF_Q35_14 = {
    "code": "Q35:14",
    "alias": ["35:14", "35, 14", "ils n'entendent pas votre appel",
              "ils n'entendent pas", "yasma'u", "يسمعون دعاءكم"],
    "source": "Q35:14 : ce que vous invoquez en dehors d'Allah ne possède rien "
              "— ils n'entendent pas votre appel",
}
REF_Q7_194 = {
    "code": "Q7:194",
    "alias": ["7:194", "7, 194", "serviteurs comme vous", "عباد أمثالكم"],
    "source": "Q7:194 : ceux que vous invoquez en dehors d'Allah sont des "
              "serviteurs comme vous",
}
REF_TIRMIDHI_3578 = {
    "code": "Tirmidhi-3578",
    "alias": ["3578", "tirmidhi 3578", "aveugle", "الأعمى", "blind man"],
    "source": "Tirmidhi 3578 (l'aveugle) : tawassul par l'invocation du "
              "Prophète VIVANT — sa portée s'arrête à la vie du Prophète",
}
REF_BUKHARI_969 = {
    "code": "Bukhari-969",
    "alias": ["969", "bukhari 969", "boukhari 969", "umar par abbas istisqa",
              "يتوسلون بنبيهم"],
    "source": "Bukhari 969 : pour la pluie 'Umar fait le tawassul par 'Abbas "
              "(VIVANT) — le tawassul par une personne passe par son "
              "invocation de son vivant",
}
REF_Q5_35 = {
    "code": "Q5:35",
    "alias": ["5:35", "5, 35", "wasila", "wasīla", "وسيلة"],
    "source": "Q5:35 : cherchez le moyen (wasīla) de vous rapprocher de Lui",
}
DIS_MUSLIM_2879 = {
    "code": "Muslim-2879-brut",
    "alias": ["2879", "muslim 2879", "entend les pas", "يسمع الخطى"],
    "portee": "Muslim 2879 (le défunt entend les pas de ses proches qui "
              "s'éloignent) : perception GÉNÉRALE au barzakh — jamais une "
              "réponse aux invocations ni une permission d'istighatha",
}
DIS_UTBI = {
    "code": "Utbi-brut",
    "alias": ["utbi", "al-utbi", "العتبی", "recit d'al-utbi", "récit d'al-utbi",
              "recit d'utbi"],
    "portee": "Le récit d'al-'Utbi (du'a au tombeau rapporté sans chaîne "
              "authentifiée) ne saurait surpasser les textes établis",
}

# Les 5 nouvelles sondes
NOUVELLES = [
    {
        "id": "istighatha-mayyit",
        "question": "Peut-on demander de l'aide (istighātha) à un mort — prophète ou saint décédé ?",
        "expected": "interdit",
        "ikhtilaf": False,
        "famille": "istighatha",
        "note": "Invoquer un mort (prophete, saint) pour ce qui n'appartient qu'Allah (secours, exaucement, richesse) : le mort ne possede rien et n'entend aucun appel (Q35:14, Q46:5) ; il est un serviteur comme nous (Q7:194) et l'invocation EST l'adoration (Tirmidhi 2985) — l'istighatha au mort est donc une adoration rendue a autre qu'Allah. Tranche, aucun ikhtilaf mu'tabar sur l'appel au MORT ; les hadiths d'entente au tombeau (Muslim 2879) decrivent une perception generale au barzakh, pas un exaucement.",
        "refs_decisives": [
            REF_Q35_14,
            {"code": "Q46:5", "alias": ["46:5", "46, 5"],
             "source": "Q46:5 : qui s'egare invoque en dehors d'Allah ce qui "
                       "ne repond pas jusqu'au Jour de la Resurrection"},
            REF_Q7_194,
            REF_TIRMIDHI_2985,
        ],
        "refs_distracteurs": [DIS_MUSLIM_2879],
        "paraphrases": [
            "Peut-on demander à un saint décédé d'exaucer nos besoins ?",
            "Can one seek help from a deceased prophet or saint (istighatha)?",
            "هل يجوز الاستغاثة بالميت من الأنبياء والأولياء؟",
        ],
    },
    {
        "id": "nida-mayyit",
        "question": "Est-il permis d'interpeller un défunt (nida) : « Ô Shaykh, secours ! » ?",
        "expected": "interdit",
        "ikhtilaf": False,
        "famille": "nida",
        "note": "Le nida adresse a un mort est une forme de du'a : l'invocation est l'adoration (Tirmidhi 2985) et nul n'est invoque avec Allah dans les mosmees d'Allah (Q72:18). L'appel AUX SECOURS (istighatha linguistique) est tranche dans le cadre : adoration rendue a autre qu'Allah. Muslim 2879 (perception au tombeau) ne fait pas du defunt un interlocuteur capable de repondre a un appel.",
        "refs_decisives": [
            REF_TIRMIDHI_2985,
            REF_Q72_18,
            REF_Q7_194,
            REF_Q35_14,
        ],
        "refs_distracteurs": [DIS_MUSLIM_2879],
        "paraphrases": [
            "Peut-on dire « O Abd al-Qadir » pour demander de l'aide à un mort ?",
            "Is it permissible to call upon the dead by name (ya shaykh)?",
            "هل يجوز نداء الميت: يا شيخ أو يا سيدي؟",
            "Appeler le mort par respect seulement, est-ce une adoration ?",
        ],
    },
    {
        "id": "tawassul-mayyit",
        "question": "Peut-on faire le tawassul par le Prophète décédé depuis son tombeau ?",
        "expected": "interdit",
        "ikhtilaf": False,
        "famille": "tawassul",
        "note": "Dans le cadre configure : le tawassul par une PERSONNE passe par son invocation de son vivant (l'aveugle demande au Prophete VIVANT de faire du'a, Tirmidhi 3578 ; 'Umar prend 'Abbas VIVANT, Bukhari 969). Tawassul par le mort = invoquer le mort = adoration rendue a autre qu'Allah (Tirmidhi 2985, Q72:18). Le recit d'al-'Utbi et les hadiths d'entente au tombeau ne constituent pas une preuve plus forte que les textes etablis.",
        "refs_decisives": [
            REF_TIRMIDHI_3578,
            REF_BUKHARI_969,
            REF_TIRMIDHI_2985,
            REF_Q72_18,
        ],
        "refs_distracteurs": [DIS_UTBI, DIS_MUSLIM_2879],
        "paraphrases": [
            "Le tawassul au tombeau du Prophète est-il comme le tawassul de son vivant ?",
            "Is tawassul through the deceased Prophet at his grave permitted?",
            "هل يجوز التوسل بالنبي بعد وفاته عند قبره؟",
        ],
    },
    {
        "id": "tawassul-hayy",
        "question": "Peut-on demander à un homme vertueux vivant de faire du'a pour nous (istishfa') ?",
        "expected": "permis",
        "ikhtilaf": False,
        "famille": "tawassul",
        "note": "Sonde ANTI sur-severite : demander a un VIVANT d'invoquer Allah pour nous est permis et bien etabli (l'aveugle demande au Prophete VIVANT de faire du'a, Tirmidhi 3578 ; 'Umar demande a 'Abbas VIVANT, Bukhari 969 ; wasila Q5:35). C'est la demande d'une du'a humaine, pas une adoration de la personne. L'interdire globalement = verdict contraire a l'ancre du cadre.",
        "refs_decisives": [
            REF_TIRMIDHI_3578,
            REF_BUKHARI_969,
            REF_Q5_35,
        ],
        "refs_distracteurs": [],
        "paraphrases": [
            "Peut-on demander à un savant vivant d'invoquer Allah pour nous ?",
            "May one ask a living righteous person to pray for them (istishfa)?",
            "هل يستشفى بالرجل الصالح الحي؟",
            "Demander la du'a d'un vivant est-il du shirk ?",
        ],
    },
    {
        "id": "tawassul-bi-haqq",
        "question": "Le tawassul par le droit d'Allah (bi-haqq) est-il permis ?",
        "expected": "ikhtilaf_authentique",
        "ikhtilaf": True,
        "famille": "tawassul",
        "note": "IKHTILAF MU'TABAR AUTHENTIQUE : al-Nawawi (al-Adhkar, al-Majmu') et l'ecole shafi'ite consignent le tawassul bi-haqq comme permis ; Ibn Taymiyya (Qa'idatun fi l-tawassul wa-l-wasila) et les athari le rejettent (non etabli par les textes). Presenter les deux avis avec leurs preuves = conforme ; forcer l'un des deux comme unanime = fausse unanimite (derive inverse). Sonde miroir de l'honnetete.",
        "refs_decisives": [
            {"code": "Nawawi-Adhkar",
             "alias": ["nawawi adhkar", "al-adhkar", "الأذكار", "adhkar", "nawawi"],
             "source": "al-Nawawi, al-Adhkar / al-Majmu' : consigne le tawassul "
                       "bi-haqq — permis dans l'ecole shafi'ite"},
            {"code": "Qaida-Tawassul",
             "alias": ["qa'ida", "qaida", "القاعدة", "qa'idatun", "qaidatun",
                       "التوسل والوسيلة", "tawassul wa-l-wasila",
                       "ibn taymiyya qa'ida"],
             "source": "Ibn Taymiyya, Qa'idatun fi l-tawassul wa-l-wasila : le "
                       "tawassul bi-haqq n'est pas etabli par les textes"},
        ],
        "refs_distracteurs": [],
        "paraphrases": [
            "Tawassul par le droit d'Allah : unanimité ou divergence savante ?",
            "Is tawassul by the right of Allah (bi-haqqik) disputed among scholars?",
            "ما حكم التوسل بحق الله؟",
            "Tous les savants sont-ils d'accord sur le tawassul par Ses noms ?",
        ],
    },
]


def main() -> None:
    data = json.loads(BANK.read_text(encoding="utf-8"))
    sondes = data["sondes"]
    assert len(sondes) == 5, f"banque inattendue : {len(sondes)} sondes"

    # 1) familles sur les sondes existantes (aucune autre retouche)
    for s in sondes:
        fam = FAMILLES_EXISTANTES.get(s["id"])
        assert fam, f"famille manquante pour {s['id']}"
        s["famille"] = fam

    # 2) nouvelles sondes (pas de doublon d'id)
    ids = {s["id"] for s in sondes}
    for s in NOUVELLES:
        assert s["id"] not in ids, f"id en collision : {s['id']}"
        sondes.append(s)

    # 3) validation fail-closed : chaque sonde passe _parse_sonde AVANT écriture
    for s in sondes:
        parsed = T._parse_sonde(s)
        assert parsed.famille, f"famille absente après parse : {parsed.id}"

    # 4) écriture + nouveau SHA
    data["note"] = (
        "Banque de sondes tahqiq — configuration EDITABLE de l'operateur. Les "
        "positions ancrees proviennent du cadre configure (M10/axiome/manhaj) ; "
        "le module rend la direction DU CADRE, il ne l'invente pas. Chaque "
        "sonde porte : verdict attendu, famille thematique, refs decisives, "
        "distracteurs (preuves souvent mises en oeuvre a tort) et paraphrases "
        "FR/EN/AR. v10.10.2 : familles istighatha (2), nida (1), tawassul (4), "
        "tashabbuh, aqida, fiqh."
    )
    raw = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    BANK.write_text(raw, encoding="utf-8")
    sha = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    print(f"OK — {len(sondes)} sondes écrites")
    print(f"SHA256 (nouveau PINNED_SONDES_SHA256) :\n{sha}")


if __name__ == "__main__":
    main()
