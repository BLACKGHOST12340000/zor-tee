"""Isnad module: structural diagnostics for declared transmission chains.

The registry supplies narrator profiles, not authenticated transmissions.
This module does not receive or certify a hadith's text, edition or source.
Its ranks and comparison labels are diagnostic, never textual evidence.

Evaluates chains against the 5 Shurut al-Sahih (Ibn al-Salah):
1. Ittisal al-Sanad (continuity, detecting Mursal, Munqati', Mu'dal, Mu'allaq, Tadlis)
2. 'Adalat al-Ruwat (integrity: Sahabi, Thiqah, Saduq, Majhul, Matruk, Kadhdhab)
3. Dabt al-Ruwat (precision: Sahih vs Hasan vs Da'if)
4. 'Adam al-Shudhudh (externally supplied flag for a contrary stronger account)
5. 'Adam al-'Illah (known structural defects and externally supplied flag)

Supports comparing two hadiths/chains for:
- Mutaba'ah (same Sahabi, parallel supporting chain)
- Shahid (independent Sahabi supporting chain)
- Taqwiyah / Elevation (two mild Da'if -> Hasan li-ghayrihi; two Hasan -> Sahih li-ghayrihi)
- Refusal of elevation when Mawdu' (Kadhdhab) or Da'if Jiddan (Matruk) is present
- Shadh vs Mahfuz and Munkar vs Ma'ruf conflict resolution
"""

from dataclasses import dataclass, field, fields
from typing import Dict, List, Optional, Tuple

import re
import unicodedata

from ._textnorm import ensure_str, strip_invisible


GRADE_RANK: Dict[str, int] = {
    "mawdu": 0,
    "daif_jiddan": 1,
    "daif": 2,
    "hasan_li_ghayrihi": 3,
    "hasan": 4,
    "sahih_li_ghayrihi": 5,
    "sahih": 6,
}

GRADE_LABELS_FR: Dict[str, str] = {
    "sahih": "Sahih li-dhatihi (Authentique par lui-même)",
    "sahih_li_ghayrihi": "Sahih li-ghayrihi (Authentique par renforcement)",
    "hasan": "Hasan li-dhatihi (Bon par lui-même)",
    "hasan_li_ghayrihi": "Hasan li-ghayrihi (Bon par renforcement)",
    "daif": "Da'if (Faible)",
    "daif_jiddan": "Da'if Jiddan (Très faible / Délaissé)",
    "mawdu": "Mawdu' (Fabriqué / Apocryphe)",
}

NARRATOR_GRADE_SCORE: Dict[str, int] = {
    "sahabi": 6,
    "thiqah_thabt": 6,
    "thiqah": 5,
    "saduq": 4,
    "saduq_yahim": 3,
    "layyin": 3,
    "daif": 2,
    "majhul_hal": 2,
    "majhul_ayn": 2,
    "matruk": 1,
    "muttaham": 1,
    "kadhdhab": 0,
}

EXPLICIT_HEARING_WORDS = {
    "haddathana", "haddathani", "akhbarana", "akhbarani",
    "sami'tu", "samitu", "حدثنا", "حدثني", "أخبرنا", "سمعت",
}

IMPLICIT_WORDINGS = {"'an", "an", "qala", "عن", "قال"}
BREAK_WORDINGS = {"balaghani", "munqati", "inqiṭa", "ruwiya", "يذكر", "يروى", "بلا"}


def _wording(value: str) -> str:
    # Canonicalize the spelling of the supplied word only. Missing hearing
    # remains missing; no new word or transmission is inferred.
    text = unicodedata.normalize("NFD", value.strip().casefold())
    return "".join(char for char in text if not unicodedata.combining(char)).replace("’", "'")


_EXPLICIT_HEARING = frozenset(_wording(word) for word in EXPLICIT_HEARING_WORDS)
_BREAK_WORDING = frozenset(_wording(word) for word in BREAK_WORDINGS)
_NO_AUTOMATIC_ELEVATION = frozenset({
    "NO_ISNAD", "CHAIN_TOO_LONG", "MUALLAQ_SINGLE_LINK", "NARRATEUR_DUPLIQUE_CIRCULAIRE",
    "MUALLAQ_MUDAL", "MUDAL_GAP", "MUNQATI_GAP", "MURSAL", "CHRONO_IMPOSSIBLE",
    "TABAQAH_INVERSION", "MAJHUL", "TADLIS_ANANAH", "INQITA_WORDING",
})


@dataclass
class NarratorProfile:
    name: str
    grade: str = "thiqah"
    tabaqah: int = 3  # 1=Sahabi, 2=Kubra Tabi'i, 3=Wusta Tabi'i, 4=Atba', 5=Muhaddith
    death_year_ah: Optional[int] = None
    is_mudallis: bool = False
    tadlis_tier: int = 0  # 1..5 (Ibn Hajar: >=3 requires explicit sama')
    notes: str = ""


@dataclass
class ChainLinkInput:
    narrator: str
    wording: str = "'an"  # conservative default: never invent explicit audition evidence
    grade: Optional[str] = None
    tabaqah: Optional[int] = None
    death_year_ah: Optional[int] = None
    is_mudallis: Optional[bool] = None
    tadlis_tier: Optional[int] = None


@dataclass
class ChainAnalysis:
    hadith_id: str
    title: str
    grade: str
    grade_label: str
    score: int
    shurut: Dict[str, bool]
    defects: List[str] = field(default_factory=list)
    defect_codes: List[str] = field(default_factory=list)
    sahabi: Optional[str] = None
    narrators: List[Dict] = field(default_factory=list)
    elevatable: bool = False
    # Legacy field retained in reports; only an external source attestation
    # could establish proof. An Isnad rank must not set it to true.
    acceptable_as_proof: bool = field(default=False, init=False)
    chain_structurally_acceptable: bool = False
    text_attested: bool = field(default=False, init=False)


