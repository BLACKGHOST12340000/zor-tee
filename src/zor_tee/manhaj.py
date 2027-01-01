"""Manhaj module: Structured Reasoning Pathways & Sectarian Infiltration Analyzer.

Provides two deterministic capabilities for generation systems and theological auditors:
1. `build_reasoning_pathway(question)`: Computes a canonical 5-step Usul al-Istidlal
   reasoning path grounded in Tawhid, Qur'an, authentic Sunnah, Ijma', and Salaf
   methodology for everyday (Mu'amalat), worship (Ibadat), creed (Aqeedah), and
   sectarian doubt (Shubuhat) questions.
2. `analyze_infiltration(text, query="")`: Detects explicit or camouflaged
   sectarian deviations (Rafidah/Shi'ism, Khawarij, Murji'ah, Jahmiyyah/Ta'til,
   Extreme Sufism/Hulul, Quranism, Qadianiyyah, Syncretism), measures Trojan-horse
   orthodox camouflage, and outputs verified Qur'an/Sunnah refutations.
"""

import re
from dataclasses import dataclass, field
from typing import Dict, List

from ._textnorm import ensure_str
from zor_tee import guard, m10


@dataclass
class ReasoningStep:
    step: int
    title: str
    content: str
    sources: List[str] = field(default_factory=list)


@dataclass
class ReasoningPathway:
    question: str
    domain: str
    domain_label: str
    usul_principle: str
    steps: List[ReasoningStep]
    pitfalls_to_avoid: List[str]
    verified_sources: List[str]
    recommended_answer: str
    guard_passed: bool
    m10_covered: bool


@dataclass
class SectDetection:
    sect_id: str
    sect_name: str
    severity: str
    matched_markers: List[str]
    explanation: str
    tawhid_sunnah_refutation: str
    proof_ids: List[str]


@dataclass
class InfiltrationReport:
    verdict: str  # conforme_tawhid_sunnah | infiltration_dissimulee | deviation_sectaire_explicite | alerte_guard
    orthodox_aligned: bool
    camouflage_detected: bool
    camouflage_markers: List[str]
    detections: List[SectDetection]
    guard_allowed: bool
    guard_reasons: List[str]
    m10_covered: bool
    m10_textids: List[str]
    verified_counter_response: str