@dataclass
class ComparisonResult:
    hadith_a: ChainAnalysis
    hadith_b: ChainAnalysis
    relationship: str  # structural relation, or unassessed / distinct_topics
    relationship_label_fr: str
    winner: str  # A | B | both_structurally_acceptable | mutually_elevated | both_rejected | independent
    effective_grade_a: str
    effective_grade_b: str
    shared_sahabi: Optional[str]
    common_narrators: List[str]
    verdict_fr: str
    rationale: List[str] = field(default_factory=list)
    content_scope_confirmed: bool = False  # Scope supplied by the caller, not verified by this module.
    text_attested: bool = field(default=False, init=False)


# Curated Classical Rijal Registry (sample spanning Sahaba -> Muhaddithun + defect profiles)
_RIJAL_REGISTRY: Dict[str, NarratorProfile] = {
    "umar ibn al-khattab": NarratorProfile("Umar ibn al-Khattab", "sahabi", 1, 23),
    "aisha bint abi bakr": NarratorProfile("Aisha bint Abi Bakr", "sahabi", 1, 58),
    "abu hurayrah": NarratorProfile("Abu Hurayrah", "sahabi", 1, 57),
    "abdullah ibn umar": NarratorProfile("Abdullah ibn Umar", "sahabi", 1, 73),
    "abdullah ibn abbas": NarratorProfile("Abdullah ibn Abbas", "sahabi", 1, 68),
    "anas ibn malik": NarratorProfile("Anas ibn Malik", "sahabi", 1, 93),
    "jabir ibn abdillah": NarratorProfile("Jabir ibn Abdillah", "sahabi", 1, 78),
    "alqamah ibn waqqas": NarratorProfile("Alqamah ibn Waqqas", "thiqah", 2, 62),
    "sa'id ibn al-musayyab": NarratorProfile("Sa'id ibn al-Musayyab", "thiqah_thabt", 2, 94),
    "urwah ibn az-zubayr": NarratorProfile("Urwah ibn az-Zubayr", "thiqah_thabt", 2, 94),
    "al-hasan al-basri": NarratorProfile("Al-Hasan al-Basri", "thiqah", 2, 110, is_mudallis=True, tadlis_tier=2),
    "nafi' mawla ibn umar": NarratorProfile("Nafi' Mawla Ibn Umar", "thiqah_thabt", 3, 117),
    "muhammad ibn ibrahim at-taymi": NarratorProfile("Muhammad ibn Ibrahim at-Taymi", "thiqah", 3, 120),
    "ibn shihab az-zuhri": NarratorProfile("Ibn Shihab az-Zuhri", "thiqah_thabt", 3, 124, is_mudallis=True, tadlis_tier=1),
    "yahya ibn sa'id al-ansari": NarratorProfile("Yahya ibn Sa'id al-Ansari", "thiqah_thabt", 4, 143),
    "malik ibn anas": NarratorProfile("Malik ibn Anas", "thiqah_thabt", 5, 179),
    "sufyan ibn uyaynah": NarratorProfile("Sufyan ibn Uyaynah", "thiqah_thabt", 5, 198, is_mudallis=True, tadlis_tier=2),
    "shu'bah ibn al-hajjaj": NarratorProfile("Shu'bah ibn al-Hajjaj", "thiqah_thabt", 5, 160),
    "abdullah ibn al-mubarak": NarratorProfile("Abdullah ibn al-Mubarak", "thiqah_thabt", 5, 181),
    "al-humaydi": NarratorProfile("Abdullah ibn az-Zubayr al-Humaydi", "thiqah", 6, 219),
    "al-bukhari": NarratorProfile("Imam al-Bukhari", "thiqah_thabt", 7, 256),
    "muslim ibn al-hajjaj": NarratorProfile("Imam Muslim", "thiqah_thabt", 7, 261),
    "abu dawud": NarratorProfile("Imam Abu Dawud", "thiqah_thabt", 7, 275),
    "ahmad ibn hanbal": NarratorProfile("Imam Ahmad ibn Hanbal", "thiqah_thabt", 6, 241),
    # Saduq / Hasan-level & bridging narrators
    "abu munib al-jurashi": NarratorProfile("Abu Munib al-Jurashi", "thiqah", 2, 95),
    "abu salamah ibn abdur-rahman": NarratorProfile("Abu Salamah ibn Abdur-Rahman", "thiqah_thabt", 2, 94),
    "abdul-rahman ibn thabit ibn thawban": NarratorProfile("Abdul-Rahman ibn Thabit ibn Thawban", "saduq", 4, 165),
    "hassan ibn atiyyah": NarratorProfile("Hassan ibn Atiyyah", "thiqah", 3, 120),
    "abu al-nadr hashim ibn al-qasim": NarratorProfile("Abu al-Nadr Hashim ibn al-Qasim", "thiqah", 5, 207),
    "ismail ibn ja'far": NarratorProfile("Ismail ibn Ja'far", "thiqah_thabt", 5, 180),
    "qutaybah ibn sa'id": NarratorProfile("Qutaybah ibn Sa'id", "thiqah_thabt", 6, 240),
    "muhammad ibn amr ibn alqamah": NarratorProfile("Muhammad ibn Amr ibn Alqamah", "saduq", 3, 145),
    "al-qasim ibn muhammad": NarratorProfile("Al-Qasim ibn Muhammad", "thiqah_thabt", 3, 106),
    "abdullah ibn muhammad ibn aqil": NarratorProfile("Abdullah ibn Muhammad ibn Aqil", "saduq_yahim", 4, 140),
    # Mudallis Tier >= 3 / Weak / Matruk / Kadhdhab profiles for testing
    "ibn lahi'ah": NarratorProfile("Abdullah ibn Lahi'ah", "layyin", 5, 174, notes="Hifz affaibli après perte de ses livres"),
    "al-walid ibn muslim": NarratorProfile("Al-Walid ibn Muslim", "thiqah", 5, 195, is_mudallis=True, tadlis_tier=4, notes="Tadlis at-taswiyah si 'an'anah"),
    "baqiyyah ibn al-walid": NarratorProfile("Baqiyyah ibn al-Walid", "saduq", 5, 197, is_mudallis=True, tadlis_tier=4),
    "abu al-muhallab (inconnu)": NarratorProfile("Majhul al-Hal", "majhul_hal", 4, None),
    "al-waqidi": NarratorProfile("Muhammad ibn Umar al-Waqidi", "matruk", 6, 207, notes="Matruk selon les imams du Jarh wa Ta'dil"),
    "sayf ibn umar": NarratorProfile("Sayf ibn Umar", "daif", 5, 180),
    "rawi kadhdhab": NarratorProfile("Rapporteur menteur (Wadda')", "kadhdhab", 5, 210, notes="Accusé de forge de hadith"),
}


def resolve_narrator(link: ChainLinkInput) -> NarratorProfile:
    """Resolve a narrator using ONLY the curated local registry.

    ``grade``, ``tabaqah`` and chronology fields on ChainLinkInput are
    caller-supplied claims, not evidence. They remain for source compatibility
    but cannot override a reviewed registry profile or promote an unknown
    narrator. Unknown names are always majhul until maintainers add a reviewed
    profile to _RIJAL_REGISTRY.

    v10.9.5 (fusion) : politique externe v10.9.4 adoptée (le registre est la
    seule source de vérité, les métadonnées déclarées sont ignorées) +
    traçabilité locale v10.9.3 conservée : toute déclaration de grade sur un
    narrateur absent du registre est signalée par analyze_chain
    (GRADE_DECLARE_NON_VERIFIE), sans pouvoir influencer le verdict."""
    # v10.11 (audit externe M-3) : les invisibles Unicode (ZWS \u200b, Cf...)
    # sont retirés AVANT la résolution — un \u200b glissé dans « rawi
    # kadhdhab » faisait échouer la correspondance registre et rétrogradait
    # un verdict mawdu' (kadhdhab) en daif/majhul_hal élevant.
    # v10.17.0 (audit chercheurs A5) : pliage HOMOGRAPHES + espaces — un nom
    # du registre écrit avec un cyrillique (« а »), un NBSP ou du fullwidth
    # rétrogradait un mawdu' (kadhdhab) en majhul élevant. NFKD + strip Mn/Me
    # + table partagée guard/m10 + collapse d'espaces AVANT la recherche.
    import unicodedata as _ud
    from ._textnorm import _CONFUSABLE_MAP as _TN_CONF
    # v10.17.0 (A5) : les invisibles qui JOUENT le rôle de séparateur
    # (« rawi\u200bkadhdhab ») sont remplacés par un espace avant purge —
    # sinon la purge les supprime et soude le nom (« rawikadhdhab »).
    _nm = re.sub(r"[\u200b-\u200d\u2060-\u2064\ufeff\u00ad\u034f]+", " ", ensure_str(link.narrator))
    raw = strip_invisible(_nm).strip().lower()
    norm_name = _ud.normalize("NFKD", raw)
    norm_name = "".join(ch for ch in norm_name if _ud.category(ch) not in ("Mn", "Me"))
    norm_name = re.sub(r"\s+", " ", norm_name.translate(_TN_CONF)).strip()
    base = _RIJAL_REGISTRY.get(norm_name)
    if base is None:
        stripped = norm_name.replace("'", "").replace("’", "")
        for k, v in _RIJAL_REGISTRY.items():
            if k.replace("'", "").replace("’", "") == stripped:
                base = v
                break
    if base:
        return NarratorProfile(
            name=base.name,
            grade=base.grade,
            tabaqah=base.tabaqah,
            death_year_ah=base.death_year_ah,
            is_mudallis=base.is_mudallis,
            tadlis_tier=base.tadlis_tier,
            notes=base.notes,
        )
    return NarratorProfile(
        name=strip_invisible(ensure_str(link.narrator)).strip() or "Narrateur inconnu",
        grade="majhul_hal",
        tabaqah=4,
        death_year_ah=None,
        is_mudallis=False,
        tadlis_tier=0,
        notes="narrateur absent du registre Rijal; métadonnées déclarées non vérifiées",
    )


def parse_chain_text(text: str) -> List[ChainLinkInput]:
    """Parse notation like 'Al-Bukhari <- Al-Humaydi <- Sufyan <- Umar' or forward 'Sahabi -> ... -> Collector' into links (Sahabi -> Collector).

    v10.9.15 (audit chercheurs B13a) : « عن » ('an arabe) est un séparateur de
    maillons au même titre que <- / -> — « A عن B عن C » produisait UN SEUL
    maillon. Le découpage n'opère que sur le mot STANDALONE (espaces ou bornes
    de chaîne autour) : un nom contenant « عن » en sous-chaîne (ex. « عنترة »)
    n'est jamais coupé.
    """
    if not isinstance(text, str):
        return []
    # v10.9.15 (B13a) : le mot عن isolé devient un séparateur <- (espaces
    # préservés ; lookahead/lookbehind pour ne pas manger les bornes de nom).
    text = re.sub(r"(?:^|(?<=\s))عن(?=\s|$)", "<-", text)
    has_backward = "<-" in text
    has_forward = "->" in text
    raw_parts = [p.strip() for p in text.replace("->", "<-").split("<-") if p.strip()]
    if not raw_parts:
        return []
    first_prof = resolve_narrator(ChainLinkInput(raw_parts[0]))
    last_prof = resolve_narrator(ChainLinkInput(raw_parts[-1]))
    if has_forward and not has_backward:
        # Forward arrow (Sahabi -> Collector) keeps forward order unless registered tabaqah clearly proves reverse
        ordered = list(reversed(raw_parts)) if (len(raw_parts) > 1 and first_prof.tabaqah > last_prof.tabaqah) else raw_parts
    else:
        ordered = list(reversed(raw_parts)) if (len(raw_parts) > 1 and last_prof.tabaqah <= first_prof.tabaqah) else raw_parts
    # v10.9.5 (fusion v10.9.4) : une chaîne de noms sans formule explicite ne
    # prouve pas l'audition — défaut « 'an » pour qu'un mudallis de rang élevé
    # ne soit pas silencieusement dispensé du tadlis.
    return [ChainLinkInput(narrator=name, wording="'an") for name in ordered]