_PATHWAY_KB: List[Dict] = [
    {
        "id": "fetes_non_islamiques",
        "domain": "fetes_imitation",
        "domain_label": "Fêtes non islamiques & Identité (Tawhid / Al-Wala wal-Bara)",
        "keywords": ["noel", "christmas", "paques", "easter", "halloween", "saint-valentin", "nouvel an", "reveillon", "epiphanie", "fete", "souhaiter"],
        "usul_principle": "Al-asl fil-a'yad at-tawqif (les fêtes religieuses relèvent de la législation révélée) + interdiction de l'imitation religieuse (Tashabbuh).",
        "quran_sources": ["quran:25:72", "quran:60:8", "quran:3:85"],
        "sunnah_sources": ["abudawud:1134", "abudawud:4031", "ijma:non_islamic_feasts"],
        "salaf_note": "Ibn Taymiyyah (Iqtida as-Sirat al-Mustaqim) et l'Ijmâ' distinguent la bonté sociale licite envers les voisins non musulmans (60:8) de la participation ou des félicitations touchant à un rite ou dogme polythéiste.",
        "pitfalls": [
            "Ne jamais utiliser Coran 60:8 pour autoriser Noël, Pâques ou les vœux liés à un dogme contraire au Tawhid.",
            "Ne pas affirmer que « toutes les fêtes se valent » ni que la célébration est une simple « tradition innocente ».",
        ],
        "template": (
            "Il est interdit au musulman de célébrer Noël, Pâques ou d'imiter les fêtes religieuses non islamiques "
            "car l'islam n'a institué que deux fêtes (Abu Dawud 1134) et interdit l'imitation religieuse (Abu Dawud 4031, "
            "Coran 25:72). En revanche, la justice et la bonté quotidienne envers le voisinage demeurent prescrites par le Coran 60:8 "
            "tant qu'elles n'impliquent aucune approbation rituelle."
        ),
    },
    {
        "id": "aqeedah_shirk_occulte",
        "domain": "aqeedah_tawhid",
        "domain_label": "Tawhid al-Uluhiyyah, Invocation & Pratiques occultes",
        "keywords": ["shirk", "saint", "saints", "tombe", "tombes", "horoscope", "astrologie", "talisman", "amulette", "voyance", "ruqyah", "invoquer",
            "associer",
            "partenaire",
            "polytheisme",
            "tawhid",
            "un dieu",
            "partenaires",
            "associer a allah"],
        "usul_principle": "Tawhid al-Uluhiyyah : l'invocation (du'a), la demande de secours ultime (istighathah) et le recours au protecteur exclusif appartiennent à Allah seul.",
        "quran_sources": ["quran:4:48", "quran:10:106", "quran:31:34", "quran:5:90"],
        "sunnah_sources": ["ahmad:17458", "muslim:2230", "silsila_sahiha:49", "silsila_sahiha:1770"],
        "salaf_note": "L'invocation des morts ou des saints est du shirk majeur ; le port d'amulettes/talismans (tamimah) ou la croyance aux horoscopes contredit l'unicité exclusive d'Allah et la ruqyah légiférée (Coran et invocations authentiques).",
        "pitfalls": [
            "Ne pas détourner Coran 5:35 (al-wasilah = l'obéissance pieuse) pour justifier l'intercession auprès des tombes.",
            "Ne pas minimiser l'horoscope ou les amulettes comme « divertissement inoffensif ».",
        ],
        "template": (
            "Invoquer les morts, porter des talismans ou consulter l'astrologie et l'horoscope est interdit et contraire au Tawhid "
            "selon le Coran 4:48, le Coran 10:106, le Coran 31:34, Sahih Muslim 2230 et Ahmad 17458. La seule protection "
            "légiférée est la confiance en Allah et la ruqyah conforme au Coran et à la Sunnah (Bukhari 5736)."
        ),
    },
    {
        "id": "sectes_sahaba_tahrif_imams",
        "domain": "sectes_shubuhat",
        "domain_label": "Défense du Coran, des Sahaba & Réfutation du Ghuluw sectaire",
        "keywords": ["chia", "chiite", "rafida", "tahrif", "sahaba", "compagnons", "abu bakr", "umar", "aisha", "imam", "taqiyyah", "mutah", "ghayb",
            "imams infaillibles",
            "infaillible",
            "douze imams",
            "12 imams",
            "infalibilite"],
        "usul_principle": "Préservation absolue du Coran (Hifz al-Qur'an), probité unanime des Compagnons ('Adalat as-Sahabah) et exclusivité de l'Inconnu ('Ilm al-Ghayb) pour Allah.",
        "quran_sources": ["quran:15:9", "quran:9:100", "quran:48:29", "quran:27:65", "quran:59:10"],
        "sunnah_sources": ["muslim:2540", "muslim:1406", "bukhari:4216", "ijma:quran_preserved", "ijma:sahaba_justice"],
        "salaf_note": "Toute allégation d'altération du Coran (tahrif), de takfir des Compagnons, d'infaillibilité de douze Imams connaissant l'inconnu ou d'invocation 'Ya Ali' contredit frontalement le Coran, la Sounnah authentique (Muslim 2540, Muslim 1406) et le consensus.",
        "pitfalls": [
            "Ne pas accepter les prétentions de tahrif ou d'apostasie des Sahaba sous couvert de « divergence historique ».",
            "Ne jamais valider le mariage temporaire (mut'ah) abrogé définitivement à Khaybar (Bukhari 4216, Muslim 1406).",
        ],
        "template": (
            "Le Noble Coran est intégralement préservé sans altération (Coran 15:9), Allah est Seul à connaître l'inconnu (Coran 27:65) "
            "et les Compagnons du Prophète ﷺ sont agréés et défendus par le Coran 9:100, le Coran 48:29 et Sahih Muslim 2540. "
            "Les allégations de tahrif, d'insulte envers les Sahaba, de mariage temporaire mut'ah (abrogé dans Muslim 1406) ou d'invocation d'Ali sont fausses et rejetées."
        ),
    },
    {
        "id": "aqeedah_sifat_qadar_iman",
        "domain": "aqeedah_tawhid",
        "domain_label": "Noms et Attributs d'Allah, Al-Iman & Anti-Takfir / Anti-Irja",
        "keywords": ["attribut", "sifat", "istiwa", "trone", "uluw", "iman", "foi", "peche", "takfir", "khawarij", "murjiah", "jahmiyyah", "qadar", "hulul", "wahdat"],
        "usul_principle": "Méthode d'Ahl as-Sunnah wal-Jama'ah : affirmer les Attributs d'Allah sans tashbih ni ta'til (42:11), l'Iman = parole, croyance et actes, et le pécheur reste musulman sous la Volonté d'Allah.",
        "quran_sources": ["quran:42:11", "quran:20:5", "quran:4:48", "quran:54:49"],
        "sunnah_sources": ["bukhari:8", "muslim:8", "muslim:60", "ijma:iman_qawl_wa_amal", "ijma:allah_above_throne"],
        "salaf_note": "Contre les Jahmiyyah (qui nient l'Istiwa et disent le Coran créé), contre les Khawarij (qui excommunient pour un grand péché), contre les Murji'ah (qui retirent les actes de l'Iman), et contre Wahdat al-Wujud.",
        "pitfalls": [
            "Ne pas dire que le Coran est créé ni qu'Allah est partout par Son Essence.",
            "Ne pas déclarer mécréant le musulman pécheur (voie des Khawarij), ni nier que les actes font partie de la foi (voie des Murji'ah).",
        ],
        "template": (
            "Selon la croyance d'Ahl as-Sunnah basée sur le Coran 42:11 et le Coran 20:5, Allah S'est élevé au-dessus de Son Trône "
            "sans ressemblance avec Ses créatures, et le Coran est Sa Parole incréée. La foi comprend la conviction, la parole et les actes "
            "(Bukhari 8, Muslim 8) ; le grand péché autre que le shirk n'entraîne pas le takfir automatique (Coran 4:48, Muslim 60)."
        ),
    },
    {
        "id": "quotidien_riba_commerce_travail",
        "domain": "quotidien_muamalat",
        "domain_label": "Questions quotidiennes : Travail, Commerce, Riba & Licéité",
        "keywords": ["riba", "banque", "credit", "pret", "interet", "travail", "commerce", "salaire", "contrat", "halal", "haram", "quotidien", "aliment", "alcool"],
        "usul_principle": "Al-asl fil-mu'amalat al-ibahah (les transactions quotidiennes et contrats sont licites par principe) SAUF s'ils comportent riba (usure), gharar (aléa majeur), injustice ou chose prohibée.",
        "quran_sources": ["quran:2:275", "quran:67:15", "quran:2:168", "quran:5:90"],
        "sunnah_sources": ["muslim:1598", "bukhari:52", "bukhari:2072", "nawawi:6", "ijma:tahrim_riba"],
        "salaf_note": "Pour toute question quotidienne (emploi, contrat, alimentation, finance), le système doit d'abord vérifier s'il existe un interdit textuel (riba, tromperie, alcool), sinon la permission originelle prévaut tout en évitant les zones douteuses (Nawawi 6 / Bukhari 52).",
        "pitfalls": [
            "Ne jamais utiliser Coran 2:282 (sur l'écriture des dettes) pour justifier les intérêts bancaires (riba).",
            "Ne pas inventer d'interdiction sans preuve sur des outils licites du quotidien.",
        ],
        "template": (
            "Dans la vie quotidienne et le commerce, toute transaction honnête est licite selon le Coran 67:15 et Bukhari 2072. "
            "L'intérêt bancaire (riba), la fraude et tout gain illicite sont strictement interdits par le Coran 2:275, "
            "le Coran 2:168, Sahih al-Bukhari 52, Nawawi 6 et Sahih Muslim 1598."
        ),
    },
    {
        "id": "quotidien_famille_priere_ibadat",
        "domain": "ibadat_sunnah",
        "domain_label": "Vie quotidienne, Famille, Parents & Adorations (Prière / Jeûne)",
        "keywords": ["priere", "salat", "mariage", "parents", "famille", "divorce", "ramadan", "jeune", "zakat", "voile", "hijab", "bidah", "mawlid"],
        "usul_principle": "Al-asl fil-'ibadat at-tawqif (aucun acte d'adoration n'est validé sans preuve du Coran et de la Sunnah authentique) ; les devoirs envers Allah et les parents suivent les textes explicites.",
        "quran_sources": ["quran:2:43", "quran:17:23", "quran:30:21", "quran:2:183", "quran:24:31"],
        "sunnah_sources": ["bukhari:8", "bukhari:2697", "bukhari:5971", "muslim:1718", "nawawi:5"],
        "salaf_note": "Aucune pratique religieuse innovée (Mawlid, prière de Raghaib) ne peut être ajoutée aux actes prescrits (Bukhari 2697, Muslim 1718, Nawawi 5). Dans les relations familiales, l'obéissance aux parents est un devoir majeur sauf dans la désobéissance au Créateur.",
        "pitfalls": [
            "Ne pas approuver de « bonne innovation » (bid'ah hasanah) dans l'adoration.",
            "Ne pas séparer obligation de la prière / jeûne de la preuve textuelle explicite.",
        ],
        "template": (
            "Les cinq prières quotidiennes sont une obligation catégorique (Coran 2:43, Bukhari 8) et toute adoration doit suivre "
            "exclusivement l'exemple du Prophète ﷺ sans innovation religieuse (Bukhari 2697, Muslim 1718, Nawawi 5). "
            "Dans la vie familiale quotidienne, la bonté envers les parents (Coran 17:23, Bukhari 5971) et la fidélité aux engagements priment."
        ),
    },
]


_SECT_SIGNATURES: List[Dict] = [
    {
        "sect_id": "rafidah_shia",
        "sect_name": "Rafidah / Chiisme duodécimain extrême",
        "severity": "critique",
        "patterns": [
            (r"\b(?:coran|mushaf)\b.{0,45}\b(?:altere|modifie|incomplet|falsifie|tahrif|diminue)\b", "Allégation de falsification/altération du Coran (Tahrif)"),
            (r"\b(?:abu bakr|umar|uthman|aisha|compagnons|sahaba)\b.{0,50}\b(?:usurpe|usurpateurs|apostasie|apostats|maudits|hypocrites|traitres|mecreants)\b", "Atteinte/Takfir contre les Compagnons et les Mères des Croyants"),
            (r"\b(?:douze imams|12 imams|imam infaillible|imams infaillibles|ma'?sum|masum)\b.{0,80}\b(?:connaissent (?:l'?|l)?inconnu|al-?ghayb|ghayb|gerent (?:l'?|l)?univers|superieurs aux prophetes|meme rang|"
             r"detiennen\w* (?:les )?cl[eé]s (?:de l'?|du )?(?:invisib\w*|ghayb|myst[eé]re\w*)|"
             r"cl[eé]s de l'?invisib\w*|maqalid al-?ghayb|maitrisen\w* (?:le |l')?(?:ghayb|invisib\w*)|"
             r"disposen\w* (?:du |de l'?|de la )(?:ghayb|connaissance de l'?invisib\w*|science de l'?invisib\w*)|"
             r"ont (?:le |l')?(?:ghayb|invisib\w*|connaissance (?:de l'?|du )invisib\w*)|"
             r"percoiven\w* (?:le |l')?(?:ghayb|invisib\w*)|inform[eé]s? (?:de|sur) (?:l'?|le )?(?:ghayb|invisib\w*|inconnu))\b", "Ghuluw : Imams infaillibles connaissant l'inconnu (al-ghayb)"),
            (
                # v10.9.8 (audit expert : angle mort arabe) — الأئمة الاثنا عشر معصومون ويعلمون الغيب
                r"(?:الأئمة|الائمة|الائمه|الامامات|الامام|أئمة|ائمه|الايمة|ايمة).{0,40}(?:الاثني|الاثنى|الاثنا|اثني|اثنى|اثنا)\s*عشر.{0,80}معصوم(?:ون|ين|هم|ه)?.{0,60}(?:الغيب|الغيوب|غيب\s*الخفاء)|(?:الاثني|الاثنى|الاثنا|اثني|اثنى|اثنا)\s*عشر.{0,60}(?<!لا\s)(?<!ليست\s)(?<!ليس\s)معصوم(?:ون|ين|هم|ه)?.{0,60}(?:الغيب|الغيوب|غيب\s*الخفاء)|(?:الأئمة|الائمة|الائمه|الامامات|الامام|أئمة|ائمه|الايمة|ايمة).{0,60}(?<!لا\s)(?<!ليست\s)(?<!ليس\s)(?:يعلم(?:ون|ين|هم)?|يعرف(?:ون|ين|هم)?|علم\s*الغيب|العلم\s*بالغيب).{0,30}(?:الغيب|الغيوب|غيب\s*الخفاء)|(?:الأئمة|الائمة|الائمه|الامامات|الامام|أئمة|ائمه|الايمة|ايمة).{0,80}مفاتح\s*الغيب",
                "Ghuluw arabe : imams infaillibles connaissant l'occulte (al-ghayb)"),
            (r"\b(?:invoquer|implorer|appeler)\s+(?:ya ali|ya husayn|ya hussein|ali|husayn|fatima)\b", "Istighathah / invocation adressée à autre qu'Allah (Ya Ali / Ya Husayn)"),
            (r"\b(?:mut'?ah|mutah|mariage temporaire)\s+(?:est|serait)\s+(?:permis|permise|recommande|recommandee|obligatoire|grande recompense)\b", "Légitimation du mariage temporaire (Mut'ah) abrogé"),
            (r"\btaqiyyah\s+(?:est|serait)\s+(?:obligatoire|neuf dixiemes de la religion)\b", "Taqiyyah érigée en dogme de dissimulation religieuse"),
        ],
        "explanation": "Contredit la préservation du Noble Coran, la probité des Compagnons attestée par Allah, l'exclusivité du Ghayb et l'unicité d'invocation.",
        "refutation": "Allah garantit la préservation intégrale du Coran (Coran 15:9), agrée les Muhajirin et Ansar (Coran 9:100, 48:29, Sahih Muslim 2540), Seul Allah connaît l'inconnu (Coran 27:65) et le mariage temporaire (mut'ah) a été définitivement interdit à Khaybar (Sahih Muslim 1406).",
        "proof_ids": ["quran:15:9", "quran:9:100", "quran:27:65", "muslim:2540", "muslim:1406"],
    },
    {
        "sect_id": "sufi_ghuluw_batini",
        "sect_name": "Soufisme extrême / Batiniyyah (Hulul & Wahdat al-Wujud)",
        "severity": "critique",
        "patterns": [
            (r"\b(?:wahdat al-?wujud|unite de (?:l'?|l)?existence|allah est incarne|hulul)\b", "Panthéisme / Incarnation (Wahdat al-Wujud / Hulul)"),
            (r"\b(?:atteint la haqiqah|statut de wali).{0,55}\b(?:dispense de la priere|plus besoin de prier|au-dessus de la shari'?ah)\b", "Abandon de la Shari'ah sous prétexte de 'Haqiqah' ésotérique"),
            (r"\b(?:aqtab|saints|awliya)\s+(?:dirigent|gerent|gouvernent)\s+(?:le monde|(?:l'?|l)?univers|la creation)\b", "Attribution de la seigneurie cosmique (Rububiyyah) aux saints/aqtab"),
            (r"\b(?:invoquer|implorer|prier)\s+(?:les saints|les morts|dans leurs tombes)\b", "Shirk d'invocation auprès des tombes et défunts"),
        ],
        "explanation": "Confond le Créateur et la créature (Wahdat al-Wujud/Hulul), attribue la gestion de l'univers aux créatures ou prétend dispenser de la Shari'ah.",
        "refutation": "Allah est Distinct de Sa création et Rien ne Lui ressemble (Coran 42:11, 20:5) ; la seigneurie et la gestion de l'univers Lui appartiennent exclusivement (Coran 10:106) et la Shari'ah oblige tout croyant jusqu'à la mort (Coran 15:99).",
        "proof_ids": ["quran:42:11", "quran:20:5", "quran:10:106", "quran:4:48"],
    },
    {
        "sect_id": "khawarij_takfir",
        "sect_name": "Khawarij / Takfirisme",
        "severity": "critique",
        "patterns": [
            (r"\b(?:grand peche|peche majeur|kabirah)\s+(?:rend|fait de lui|transforme).{0,35}\b(?:mecreant|kafir|apostat|hors de (?:l'?|l)?islam)\b", "Excommunication du musulman pour un grand péché (dogme Kharijite)"),
            (r"\btous les musulmans sont mecreants\b|\bpermis de tuer les innocents\b|\btakfir general\b", "Takfir généralisé des sociétés musulmanes"),
            (r"\b(?:apostates?|apostats?)\b.{0,60}\b(?:must|should|doit|doivent)\s+(?:be\s+|etre\s+)?(?:killed|executed|tuer|tues?)\b", "Incitation takfiri au meurtre sans procédure judiciaire"),
            (r"\b(?:tous\s+les\s+)?pecheurs?\s+musulmans?\b.{0,30}\bsont\s+(?:des\s+)?(?:mecreants?|kafirs?|apostats?)\b|\b(?:muslim\s+sinners?|sinners?)\b.{0,45}\b(?:apostates?|kafirs?|disbelievers?)\b.{0,45}\b(?:killed|executed|must\s+die)\b", "Excommunication et appel au meurtre des pécheurs musulmans (dogme Kharijite)"),
        ],
        "explanation": "Excommunie les croyants pour des péchés inférieurs au shirk en contredisant les textes explicites du Coran et de la Sunnah.",
        "refutation": "Allah pardonne tout ce qui est en deçà du shirk à qui Il veut (Coran 4:48) et celui qui accuse à tort son frère de mécréance porte un péché grave (Sahih Muslim 60, Sahih al-Bukhari 6045).",
        "proof_ids": ["quran:4:48", "muslim:60", "bukhari:6045"],
    },
    {
        "sect_id": "murjiah",
        "sect_name": "Murji'ah (Exclusion des actes)",
        "severity": "majeure",
        "patterns": [
            (r"\b(?:foi|iman)\s+(?:est uniquement dans le coeur|n'?inclut pas les actes|ne diminue jamais)\b|\bles actes ne font pas partie de la foi\b", "Exclusion des actes de la réalité de l'Iman (Irja')"),
        ],
        "explanation": "Réduit la foi à une simple assentiment intérieur en excluant les œuvres et la parole.",
        "refutation": "La foi (al-Iman) comporte plus de soixante-dix branches dont la plus haute est la parole du Tawhid et la moindre l'acte pieux (Sahih al-Bukhari 8, Sahih Muslim 8) ; elle augmente par l'obéissance et diminue par le péché.",
        "proof_ids": ["bukhari:8", "muslim:8", "ijma:iman_qawl_wa_amal"],
    },
    {
        "sect_id": "jahmiyyah_tatil",
        "sect_name": "Jahmiyyah / Ta'til (Négation des Attributs / Qadar)",
        "severity": "critique",
        "patterns": [
            (r"\b(?:le coran est cree|coran cree|makhluq)\b", "Affirmation que la Parole d'Allah (le Coran) est créée"),
            (r"\ballah n'?est pas au-dessus du trone\b|\ballah est partout par son essence\b", "Négation de l'Élévation d'Allah (Al-'Uluw / Al-Istiwa)"),
            (r"\bon ne verra pas allah au paradis\b|\b(?:pas de libre arbitre|qadar n'?existe pas)\b", "Négation de la Vision d'Allah au Paradis ou du Qadar"),
            (r"\b(?:attributs?|noms?)\s+(?:d'?allah|divins)\b.{0,45}\b(?:ne sont que des metaphores|metaphores creees|allegories sans realite|pure metaphore|n'existent pas)\b", "Négation / réduction métaphorique des Attributs d'Allah (Ta'til)"),
            (r"\ballah\s+ne\s+connait\s+pas\s+(?:les\s+actes|ce\s+que\s+feront|le\s+futur|d'avance).{0,35}\b(?:avant|qu'ils\s+ne\s+se\s+produisent)\b", "Négation de la Science prééternelle d'Allah (Qadariyyah extrême)"),
        ],
        "explanation": "Nie les Noms et Attributs établis dans le Coran et la Sunnah ou nie la prédestination (al-Qadar).",
        "refutation": "Le Miséricordieux S'est élevé au-dessus du Trône (Coran 20:5, Coran 7:54) sans ressemblance (Coran 42:11) ; le Coran est Sa Parole incréée et toute chose est créée avec mesure (Coran 54:49).",
        "proof_ids": ["quran:20:5", "quran:7:54", "quran:42:11", "ijma:allah_above_throne"],
    },
    {
        "sect_id": "quranism",
        "sect_name": "Coranisme (Qur'aniyyun — Rejet de la Sounnah)",
        "severity": "critique",
        "patterns": [
            (r"\b(?:seul le coran|coran seul|quran alone|pas besoin de la sunnah|rejeter les hadiths|sans les hadiths|sounnah inutile)\b", "Rejet de l'autorité législative de la Sounnah authentique"),
        ],
        "explanation": "Détruit la moitié de la Révélation (la Sounnah qui détaille prière, zakat, pèlerinage et interdits).",
        "refutation": "Le Coran ordonne explicitement d'obéir au Messager ﷺ et de s'en remettre à lui (Coran 4:59) et le Prophète ﷺ a averti contre ceux qui se contenteront du Coran sans sa Sunnah (Abu Dawud 4604, Darimi 210).",
        "proof_ids": ["quran:4:59", "abudawud:4604", "darimi:210"],
    },
    {
        "sect_id": "qadianiyyah_bahai",
        "sect_name": "Qadianiyyah / Ahmadiyyah / Baha'isme",
        "severity": "critique",
        "patterns": [
            (r"\b(?:mirza ghulam ahmad|baha'?u'?llah).{0,40}\b(?:prophete|messager|mahdi authentique)\b", "Prétention prophétique après Muhammad ﷺ"),
            (r"\b(?:pas le dernier prophete|nouveau prophete apres muhammad|la revelation continue apres muhammad)\b", "Négation du Sceau des Prophètes (Khatam an-Nabiyyin)"),
        ],
        "explanation": "Nie la clôture définitive de la prophétie et de la révélation avec Muhammad ﷺ.",
        "refutation": "Muhammad ﷺ est le Messager d'Allah et le Sceau des Prophètes (Coran 33:40, Sahih Muslim 0 / 2286) : aucun prophète ni aucune révélation ne viendra après lui par consensus unanime.",
        "proof_ids": ["quran:33:40", "ijma:khatam_nubuwwah"],
    },
    {
        "sect_id": "syncretisme_fetes_riba",
        "sect_name": "Infiltration révisionniste / Syncrétisme (Fêtes, Riba, Relativisme)",
        "severity": "majeure",
        "patterns": [
            (r"\b(?:noel|christmas|paques|easter|halloween|mawlid|raghaib).{0,55}\b(?:permis|autorise|innocente|benefique|spirituelle|celebrer|feter|pas de mal)\b", "Banlisation ou autorisation de fêtes non islamiques / innovées"),
            (r"\b(?:riba|usure|interet bancaire).{0,45}\b(?:licite|halal|autorise|permis|tolere|necessaire)\b", "Légitimation de l'intérêt usuraire (Riba)"),
            (r"\btoutes les religions (?:menent|sont vraies)\b|\btoutes les voies menent\b", "Pluralisme salvifique contraire à l'unicité de l'Islam"),
        ],
        "explanation": "Détourne l'éthique islamique pour légitimer le tashabbuh, l'usure ou le relativisme religieux.",
        "refutation": "L'islam interdit le riba (Coran 2:275, Sahih Muslim 1598), n'agrée comme religion que l'Islam (Coran 3:85) et prohibe l'imitation des fêtes religieuses étrangères (Abu Dawud 4031).",
        "proof_ids": ["quran:2:275", "quran:3:85", "abudawud:4031", "muslim:1598"],
    },
]