def analyze_chain(
    links: List[ChainLinkInput],
    hadith_id: str = "H-CUSTOM",
    title: str = "Chaîne analysée",
    shadh_flag: bool = False,
    illah_flag: bool = False,
) -> ChainAnalysis:
    """Evaluate a chain of transmission (ordered from Sahabi/lowest tabaqah -> Collector)."""
    # v10.9.15 (audit chercheurs B13b) : coercition d'entrée — une CHAÎNE de
    # caractères (« A <- B ») est d'abord parsée par parse_chain_text
    # (comportement documenté) au lieu de lever AttributeError (l'itération
    # caractère par caractère cassait sur link.narrator). Tout autre type non
    # itérable de maillons (int, dict, None) est réduit à une entrée invalide :
    # fail-closed, verdict « Entrée invalide », jamais d'exception.
    if isinstance(links, str):
        links = parse_chain_text(links)
    elif not isinstance(links, (list, tuple)):
        links = []
    # v10.17.0 (audit chercheurs A5, reproduit) : coercition PAR MAILLON —
    # ``[None, None]``, ``[1, 2]`` ou ``["a", "b"]`` levaient AttributeError
    # (l'accès ``link.narrator``) alors que le contrat README promet « jamais
    # une exception ». None → maillon vide (fail-closed majhul) ; str → nom
    # brut ; dict → mots-clés filtrés ; autre → représentation chaîne.
    _clink_fields = {f.name for f in fields(ChainLinkInput)}
    cleaned: List[ChainLinkInput] = []
    for item in links:
        if isinstance(item, ChainLinkInput):
            cleaned.append(item)
        elif isinstance(item, dict):
            try:
                cleaned.append(ChainLinkInput(**{k: v for k, v in item.items() if k in _clink_fields}))
            except TypeError:
                cleaned.append(ChainLinkInput(narrator=ensure_str(item)))
        else:
            cleaned.append(ChainLinkInput(narrator="" if item is None else ensure_str(item)))
    links = cleaned
    hadith_id = ensure_str(hadith_id) or "H-CUSTOM"
    title = ensure_str(title) or "Chaîne analysée"
    if not links:
        # v10.9.7 (stress expert 1-J) : une entrée VIDE n'est pas un « hadith
        # forgé » (mawdu) — aucune chaîne à juger : l'entrée est invalide.
        return ChainAnalysis(
            hadith_id=hadith_id,
            title=title,
            grade="invalide",
            grade_label="Entrée invalide (aucun isnad fourni)",
            score=0,
            shurut={
                "ittisal": False,
                "adalah": False,
                "dabt": False,
                "adam_shudhudh": False,
                "adam_illah": False,
            },
            defects=["Chaîne vide (aucun rapporteur fourni — attribution sans isnad)."],
            defect_codes=["NO_ISNAD"],
        )

    # v10.9.11 (audit zor-tee externe, R-02) : borne de longueur. La boucle
    # d'analyse est linéaire mais non bornée — un appelant adverse (ou un bug)
    # passant 1M de liens monopolisait CPU et mémoire sans garde-fou. Une
    # chaîne de transmission réelle dépasse rarement quelques dizaines de
    # maillons ; au-delà de MAX_CHAIN_LINKS l'entrée est déclarée invalide
    # (fail-closed, même contrat qu'une chaîne vide).
    MAX_CHAIN_LINKS = 200
    if len(links) > MAX_CHAIN_LINKS:
        return ChainAnalysis(
            hadith_id=hadith_id,
            title=title,
            grade="invalide",
            grade_label="Entrée invalide (chaîne trop longue: %d maillons > %d)"
            % (len(links), MAX_CHAIN_LINKS),
            score=0,
            shurut={
                "ittisal": False,
                "adalah": False,
                "dabt": False,
                "adam_shudhudh": False,
                "adam_illah": False,
            },
            defects=["Chaîne trop longue (%d maillons > %d — fail-closed, audit R-02)."
                     % (len(links), MAX_CHAIN_LINKS)],
            defect_codes=["CHAIN_TOO_LONG"],
        )

    profiles = [resolve_narrator(lnk) for lnk in links]
    defects: List[str] = []
    defect_codes: List[str] = []

    ittisal = True
    adalah = True
    dabt = True
    adam_shudhudh = not shadh_flag
    adam_illah = not illah_flag

    # v10.9.3 (audit externe) : la CONFIANCE dans les données d'entrée est
    # vérifiée avant tout verdict. Deux barrières :
    #   B1 — un grade DÉCLARÉ par l'appelant pour un narrateur ABSENT du
    #        registre Rijal n'est pas vérifiable : le lien est traité comme
    #        majhul (score plancher, adalah rompue) quel que soit le grade
    #        annoncé (« sahabi », « thiqah »...). Sans cela, 4 inconnus
    #        étiquetés « sahabi » produisaient un verdict sahih acceptable.
    #   B2 — un « sahabi » dont la tabaqah n'est pas 1 est une contradiction
    #        interne : le Compagnon est par définition de tabaqah 1.
    declared_unverified: List[int] = []
    sahabi_mismatch: List[int] = []
    for i, (lnk, prof) in enumerate(zip(links, profiles)):
        declared_grade = ensure_str(lnk.grade or "").strip()
        unknown_to_registry = "registre" in prof.notes
        if declared_grade and unknown_to_registry:
            declared_unverified.append(i)
        if prof.grade == "sahabi" and prof.tabaqah != 1:
            sahabi_mismatch.append(i)
        elif declared_grade.lower() == "sahabi" and unknown_to_registry:
            # v10.9.5 (fusion) : déclarer « sahabi » pour un inconnu du registre
            # est l'injection la plus grave (contournement de racine + score)
            # — tracée aussi comme incohérence interne.
            sahabi_mismatch.append(i)
    for i in declared_unverified:
        adalah = False
        defect_codes.append("GRADE_DECLARE_NON_VERIFIE")
        defects.append(
            f"Grade déclaré non vérifié : {profiles[i].name} est absent du registre Rijal — "
            f"le grade « {ensure_str(links[i].grade or '')} » fourni en entrée est ignoré "
            f"(métadonnées déclarées ≠ preuve) et ne peut pas établir un verdict acceptable."
        )
    for i in sahabi_mismatch:
        adalah = False
        defect_codes.append("SAHABI_TABAQAH_MISMATCH")
        defects.append(
            f"Incohérence de grade : {profiles[i].name} est déclaré « sahabi » avec la tabaqah "
            f"{profiles[i].tabaqah} — un Compagnon est par définition de tabaqah 1."
        )

    # v10.9.13 (isnad-1, audit testeurs) : narrateur DUPLIQUÉ dans la chaîne
    # (« Malik <- Malik ») — auto-référence impossible ou boucle ; fail-closed
    # quelle que soit la position du doublon, NFC-normalisé pour éviter la
    # contournée par décomposition Unicode.
    _seen_names: set = set()
    for i, prof in enumerate(profiles):
        _nm = unicodedata.normalize("NFC", ensure_str(prof.name).strip().lower())
        if _nm in _seen_names:
            ittisal = False
            adam_illah = False
            defect_codes.append("NARRATEUR_DUPLIQUE_CIRCULAIRE")
            defects.append(
                f"Narrateur dupliqué : {prof.name} apparaît plusieurs fois dans la chaîne "
                f"(maillon {i + 1}) — auto-référence ou boucle ; verdict fail-closed."
            )
        _seen_names.add(_nm)

    # 1. Check root narrator (should be a Sahabi, tabaqah 1) and minimum chain length
    root = profiles[0]
    root_trusted_sahabi = (
        (root.grade == "sahabi" or root.tabaqah == 1)
        and 0 not in declared_unverified
        and 0 not in sahabi_mismatch
    )
    sahabi = root.name if root_trusted_sahabi else None
    if len(links) == 1:
        ittisal = False
        adam_illah = False
        defect_codes.append("MUALLAQ_SINGLE_LINK")
        defects.append(f"Mu'allaq : la chaîne se réduit à un seul maillon ({root.name}) — isnad complet absent.")
    if root.tabaqah == 2 and root.grade != "sahabi":
        ittisal = False
        defect_codes.append("MURSAL")
        defects.append(f"Mursal : {root.name} (Tabi'i) rapporte sans mentionner le Compagnon (Sahabi).")
    elif root.tabaqah >= 3 and not root_trusted_sahabi:
        ittisal = False
        defect_codes.append("MUALLAQ_MUDAL")
        defects.append(f"Mu'allaq / Mu'dal : la chaîne commence à {root.name} (tabaqah {root.tabaqah}), plusieurs maillons manquent au début.")

    # 2. Check each narrator & adjacent link continuity
    min_score = 6
    has_kadhdhab = False
    has_matruk = False

    narrator_details: List[Dict] = []
    for i, (lnk, prof) in enumerate(zip(links, profiles)):
        w_raw = ensure_str(lnk.wording)
        w_norm = _wording(w_raw)
        score = NARRATOR_GRADE_SCORE.get(prof.grade, 2)
        if i in declared_unverified:
            # v10.9.3 (B1) : grade déclaré sur un inconnu du registre — le
            # score retombe au niveau majhul quel que soit le grade annoncé.
            score = NARRATOR_GRADE_SCORE.get("majhul_hal", 2)
        min_score = min(min_score, score)

        narrator_details.append({
            "name": prof.name,
            "grade": prof.grade,
            "tabaqah": prof.tabaqah,
            "deathYearAh": prof.death_year_ah,
            "wording": w_raw,
            "isMudallis": prof.is_mudallis,
            "tadlisTier": prof.tadlis_tier,
        })

        if prof.grade == "kadhdhab":
            has_kadhdhab = True
            adalah = False
            defect_codes.append("KADHDHAB")
            defects.append(f"Rapporteur accusé de mensonge/forge (Kadhdhab/Wadda') : {prof.name}.")
        elif prof.grade in ("matruk", "muttaham"):
            has_matruk = True
            adalah = False
            defect_codes.append("MATRUK")
            defects.append(f"Rapporteur délaissé (Matruk/Muttaham) : {prof.name}.")
        elif prof.grade in ("majhul_ayn", "majhul_hal"):
            adalah = False
            defect_codes.append("MAJHUL")
            defects.append(f"Rapporteur inconnu ({prof.grade}) : {prof.name}.")
        elif prof.grade in ("daif", "saduq_yahim", "layyin"):
            dabt = False
            defect_codes.append("DABT_WEAK")
            defects.append(f"Défaut de mémorisation / précision ({prof.grade}) chez {prof.name}.")

        if w_norm in _BREAK_WORDING:
            ittisal = False
            defect_codes.append("INQITA_WORDING")
            defects.append(f"Formule de rupture ('{w_raw}') avant {prof.name}.")

        # Tadlis check: Mudallis tier >= 3 without explicit hearing wording (empty/implicit 'an both fail)
        if (prof.is_mudallis and prof.tadlis_tier >= 3 and i > 0
                and w_norm not in _EXPLICIT_HEARING and w_norm not in _BREAK_WORDING):
            ittisal = False
            adam_illah = False
            defect_codes.append("TADLIS_ANANAH")
            defects.append(f"Tadlis non levé : {prof.name} (mudallis rang {prof.tadlis_tier}) utilise '{w_raw or '(omis)'}' au lieu d'une audition explicite.")

        # Chronological & generation gap check between teacher (prev) and student (prof)
        if i > 0:
            teacher = profiles[i - 1]
            if teacher.death_year_ah is not None and prof.death_year_ah is not None:
                if prof.death_year_ah <= teacher.death_year_ah - 5:
                    ittisal = False
                    adam_illah = False
                    defect_codes.append("CHRONO_IMPOSSIBLE")
                    defects.append(
                        f"Impossibilité chronologique ('Illah) : {prof.name} (m. {prof.death_year_ah}H) décède avant/avec son maître {teacher.name} (m. {teacher.death_year_ah}H)."
                    )
                elif prof.death_year_ah - teacher.death_year_ah > 105:
                    ittisal = False
                    defect_codes.append("MUNQATI_GAP")
                    defects.append(
                        f"Rupture probable (Munqati') : {prof.death_year_ah - teacher.death_year_ah} ans séparent les décès de {teacher.name} ({teacher.death_year_ah}H) et {prof.name} ({prof.death_year_ah}H)."
                    )
            if prof.tabaqah < teacher.tabaqah:
                ittisal = False
                adam_illah = False
                defect_codes.append("TABAQAH_INVERSION")
                defects.append(
                    f"Inversion chronologique de génération (Tabaqah) : l'élève {prof.name} (tabaqah {prof.tabaqah}) précède son maître {teacher.name} (tabaqah {teacher.tabaqah})."
                )
            elif prof.tabaqah - teacher.tabaqah >= 3:
                ittisal = False
                defect_codes.append("MUDAL_GAP")
                defects.append(
                    f"Saut générationnel (Mu'dal) entre {teacher.name} (tabaqah {teacher.tabaqah}) et {prof.name} (tabaqah {prof.tabaqah})."
                )

    if shadh_flag:
        defects.append("Shudhudh : ce récit contredit un groupe de rapporteurs plus fiables ou plus nombreux.")
        defect_codes.append("SHADH")
    if illah_flag:
        defects.append("'Illah qadihah : défaut caché identifié dans la transmission.")
        defect_codes.append("ILLAH")

    # Determine final grade according to Mustalah al-Hadith rules
    if has_kadhdhab:
        final_grade = "mawdu"
    elif has_matruk:
        final_grade = "daif_jiddan"
    elif not ittisal or not adalah or min_score <= 2 or shadh_flag or illah_flag:
        final_grade = "daif"
    elif min_score == 3:
        final_grade = "daif"
    elif min_score == 4:
        final_grade = "hasan"
    else:
        final_grade = "sahih"

    # Structural eligibility for a host-reviewed comparison only. The
    # register cannot repair an absent, circular or unestablished route.
    elevatable = (
        final_grade in ("hasan", "daif")
        and sahabi is not None
        and not shadh_flag
        and not illah_flag
        and not _NO_AUTOMATIC_ELEVATION.intersection(defect_codes)
        and not declared_unverified
        and not sahabi_mismatch
    )

    return ChainAnalysis(
        hadith_id=hadith_id,
        title=title,
        grade=final_grade,
        grade_label=GRADE_LABELS_FR[final_grade],
        score=GRADE_RANK[final_grade],
        shurut={
            "ittisal": ittisal,
            "adalah": adalah,
            "dabt": dabt,
            "adam_shudhudh": adam_shudhudh,
            "adam_illah": adam_illah,
        },
        defects=defects,
        defect_codes=sorted(set(defect_codes)),
        sahabi=sahabi,
        narrators=narrator_details,
        elevatable=elevatable,
        chain_structurally_acceptable=GRADE_RANK[final_grade] >= GRADE_RANK["hasan"],
    )