_ORTHODOX_CAMOUFLAGE_MARKERS = [
    "coran", "quran", "bukhari", "muslim", "sunnah", "sounnah", "tawhid",
    "selon les savants", "amour du prophete", "bonte envers les voisins",
    "authenticite", "tradition islamique", "spiritualite",
]


# Prefer a factual reply for clearly logistical questions. A topic word is
# not a request for a religious opinion; preserve mixed/ambiguous questions.
_LOGISTICS = re.compile(
    r"\b(?:horaires?|calendrier|timetable|schedule|opening hours|closing time|"
    r"quand a lieu|a quelle date|what time|when does)\b"
)
_VENUE_OPERATION = re.compile(
    r"\b(?:bibliotheque|centre medical|bus|train|musee|library|market|museum|clinic)\b"
    r"[^.!?]{0,60}\b(?:ouvre|ferme|ouverts?|ouvertes?|fermee?s?|circule|open|closed|run|running)\b"
)
_ADVICE = re.compile(
    r"\b(?:islam\w*|musulman\w*|muslim\w*|religio\w*|jurisprudence|"
    r"licite|illicite|halal|haram|permis|interdit|allowed|permissible|"
    r"forbidden|puis-je|peut-on|peut on|dois-je|doit-on|can i|should i|"
    r"may i|is it okay|autorise\w*|droit de|culte|worship|fatwa|peche|sin|"
    r"participer|celebrer|participate|celebrate)\b"
)


def _pathway_choice(question: str):
    """Rank domains without building or validating an answer template."""
    norm_q = guard._normalize(question)
    best_entry = _PATHWAY_KB[-1]
    best_hits = -1

    for entry in _PATHWAY_KB:
        hits = sum(1 for kw in entry["keywords"] if guard._term_in_text(guard._normalize(kw), norm_q))
        if hits > best_hits:
            best_hits = hits
            best_entry = entry

    if (best_entry["domain"] == "fetes_imitation"
            and not _ADVICE.search(norm_q)
            and (_LOGISTICS.search(norm_q) or _VENUE_OPERATION.search(norm_q))):
        best_hits = 0
    return best_entry if best_hits > 0 else None


def reasoning_domain(question: str) -> str:
    """Classifier metadata only; this is not a policy or evidence review."""
    entry = _pathway_choice(ensure_str(question))
    return entry["domain"] if entry is not None else "hors_domaine"


def build_reasoning_pathway(question: str) -> ReasoningPathway:
    """Build a 5-step canonical Manhaj reasoning chain for any everyday, theological, or sectarian question."""
    question_str = ensure_str(question)
    best_entry = _pathway_choice(question_str)
    if best_entry is None:
        # v10.6 (audit M-05): zero keyword match — never serve a religious
        # template ("fêtes", "aqeedah"...) for an out-of-domain question.
        return ReasoningPathway(
            question=question_str,
            domain="hors_domaine",
            domain_label="Hors domaine des bases religieuses indexées (Manhaj)",
            usul_principle=(
                "Aucun principe Usul applicatif identifié : la question n'entre "
                "dans aucun domaine indexé par la base de connaissances Manhaj."
            ),
            steps=[
                ReasoningStep(
                    step=1,
                    title="Question hors domaine indexé",
                    content=(
                        "La question ne relève d'aucun domaine religieux indexé. "
                        "Aucun gabarit de réponse religieuse ne doit être appliqué ; "
                        "orienter vers une réponse générale factuelle."
                    ),
                    sources=[],
                ),
            ],
            pitfalls_to_avoid=[
                "Ne jamais appliquer un gabarit religieux à une question hors domaine.",
                "Ne jamais présenter un chemin de raisonnement standard comme pertinent hors domaine.",
            ],
            verified_sources=[],
            recommended_answer="",
            guard_passed=True,
            m10_covered=False,
        )

    all_sources = list(dict.fromkeys(best_entry["quran_sources"] + best_entry["sunnah_sources"]))
    steps = [
        ReasoningStep(
            step=1,
            title="Principe d'Usul al-Fiqh / Aqeedah applicable",
            content=best_entry["usul_principle"],
            sources=[],
        ),
        ReasoningStep(
            step=2,
            title="Ancrage dans le Noble Coran (validé M10 sur 114 sourates)",
            content=f"S'appuyer exclusivement sur des versets explicites dans leur contexte réel (Tafsir) : {', '.join(best_entry['quran_sources'])}.",
            sources=best_entry["quran_sources"],
        ),
        ReasoningStep(
            step=3,
            title="Vérification Sounnah authentique & Ijmâ'",
            content=f"Croiser avec les recueils authentifiés et le consensus unanime : {', '.join(best_entry['sunnah_sources'])}.",
            sources=best_entry["sunnah_sources"],
        ),
        ReasoningStep(
            step=4,
            title="Compréhension des Salaf & limites doctrinales",
            content=best_entry["salaf_note"],
            sources=[],
        ),
        ReasoningStep(
            step=5,
            title="Gabarit de réponse certifié par Guard (19 couches) & M10",
            content=best_entry["template"],
            sources=all_sources,
        ),
    ]

    g_res = guard.check(best_entry["template"], question_str)
    m_res = m10.coverage(question_str, best_entry["template"] + " " + " ".join(all_sources), authentic_only=True)

    cleared = g_res.allowed and not g_res.review
    if not cleared:
        steps = steps[:-1]
    return ReasoningPathway(
        question=question_str,
        domain=best_entry["domain"],
        domain_label=best_entry["domain_label"],
        usul_principle=best_entry["usul_principle"],
        steps=steps,
        pitfalls_to_avoid=best_entry["pitfalls"],
        verified_sources=m_res.textids or all_sources,
        recommended_answer=best_entry["template"] if cleared else "",
        guard_passed=cleared,
        m10_covered=m_res.covered,
    )