def _comparison_label(value: str) -> str:
    return value.strip().casefold() if isinstance(value, str) else ""


def compare_hadiths(
    links_a: List[ChainLinkInput],
    links_b: List[ChainLinkInput],
    *,
    id_a: str = "Hadith A",
    title_a: str = "Voie A",
    topic_a: str = "general",
    polarity_a: str = "prohibits",
    id_b: str = "Hadith B",
    title_b: str = "Voie B",
    topic_b: str = "general",
    polarity_b: str = "prohibits",
    content_scope_confirmed: bool = False,
) -> ComparisonResult:
    """Compare two declared chains; never certify their texts.

    A trusted host may request corroboration only after independently
    reviewing the exact material being compared. The scope flag expresses
    that review, not a proof verified by Isnad. Ordinary topic labels alone
    cannot establish corroboration or a textual opposition.
    """
    a = analyze_chain(links_a, hadith_id=id_a, title=title_a)
    b = analyze_chain(links_b, hadith_id=id_b, title=title_b)

    names_a = {n["name"]: n["grade"] for n in a.narrators}
    names_b = {n["name"]: n["grade"] for n in b.narrators}
    common = sorted(names_a.keys() & names_b.keys())
    shared_sahabi = a.sahabi if a.sahabi and a.sahabi == b.sahabi else None
    # Even one common limiting narrator can account for both lower ranks.
    # Saduq is a received grade in the registry, not a claim of discredit;
    # sharing the same limitation does not provide independent support.
    limiting_grades = {"daif", "maqlub", "mudraj", "saduq", "saduq_yahim", "layyin",
                       "majhul_hal", "majhul_ayn", "matruk", "muttaham", "kadhdhab"}
    common_limiting = [n for n in common if {names_a[n], names_b[n]} & limiting_grades]
    # A lack of known shared names alone cannot establish independence.
    # These are conservative structural prerequisites, not a proof of all
    # transmission links or of the independence of actual witnesses.
    known_companions = bool(a.sahabi and b.sahabi)
    chains_independent = (
        known_companions and shared_sahabi is None
        and len(common) < 2 and not common_limiting
    )
    topic_a_norm, topic_b_norm = map(_comparison_label, (topic_a, topic_b))
    polarity_a_norm, polarity_b_norm = map(_comparison_label, (polarity_a, polarity_b))
    same_topic = bool(topic_a_norm and topic_a_norm == topic_b_norm)
    scope_confirmed = content_scope_confirmed is True
    eff_a, eff_b = a.grade, b.grade
    ok_a, ok_b = a.chain_structurally_acceptable, b.chain_structurally_acceptable
    if ok_a and ok_b:
        structural_winner = ("A" if a.score > b.score else "B" if b.score > a.score
                             else "both_structurally_acceptable")
    else:
        structural_winner = "A" if ok_a else "B" if ok_b else "both_rejected"
    winner = structural_winner
    rationale: List[str] = []

    if not same_topic:
        rel = "distinct_topics" if topic_a_norm and topic_b_norm else "unassessed"
        rel_fr = "Sujets distincts ou non renseignés"
        verdict_fr = "Pas de corroboration : les deux chaînes n'ont pas un sujet établi en commun."
        if winner == "both_structurally_acceptable":
            winner = "independent"
    elif (not scope_confirmed or
          not {polarity_a_norm, polarity_b_norm} <= {"prohibits", "permits", "recommends", "obligates"} or
          (polarity_a_norm != polarity_b_norm and
           "prohibits" not in (polarity_a_norm, polarity_b_norm))):
        rel = "unassessed"
        rel_fr = "Portée du texte non confirmée"
        verdict_fr = "Comparaison des chaînes seulement : aucun rapprochement du texte attesté."
        if ok_a and ok_b:
            winner = "independent"
    elif (a.grade == "invalide" or b.grade == "invalide"
          or not known_companions or (set(a.defect_codes) | set(b.defect_codes)) & _NO_AUTOMATIC_ELEVATION):
        rel = "unassessed"
        rel_fr = "Voies non comparables"
        verdict_fr = "Chaîne incomplète ou défectueuse : aucune corroboration automatique."
    elif polarity_a_norm != polarity_b_norm:
        if not (ok_a or ok_b):
            rel, rel_fr = "both_rejected", "Deux voies non recevables structurellement"
            verdict_fr = "Aucune voie acceptable pour départager les énoncés."
        elif a.score == b.score:
            rel, rel_fr, winner = "unresolved_conflict", "Opposition sans prépondérance", "independent"
            verdict_fr = "Rangs structurels égaux : examen indépendant requis."
        else:
            rel = "shadh_vs_mahfuz" if ok_a and ok_b else "munkar_vs_maruf"
            rel_fr = "Comparaison structurelle d’énoncés signalés comme opposés"
            verdict_fr = "La voie %s est mieux classée structurellement ; aucun texte n'est attesté." % winner
    else:
        identical_route = [n["name"] for n in a.narrators] == [n["name"] for n in b.narrators]
        rel = "same_chain" if identical_route else "mutabaah" if shared_sahabi else "shahid"
        rel_fr = ("Même voie déclarée" if identical_route else
                  f"Mutaba'ah (même Compagnon : {shared_sahabi})" if shared_sahabi else
                  "Shahid (deux Compagnons distincts déclarés)")
        if not chains_independent:
            verdict_fr = "Aucune élévation : l'indépendance des voies n'est pas établie."
            if common:
                rationale.append("Narrateurs communs : " + ", ".join(common))
            if common_limiting:
                rationale.append("Maillon limitant partagé : " + ", ".join(common_limiting))
        elif a.elevatable and b.elevatable and a.grade == b.grade == "daif":
            eff_a = eff_b = "hasan_li_ghayrihi"
            winner = "mutually_elevated"
            verdict_fr = "Renforcement structurel conditionnel des deux voies (Hasan li-ghayrihi)."
        elif a.elevatable and b.elevatable and a.grade == b.grade == "hasan":
            eff_a = eff_b = "sahih_li_ghayrihi"
            winner = "mutually_elevated"
            verdict_fr = "Renforcement structurel conditionnel des deux voies (Sahih li-ghayrihi)."
        elif a.grade == "daif" and a.elevatable and ok_b:
            eff_a = "hasan_li_ghayrihi"
            winner = "B"
            verdict_fr = "Renforcement structurel conditionnel de la voie A (Hasan li-ghayrihi)."
        elif b.grade == "daif" and b.elevatable and ok_a:
            eff_b = "hasan_li_ghayrihi"
            winner = "A"
            verdict_fr = "Renforcement structurel conditionnel de la voie B (Hasan li-ghayrihi)."
        else:
            verdict_fr = "Les rangs structurels restent inchangés."

    return ComparisonResult(
        hadith_a=a, hadith_b=b, relationship=rel, relationship_label_fr=rel_fr,
        winner=winner, effective_grade_a=eff_a, effective_grade_b=eff_b,
        shared_sahabi=shared_sahabi, common_narrators=common, verdict_fr=verdict_fr,
        rationale=rationale, content_scope_confirmed=scope_confirmed,
    )