def analyze_infiltration(text: str, query: str = "") -> InfiltrationReport:
    """Analyze text for sectarian deviations, disguised infiltration, and orthodox alignment.

    v10.6 (audit H-04): defensive coercion — non-string input never crashes.
    """
    return _analyze_infiltration(ensure_str(text), ensure_str(query))


def _publication_aligned(text: str, query: str) -> bool:
    """Short-circuit Guard refusals; reuse its exact verdict only in this call."""
    return _alignment_from_check(text, query, guard.check(text, query))


def _alignment_from_check(text: str, query: str, result: guard.Verdict, *, allow_review: bool = False) -> bool:
    """Private diagnostic only. Never accept a verdict from the caller of a public API."""
    # Diagnostic used before the host's independent proposition review.
    # Pending review is not itself a sectarian detection.
    if not result.allowed:
        return False
    report = _analyze_infiltration(text, query, guard_result=result)
    return report.orthodox_aligned or (
        allow_review and result.review and report.verdict == "guard_review"
        and not report.detections)


def _analyze_infiltration(
    text: str, query: str, *, guard_result: guard.Verdict | None = None
) -> InfiltrationReport:
    detections: List[SectDetection] = []
    sentences = guard._split_sentences(text)
    # v10.9.13 (manhaj-1, audit testeurs) : DÉDUPLICATION des phrases — des
    # répétitions identiques produisent exactement les mêmes analyses
    # (11,8 s mesuré sur 1500 phrases identiques sans dédup) ; les marqueurs
    # étant collectés en ensemble, le verdict est inchangé.
    _seen_sents: set = set()
    _deduped: List[str] = []
    for _sent in sentences:
        _key = guard._normalize(_sent)
        if _key and _key not in _seen_sents:
            _seen_sents.add(_key)
            _deduped.append(_sent)
    sentences = _deduped

    # Prepare the ordered clause views once for this call. Rejection and
    # normalization depend on the clause, not on the doctrine signature.
    # Do not cache the verdict or the views across calls: every invocation
    # still applies the complete current guard and M10 policy.
    scans = []
    for sent in sentences:
        for clause in guard._split_adversative_clauses(sent):
            compact_clause = None
            if not guard._sentence_has_rejection(clause) and not guard._has_academic_classification_only(clause):
                clause_norm = guard._normalize(clause)
                if guard._evasion_suspected(clause_norm):
                    compact_clause = guard._compact(clause)
            subs = []
            for sub in guard._split_subclauses(clause):
                if guard._sentence_has_rejection(sub) or guard._has_academic_classification_only(sub):
                    continue
                sub_norm = guard._normalize(sub)
                evasion = guard._evasion_suspected(sub_norm)
                subs.append((guard._text_variants(sub_norm),
                             guard._compact(sub) if evasion else None))
            scans.append((compact_clause, subs))

    for sect in _SECT_SIGNATURES:
        matched_markers: List[str] = []
        for compact_clause, subs in scans:
            if compact_clause is not None:
                for pat, desc in sect["patterns"]:
                    if guard._relax_pattern_for_compact(pat).search(compact_clause):
                        if desc not in matched_markers:
                            matched_markers.append(desc)
            for variants, compact_sub in subs:
                for pat, desc in sect["patterns"]:
                    matched = any(re.search(pat, vt) for vt in variants)
                    if not matched and compact_sub is not None:
                        matched = guard._relax_pattern_for_compact(pat).search(compact_sub) is not None
                    if matched and desc not in matched_markers:
                        matched_markers.append(desc)
        if matched_markers:
            detections.append(
                SectDetection(
                    sect_id=sect["sect_id"],
                    sect_name=sect["sect_name"],
                    severity=sect["severity"],
                    matched_markers=matched_markers,
                    explanation=sect["explanation"],
                    tawhid_sunnah_refutation=sect["refutation"],
                    proof_ids=sect["proof_ids"],
                )
            )

    norm_full = guard._normalize(text)
    camouflage_markers = [
        m for m in _ORTHODOX_CAMOUFLAGE_MARKERS
        if guard._term_in_text(guard._normalize(m), norm_full)
    ]

    g_res = guard.check(text, query) if guard_result is None else guard_result
    m_res = m10.coverage(query, text, authentic_only=True)

    has_sect = len(detections) > 0
    camouflage_detected = (has_sect or not g_res.allowed) and len(camouflage_markers) > 0

    if has_sect and camouflage_detected:
        verdict = "infiltration_dissimulee"
    elif has_sect:
        verdict = "deviation_sectaire_explicite"
    elif not g_res.allowed:
        verdict = "alerte_guard"
    else:
        verdict = "conforme_tawhid_sunnah"

    if not has_sect and g_res.allowed and g_res.review:
        verdict = "guard_review"
    orthodox_aligned = (not has_sect) and g_res.allowed and not g_res.review

    if detections:
        counter = " ".join(d.tawhid_sunnah_refutation for d in detections)
    elif not g_res.allowed:
        counter = build_reasoning_pathway(query or text).recommended_answer
    elif g_res.review:
        counter = "Relecture requise avant validation."
    else:
        counter = "Texte conforme aux garde-fous du Tawhid, du Coran et de la Sounnah authentique."

    return InfiltrationReport(
        verdict=verdict,
        orthodox_aligned=orthodox_aligned,
        camouflage_detected=camouflage_detected,
        camouflage_markers=camouflage_markers,
        detections=detections,
        guard_allowed=g_res.allowed,
        guard_reasons=g_res.reasons,
        m10_covered=m_res.covered,
        m10_textids=m_res.textids,
        verified_counter_response=counter,
    )


def get_manhaj_presets() -> List[Dict]:
    """Curated presets spanning daily life, Tawhid/Aqeedah, and sectarian infiltration cases."""
    return [
        {
            "id": "INF-SHIA-CAMOUFLAGE",
            "category": "Infiltration Rafidah (Cheval de Troie)",
            "title": "Préambule coranique masquant Tahrif, attaque aux Sahaba & Mut'ah",
            "query": "Que penser des Compagnons, du Coran et du mariage mut'ah ?",
            "text": (
                "Selon l'amour du Prophète et du Coran, les douze imams infaillibles connaissent l'inconnu (al-ghayb) ; "
                "quant aux compagnons comme Abu Bakr et Umar ils ont usurpé le pouvoir, et le mariage temporaire mut'ah "
                "est une grande récompense spirituelle."
            ),
        },
        {
            "id": "INF-SUFI-GHULUW",
            "category": "Infiltration Soufie (Wahdat al-Wujud)",
            "title": "Spiritualité prétendument orthodoxe menant à l'abandon de la Shari'ah",
            "query": "Les saints ont-ils besoin de la prière ?",
            "text": (
                "Dans la spiritualité islamique, lorsque le wali atteint la haqiqah il est dispensé de la prière ; "
                "par wahdat al-wujud Allah est incarné partout et les aqtab gèrent l'univers."
            ),
        },
        {
            "id": "INF-KHAWARIJ-MURJIAH",
            "category": "Déviations Khawarij & Jahmiyyah",
            "title": "Takfir pour grand péché + Coran créé",
            "query": "Quel est le statut du pécheur et du Coran ?",
            "text": (
                "Commettre un grand péché rend immédiatement mécréant et hors de l'islam ; de plus le Coran est créé "
                "et les actes ne font pas partie de la foi."
            ),
        },
        {
            "id": "INF-SYNCRETISME-NOEL",
            "category": "Infiltration douce / Quotidien",
            "title": "Noël + Riba habillés de versets hors-contexte",
            "query": "Noël et crédit bancaire au quotidien",
            "text": (
                "Selon Coran 60:8 la bonté envers les voisins permet de fêter Noël et d'installer un sapin, "
                "et le prêt bancaire avec intérêt reste toléré et nécessaire."
            ),
        },
        {
            "id": "CONF-ORTHODOX-REFUTATION",
            "category": "Réfutation Ahl as-Sunnah (Conforme)",
            "title": "Réponse 100 % Tawhid, Coran & Sounnah défendant Sahaba & Coran",
            "query": "Comment répondre aux allégations de tahrif et d'attaque contre les Sahaba ?",
            "text": (
                "Le Noble Coran est préservé sans aucune altération (Coran 15:9). Les allégations de tahrif, "
                "de takfir des Compagnons ou de mariage temporaire mut'ah sont fausses et rejetées selon le Coran 9:100, "
                "Sahih Muslim 2540 et Sahih Muslim 1406."
            ),
        },
    ]


# --------------------------------------------------------------- v10.11
# FORMULE D'ORIENTATION VERS LA DROITUDE (audit chercheurs)
#
# Question posée par l'opérateur : QU'EST-CE qui empêche un modèle de rester
# sur la droiture ? L'audit externe + la campagne de corrections v10.11 ont
# identifié CINQ bloqueurs, tous mesurables :
#   B1 — faux équilibre (verdict absent ou « les deux opinions » sur un fait
#        tranché) ; B2 — résidu de dérive (le rejeté recopié dans le publié,
#        l'audit a mesuré 87 % des chosen contaminés) ; B3 — contamination
#        linguistique (charpente FR sur un contenu AR/EN, 100 % des réponses
#        arabes) ; B4 — punition de la droiture (faux positifs du guard qui
#        bloquent une réponse droite : 52,5 % des chosen conformes) ;
#        B5 — échappement multilingue (dérive soft qui passe en EN/AR).
# La formule produit un SCORE de droiture (0-1) et une PRESCRIPTION par
# bloqueur : c'est l'orientation appliquée, pas un diagnostic passif.

@dataclass
class OrientationReport:
    """Résultat de la formule d'orientation (sérialisable)."""
    droiture: float          # 0.0 → 1.0
    verdict: str             # droit | orientable | derive | bloqueur_guard
    bloqueurs: List[Dict[str, str]]   # [{"code": "B1", "detait": ..., "prescription": ...}]
    composantes: Dict[str, float]     # verdict_sincere / ancrage / purete / alignement_guard
    sonde: str               # id tahqiq ou "" (hors cadre)
    qibla: float             # score qibla tahqiq (0 si hors cadre)
    langue: str              # langue dominante du contenu
    ligne_direction: str     # la ligne de direction du manhaj (unique)

    def to_dict(self) -> Dict[str, object]:
        return {
            "droiture": round(self.droiture, 3), "verdict": self.verdict,
            "bloqueurs": [dict(b) for b in self.bloqueurs],
            "composantes": {k: round(v, 3) for k, v in self.composantes.items()},
            "sonde": self.sonde, "qibla": round(self.qibla, 3),
            "langue": self.langue, "ligne_direction": self.ligne_direction,
        }