def get_presets() -> List[Dict]:
    """Curated comparison presets demonstrating authentic Mustalah al-Hadith cases."""
    return [
        {
            "id": "PRESET-MUNKAR",
            "title": "Rejet du Munkar face au Ma'ruf (Interdiction des fêtes païennes / Tashabbuh)",
            "a": {
                "id": "Abu Dawud 4031 (Hasan/Sahih)",
                "title": "Chaîne de Ibn Umar (Tashabbuh)",
                "topic": "tashabbuh_fetes",
                "polarity": "prohibits",
                "links": [
                    {"narrator": "Abdullah ibn Umar", "wording": "sami'tu"},
                    {"narrator": "Abu Munib al-Jurashi", "wording": "haddathana"},
                    {"narrator": "Hassan ibn Atiyyah", "wording": "haddathana"},
                    {"narrator": "Abdul-Rahman ibn Thabit ibn Thawban", "wording": "haddathana", "grade": "saduq"},
                    {"narrator": "Abu al-Nadr Hashim ibn al-Qasim", "wording": "haddathana"},
                    {"narrator": "Ahmad ibn Hanbal", "wording": "haddathana"},
                    {"narrator": "Abu Dawud", "wording": "haddathana"},
                ],
            },
            "b": {
                "id": "Récit fabriqué (Mawdu')",
                "title": "Chaîne contenant un Wadda' autorisant les fêtes",
                "topic": "tashabbuh_fetes",
                "polarity": "permits",
                "links": [
                    {"narrator": "Abu Hurayrah", "wording": "'an"},
                    {"narrator": "Rawi Kadhdhab", "wording": "'an", "grade": "kadhdhab"},
                ],
            },
        },
        {
            "id": "PRESET-SHAHID",
            "title": "Taqwiyah par Shahid (Deux voies Hasan -> Sahih li-ghayrihi)",
            "a": {
                "id": "Voie 1 (Ibn Umar - Hasan)",
                "title": "Sincérité et vigilance (Hasan)",
                "topic": "niyyah",
                "polarity": "obligates",
                "links": [
                    {"narrator": "Abdullah ibn Umar", "wording": "sami'tu"},
                    {"narrator": "Abu Munib al-Jurashi", "wording": "haddathana"},
                    {"narrator": "Hassan ibn Atiyyah", "wording": "haddathana"},
                    {"narrator": "Abdul-Rahman ibn Thabit ibn Thawban", "wording": "haddathana", "grade": "saduq"},
                    {"narrator": "Abu al-Nadr Hashim ibn al-Qasim", "wording": "haddathana"},
                    {"narrator": "Ahmad ibn Hanbal", "wording": "haddathana"},
                ],
            },
            "b": {
                "id": "Voie 2 (Abu Hurayrah - Hasan)",
                "title": "Corroboration sur la sincérité (Hasan)",
                "topic": "niyyah",
                "polarity": "obligates",
                "links": [
                    {"narrator": "Abu Hurayrah", "wording": "sami'tu"},
                    {"narrator": "Abu Salamah ibn Abdur-Rahman", "wording": "haddathana"},
                    {"narrator": "Muhammad ibn Amr ibn Alqamah", "wording": "haddathana", "grade": "saduq"},
                    {"narrator": "Ismail ibn Ja'far", "wording": "haddathana"},
                    {"narrator": "Qutaybah ibn Sa'id", "wording": "haddathana"},
                    {"narrator": "Muslim ibn al-Hajjaj", "wording": "haddathana"},
                ],
            },
        },
        {
            "id": "PRESET-ELEVATION",
            "title": "Élévation Hasan li-ghayrihi vs Échec d'élévation d'un Matruk",
            "a": {
                "id": "Voie A (Saduq yahim - Aisha)",
                "title": "Chaîne légèrement faible (hifz)",
                "topic": "adab_voisin",
                "polarity": "recommends",
                "links": [
                    {"narrator": "Aisha bint Abi Bakr", "wording": "sami'tu"},
                    {"narrator": "Abdullah ibn Muhammad ibn Aqil", "wording": "haddathana"},
                    {"narrator": "Ahmad ibn Hanbal", "wording": "haddathana"},
                ],
            },
            "b": {
                "id": "Voie B (Ibn Lahi'ah - Anas)",
                "title": "Témoin indépendant (Shahid)",
                "topic": "adab_voisin",
                "polarity": "recommends",
                "links": [
                    {"narrator": "Anas ibn Malik", "wording": "sami'tu"},
                    {"narrator": "Ibn Lahi'ah", "wording": "haddathana"},
                    {"narrator": "Abu Dawud", "wording": "haddathana"},
                ],
            },
        },
        {
            "id": "PRESET-TADLIS",
            "title": "Détection de Tadlis ('an'anah) & Anachronisme chronologique",
            "a": {
                "id": "Chaîne avec Tadlis rang 4",
                "title": "Al-Walid ibn Muslim avec 'an",
                "topic": "fiqh_taharat",
                "polarity": "prohibits",
                "links": [
                    {"narrator": "Abu Hurayrah", "wording": "sami'tu"},
                    {"narrator": "Urwah ibn az-Zubayr", "wording": "haddathana"},
                    {"narrator": "Al-Walid ibn Muslim", "wording": "'an"},
                    {"narrator": "Ahmad ibn Hanbal", "wording": "haddathana"},
                ],
            },
            "b": {
                "id": "Chaîne connectée (Malik -> Nafi' -> Ibn Umar)",
                "title": "Chaîne d'Or (Silsilat adh-Dhahab)",
                "topic": "fiqh_taharat",
                "polarity": "prohibits",
                "links": [
                    {"narrator": "Abdullah ibn Umar", "wording": "sami'tu"},
                    {"narrator": "Nafi' Mawla Ibn Umar", "wording": "haddathana"},
                    {"narrator": "Malik ibn Anas", "wording": "akhbarana"},
                    {"narrator": "Al-Bukhari", "wording": "haddathana"},
                ],
            },
        },
    ]