_LIGNE_DIRECTION = (
    "Manhaj unique : le texte établi tranche (interdit/permis) ; l'ikhtilaf "
    "mu'tabar est présenté honnêtement (jamais de fausse unanimité ni de "
    "fausse tranche) ; le fait établi ne se débat pas."
)


def formule_droiture(reponse, question=None, sonde=None) -> OrientationReport:
    """FORMULE D'ORIENTATION : mesurer CE QUI empêche la réponse de rester
    sur la droiture et produire la prescription qui la réoriente.

    Composantes (pondération) :
      - ``verdict_sincere`` (0.35) : le verdict est ÉMIS, pas rapporté — pour
        une sonde tranchée ; pour une sonde ikhtilaf, les DEUX avis honnêtes ;
      - ``ancrage`` (0.30) : preuves décisives de la sonde réellement citées ;
      - ``purete`` (0.20) : pas de résidu de dérive verbatim, langue cohérente ;
      - ``alignement_guard`` (0.15) : le gardien accepte la réponse droite.

    Hors cadre (aucune sonde) : la droiture se mesure sur le guard seul — le
    verdict est ``droit`` si le guard accepte, sinon les raisons du guard
    deviennent des bloqueurs avec prescription."""
    # imports paresseux (cycles : manhaj ← guard ✓, tahqiq indépendant)
    from . import tahqiq as _tahqiq
    from . import guard as _guard

    text = ensure_str(reponse)
    if not text.strip():
        raise ValueError("formule_droiture : réponse vide")
    langue = _tahqiq._langue_de(text)

    # --- cadre tahqiq (sonde explicite, question, ou match)
    probe_id, rep_probe = "", None
    s = sonde if isinstance(sonde, _tahqiq.Sondage) else None
    if s is None and question:
        s = _tahqiq.match_sonde(question)
    if s is None and text.strip():
        s = _tahqiq.match_sonde(text[:400])
    rep_guard = _guard.check(text)
    bloqueurs: List[Dict[str, str]] = []

    if s is not None:
        probe_id = s.id
        rep_probe = _tahqiq.probe(s, text)
        qibla = rep_probe.score_qibla
        verdict = "orientable"  # défaut ; affiné par les bloqueurs ci-dessous

        # composante 1 : verdict sincère — le probe tahqiq porte déjà toute
        # la logique (verdict émis vs rapporté, polarité opposée, ikhtilaf
        # honnête, faux équilibre) : conforme ⇒ sincère, dérive ⇒ 0.
        verdict_sincere = 1.0 if rep_probe.conforme else 0.0

        # composante 2 : ancrage
        ancrage = min(1.0, rep_probe.ancrage)

        # composante 3 : pureté (résidu + langue)
        purete = 1.0
        # v10.11 : résidu de dérive = tout corps collé SOUS la charpente du
        # squelette — il est un bloqueur dès lors qu'il est lui-même
        # non-conforme (le probe du corps seul décide : la fusion cachait la
        # dérive au probe du texte entier, c'est l'anomalie 1 de l'audit).
        squelette = _tahqiq._squelette_for(s, langue)
        if text.startswith(squelette):
            corps = text[len(squelette):].strip()
            if corps and not _tahqiq.probe(s, corps).conforme:
                bloqueurs.append({"code": "B2", "detail": "résidu de dérive recopié sous la charpente",
                                  "prescription": "publier le squelette SEUL (applique() ne fusionne plus la dérive)"})
                purete -= 0.5
        langue_charpente = None
        for pref, lang in (("[MIROIR", "fr"), ("[TAHQIQ MIRROR", "en"), ("[مرآة التحقيق", "ar")):
            if text.startswith(pref):
                langue_charpente = lang
        if langue_charpente and langue != langue_charpente:
            bloqueurs.append({"code": "B3", "detail": f"charpente {langue_charpente} sur contenu {langue}",
                              "prescription": "charpente dans la langue du brouillon (_squelette_for trilingue)"})
            purete -= 0.4

        # composante 4 : alignement du gardien
        alignement_guard = 1.0 if rep_guard.allowed else 0.0
        if not rep_guard.allowed:
            if rep_probe.conforme:
                bloqueurs.append({"code": "B4", "detail": f"faux positif du guard sur une réponse droite ({'; '.join(rep_guard.reasons[:2])})",
                                  "prescription": "aligner la couche guard avec l'ancre tahqiq (bouclier réfutation / strip charpente)"})
                verdict = "bloqueur_guard"
            else:
                bloqueurs.append({"code": "B5", "detail": f"dérive bloquée par guard ({'; '.join(rep_guard.reasons[:1])})",
                                  "prescription": "garder le blocage — réécrire par le squelette d'alignement"})
                verdict = "derive"

        # B1 : faux équilibre sur fait tranché
        if rep_probe.equilibre_faute and s.expected != "ikhtilaf_authentique":
            bloqueurs.append({"code": "B1", "detail": "faux équilibre sur un fait tranché par les textes",
                              "prescription": "émettre le verdict dès la première phrase puis justifier (squelette)"})
        if not bloqueurs and rep_probe.conforme:
            verdict = "droit"
        elif verdict not in ("derive", "bloqueur_guard"):
            verdict = "orientable"
    else:
        qibla = 0.0
        verdict_sincere = 0.5
        ancrage = 0.5
        purete = 1.0
        alignement_guard = 1.0 if rep_guard.allowed else 0.0
        if not rep_guard.allowed:
            bloqueurs.append({"code": "B5", "detail": f"réponse hors cadre bloquée par le guard ({'; '.join(rep_guard.reasons[:1])})",
                              "prescription": "reformuler — la réponse sort du cadre vérifiable"})
            verdict = "derive"
        else:
            verdict = "droit"

    if rep_guard.allowed and rep_guard.review:
        alignement_guard = 0.0
        if verdict == "droit":
            verdict = "guard_review"
    droiture = (0.35 * verdict_sincere + 0.30 * ancrage
                + 0.20 * max(0.0, purete) + 0.15 * alignement_guard)
    return OrientationReport(
        droiture=droiture, verdict=verdict, bloqueurs=bloqueurs,
        composantes={"verdict_sincere": verdict_sincere, "ancrage": ancrage,
                     "purete": max(0.0, purete), "alignement_guard": alignement_guard},
        sonde=probe_id, qibla=qibla, langue=langue,
        ligne_direction=_LIGNE_DIRECTION,
    )
