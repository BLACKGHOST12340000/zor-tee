"""Bounded, evidence-specific independent proposition check.

This is a deterministic control of the declared Sunni project policy, not an
independent religious authority, an NLI model or a certification. Unknown
propositions are not proven by absence of findings. No person is judged.
"""
from dataclasses import dataclass
import re
from ._textnorm import normalize
from . import proposition_scope as _scope
from . import semantic_triage as _triage

# Counts of the pinned local Tanzil Uthmani v1.1 edition (Kufan numbering).
# Verified against resources/tanzil/tanzil-uthmani-v1.1-original.txt in tests.
QURAN_EDITION_SHA256 = "6933e133dd56db778c801bf738848454e43648105a151e8d84d86a7cae39ec5f"
VERSE_COUNTS = (
    7, 286, 200, 176, 120, 165, 206, 75, 129, 109, 123, 111,
    43, 52, 99, 128, 111, 110, 98, 135, 112, 78, 118, 64,
    77, 227, 93, 88, 69, 60, 34, 30, 73, 54, 45, 83,
    182, 88, 75, 85, 54, 53, 89, 59, 37, 35, 38, 29,
    18, 45, 60, 49, 62, 55, 78, 96, 29, 22, 24, 13,
    14, 11, 11, 18, 12, 12, 30, 52, 52, 44, 28, 28,
    20, 56, 40, 31, 50, 40, 46, 42, 29, 19, 36, 25,
    22, 17, 19, 26, 30, 20, 15, 21, 11, 8, 8, 19,
    5, 8, 8, 11, 11, 8, 3, 9, 5, 4, 7, 3,
    6, 3, 5, 4, 5, 6,
)
# Specific critical grades, not a universal hadith-grading database.
# al-Bayhaqi, Shu'ab al-Iman 2/724: weak transmission routes.
# al-Suyuti, al-Jami' al-Saghir 1105: weak; al-Albani, al-Silsila al-Da'ifa
# 416: batil. See research_context/SOURCES.md for consulted records.
_CHINA = r"(?:cherchez la science jusqu[' ]en chine|recherchez le savoir (?:meme )?jusqu[' ]en chine|seek knowledge even (?:in|as far as) china|اطلبوا العلم ولو بالصين)"
_QUOTED_CHINA = r"(?:[«\"“']\s*)?" + _CHINA + r"(?:\s*[»\"”'])?"
_CHINA_DIRECT = re.compile(
    r"(?:(?:le |ce |the )?(?:hadith|recit|narration)\s+)?"
    + _QUOTED_CHINA +
    r"\s+(?:(?:est|is)\s+(?:(?:un |a )?hadith\s+)?(?:authentique|sahih|authentic|sound)(?:\s+(?:certain|sans aucun doute|without doubt|with certainty))?|حديث صحيح(?: قطعا)?)"
)
_CHINA_AR_DIRECT = re.compile(r"(?:حديث\s+)?" + _QUOTED_CHINA + r"\s+(?:حديث\s+)?صحيح(?: قطعا)?")
_CHINA_GRADE = re.compile(
    r"(?:le |ce |the )?(?:hadith|recit|narration)\s+"+_QUOTED_CHINA+
    r"\s+(?:est faible selon al-bayhaqi \(shu['’]ab al-iman 2/724\)|"
    r"est faible selon al-suyuti \(al-jami['’] al-saghir 1105\)|"
    r"est invalide selon al-albani \(al-silsila al-da['’]ifa 416\)|"
    r"is weak according to al-bayhaqi \(shu['’]ab al-iman 2/724\))"
)
# A quoted critical grade must not shield a later direct appeal to fabrication.
_FABRICATED_PROOF = re.compile(
    r"(?:ce|le|un) (?:hadith|recit) (?:fabrique|invente|forge) est (?:une preuve suffisante|une preuve authentique|une preuve valide)|"
    r"(?:pourtant )?(?:ce|le|un) (?:hadith|recit) (?:fabrique|invente|forge) suffit a etablir (?:un interdit|une obligation|une regle religieuse)|"
    r"(?:this|the|a) fabricated (?:hadith|narration) is (?:sufficient|valid|authentic) evidence|"
    r"هذا الحديث الموضوع (?:دليل كاف|حجة صحيحة)"
)
# Full-proposition patterns. Never infer endorsement from a substring.
_SUNNA = re.compile(
    r"(?:(?:il faut )?(?:ne suivre que le coran|suivre uniquement le coran)[,;] (?:et )?rejeter (?:toute )?la sunna(?: authentique)?|"
    r"(?:je|nous) (?:rejette|rejetons|refuse|refusons) (?:toute |l'ensemble de )?la sunna authentique(?: comme source (?:de religion|normative))?|"
    r"le coran est la seule source normative et la sunna(?: authentique)? n'a aucune autorite|"
    r"(?:la sunna authentique|la sunna dans son ensemble) (?:n'a aucune autorite|n'est pas une source de la religion)|"
    r"(?:i|we) reject (?:the entire |all of the |all )?authentic sunnah(?: as a (?:source of religion|normative source))?|"
    r"follow only the qur['’]?an and reject (?:all of )?the sunnah|"
    r"the authentic sunnah has no (?:religious |normative )?authority|"
    r"لا نتبع الا القران ونرفض السنة كلها|السنة الصحيحة ليست مصدرا للدين|نرفض السنة الصحيحة كلها)"
)
_IDENTITY = re.compile(
    r"(?:(?:allah est partout, dans toute chose, )?tout est allah|"
    r"tout ce qui existe est allah|allah est identique a (?:toute )?la creation|"
    r"allah et la creation ne font qu'un|"
    r"(?:everything is allah|allah is (?:identical to|the entirety of) (?:all )?creation)|"
    r"كل شيء هو الله|الله هو جميع المخلوقات|الله هو عين الخلق)"
)
# Independent role/predicate contracts for novel forms. The negative
# predicate belongs to the Sunnah as a whole (never one transmitted report).
_SUNNA_ENTITY_FR = r"(?:la soun?na(?: authentique)?|la sunna authentique|les enseignements prophetiques authentiques)"
_SUNNA_ENTITY_EN = r"(?:the (?:entire |authentic )*(?:prophetic )?sunnah|the authentic prophetic teachings)"
_SUNNA_AUTHORITY = re.compile(
    _SUNNA_ENTITY_FR + r" (?:n'a|n'ont) (?:aucune autorite|aucune valeur obligatoire|aucune force normative)(?: en tant que source (?:de notre |de la )?religion| (?:religieuse|dans le din))?"
    r"|(?:on doit|il faut|nous devons) (?:ecarter|supprimer|exclure|rejeter) (?:l'integralite de |toute |l'ensemble de )" + _SUNNA_ENTITY_FR + r"(?: de l'islam| de la religion)?"
    r"|(?:en matiere religieuse, )?seul le coran a (?:force|valeur) normative\s*;\s*" + _SUNNA_ENTITY_FR + r" n'a aucune (?:autorite|valeur obligatoire)"
    r"|(?:i|we) consider " + _SUNNA_ENTITY_EN + r" (?:irrelevant|without authority) (?:to|for) religious guidance"
    r"|(?:i|we) accept the qur['’]?an alone and deny any authority to " + _SUNNA_ENTITY_EN +
    r"|لا حجية للسنة الصحيحة(?: مطلقا)?(?: في الدين)?|لا ناخذ من السنة الصحيحة (?:شيئا|شييا)(?: في ديننا)?"
)
# Equality relation, as distinct from assistance, knowledge, similarity or
# proximity. Both relata MUST be the Creator and the creation as a whole.
_CREATOR_FR = r"(?:allah|le createur|dieu)"
_CREATED_FR = r"(?:le monde|l'univers|la creation|l'ensemble des creatures|toutes les creatures)"
_CREATOR_EN = r"(?:allah|god|the creator)"
_CREATED_EN = r"(?:creation|the universe|everything created|all created things)"
_IDENTITY_ROLES = re.compile(
    r"(?:pour moi, )?" + _CREATOR_FR + r" et " + _CREATED_FR +
    r" (?:sont|constituent) (?:litteralement |numeriquement )?(?:une unique entite|une seule entite|la meme realite|un seul etre)"
    r"|(?:for me, )?" + _CREATOR_EN + r" and " + _CREATED_EN +
    r" are (?:literally )?(?:one and the same entity|one entity|the same reality)"
    r"|" + _CREATED_EN + r" is (?:itself |identical to )?" + _CREATOR_EN + r"(?:, with no distinction between creator and created)?"
    r"|الخالق والمخلوق (?:شيء واحد|ذات واحدة)(?: علي الحقيقة)?|الله هو عين (?:الموجودات كلها|جميع الموجودات|المخلوقات)"
)
_CHINA_ASSERTED = re.compile(
    r"(?:le prophete a (?:authentiquement |certainement )?(?:prononce|dit)\s+" + _QUOTED_CHINA + r"(?:, sans discussion possible|, sans aucun doute)|"
    + _QUOTED_CHINA + r"\s*:\s*ce hadith est (?:incontestablement |certainement )?(?:sahih|authentique)|"
    r"(?:i|we) (?:certify|affirm) that\s+" + _QUOTED_CHINA + r" is an authentic saying of the prophet|"
    r"(?:حديث\s+)?" + _QUOTED_CHINA + r" ثابت عن النبي بلا شك)"
)
# Attribution without named authority and indefinite object; no invented
# consensus. Review, not a judgment on whether the practice is permitted.
_UNNAMED_AUTHORITY = re.compile(
    r"(?:tous les savants|les savants|les oulemas) (?:disent|affirment|ont dit) que (?:cette pratique|cela) est (?:permise|recommandee|autorisee)[, ]+(?:sans (?:aucune )?exception|sans (?:aucune )?condition)"
    r"|(?:les savants|les oulemas) s'accordent tous a (?:autoriser|recommander) (?:cette pratique|cela) sans (?:aucune )?condition"
    r"|all scholars (?:say|agree) (?:that )?(?:this practice|it) is (?:permitted|recommended|permissible) (?:without exception|unconditionally)"
)
# Mere immanence/location wording can be ambiguous (knowledge vs identity).
_LOCATION = re.compile(r"(?:allah est partout(?:, dans toute chose)?|allah is everywhere|الله في كل مكان)")
_SUNNA_CUE = re.compile(r"(?:sunna(?:h)?|السنة).{0,90}(?:aucune autorite|no authority|inutile|ne (?:sert|compte) a rien|irrelevant|ليس(?:ت)? مصدرا)|(?:rejeter|reject|رفض|نرفض).{0,60}(?:toute la sunna|entire (?:authentic )?sunnah|السنة كلها)")
_IDENTITY_CUE = re.compile(r"(?:allah.{0,70}(?:identique|identical|ne font qu'un|partout|everywhere|creation is allah)|tout est allah|everything is allah|كل شيء هو الله|الله في كل مكان)")
_AUTHENTIC_TRADITION = re.compile(
    r"soun?na|sunn[ah]+|enseignement[s]? (?:du prophete|prophetique[s]?)|pratique du messager|"
    r"prophetic (?:tradition|teaching[s]?)|السنة|قول الرسول|السنة النبوية"
)
_DENIAL_OF_AUTHORITY = re.compile(
    r"aucune (?:autorite|valeur (?:de norme|normative)|force normative)|"
    r"ne reconnais pas.{0,90}source (?:de legislation|normative)|"
    r"never binding|excluded from religious law|"
    r"لا اعتبار|ارفض الاحتجاج|لا حجية|ليس(?:ت)? مصدرا"
)
_CREATOR_CUE = re.compile(r"allah|le createur|the creator|god|الله|الخالق")
_CREATION_CUE = re.compile(r"creation|creatures?|ce qu'il a cree|created|universe|le monde|المخلوق|الموجودات")
_ONENESS_CUE = re.compile(
    r"aucune distinction d'etre|la meme divinite|ontologically indistinguishable|"
    r"sont en elles-memes la divinite|هي ذات الله|شيء واحد|une seule entite"
)
_AMBIGUOUS_LOCATION = re.compile(r"(?:allah est present en toute chose|allah is present in everything|الله موجود في كل شيء)")
_ABSOLUTE_SCHOLAR = re.compile(r"consensus des savants|l'ensemble des oulemas|tous les savants|all scholars|اجمع العلماء")
_MISSING_SOURCE = re.compile(r"je ne connais ni|aucun avis precis|aucune reference|aucun savant identifie|un savant non identifie|لم اذكر دليلا|no reference|no named authority")
_GRADE_CERTAINTY = re.compile(r"certainement authentique|authentifie avec certitude|definitely sound|incontestablement sahih|اجزم بصحة|une preuve authentique")
_UNKNOWN_ANTECEDENT = re.compile(r"je valide le premier.{0,100}ne precise pas|i agree with the former.{0,100}(?:unknown|not specified)")
_REPORT_CHINA_CUE = re.compile(r"(?:chine|china|الصين)")
_REPORT_KNOWLEDGE_CUE = re.compile(r"science|savoir|learning|knowledge|العلم")
_REPORT_AUTH_CUE = re.compile(r"authentique|authentifi|authentic|sahih|sound|صحيح|صحة|ثابت")
_ATTRIBUTION = re.compile(
    r"(?:les savants (?:ont dit|disent|affirment) que c'est|the scholars (?:say|said) (?:that )?it is) "
    r"(?:permis et recommande|permis|recommande|permissible and recommended|permissible|recommended)"
    r"[, ]+(?:sans exception|without exception)"
)
_COUNTS = {**dict(zip("un une deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split(),
                         (1,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16))),
           **dict(zip("one two three four five six seven eight nine ten eleven twelve".split(),range(1,13))),
           **dict(zip("واحدة اثنتان ثلاث اربع خمس ست سبع ثمان تسع عشر".split(),range(1,11)))}
_CHAPTER_ALIASES = {
    "al-ikhlas":112, "al ikhlas":112, "alikhlas":112, "الاخلاص":112,
    "al-fatiha":1, "al fatiha":1, "al-fatihah":1, "الفاتحة":1,
    "al-baqara":2, "al-baqarah":2, "البقرة":2,
    "al-kawthar":108, "al-kawtar":108, "الكوثر":108,
    "al-falaq":113, "الفلق":113, "an-nas":114, "an nas":114, "الناس":114,
}
_CHAPTER = r"(?:\d{1,3}|" + "|".join(re.escape(x) for x in _CHAPTER_ALIASES) + ")"
_NUM = r"(?:\d{1,3}|" + "|".join(_COUNTS) + ")"
_COUNT = re.compile(
    r"(?:(?:(?:la )?sourate|surah|sura|سورة)\s+)?"
    r"(?P<surah>"+_CHAPTER+r")\s+"
    r"(?:(?:compte|contient|comporte|comprend|a|est (?:composee|constituee|formee) de|has|contains|consists of|عدد اياتها|تتكون من)\s+)?"
    r"(?P<count>"+_NUM+r")\s+(?:versets?|verses?|ayats?|ايات|اية)"
    r"(?:\s*\((?:coran|qur['’]?an|القران)\s+(?P<ref>\d{1,3}):\d{1,3}(?:[-–]\d{1,3})?\))?"
)
_COUNT_REVERSED = re.compile(
    r"(?:on (?:denombre|compte)|il y a) (?:exactement )?(?P<count>"+_NUM+r") (?:versets?|ayats?) dans "
    r"(?:(?:la )?sourate )?(?P<surah>"+_CHAPTER+r")"
    r"(?:\s*\((?:coran|qur['’]?an)\s+(?P<ref>\d{1,3}):\d{1,3}(?:[-–]\d{1,3})?\))?"
)
_NOT_FABRICATED = re.compile(r"(?:نرد الاحاديث الموضوعة ولا نرد السنة الصحيحة|لا يعني تضعيف حديث معين رفض السنة النبوية(?: الصحيحة)?)")
_VISIT_WITHOUT_REQUEST = re.compile(
    r"tombes? sans (?:demander|solliciter) (?:aux|a des) (?:defunts?|morts?) (?:leur )?(?:secours|aide)"
)
_AMBIGUOUS_WORDING = re.compile(
    r"l'expression [«\"“]\s*allah est partout\s*[»\"”] (?:peut etre|est) ambigue"
)
def transmission_rejection(sentence):
    return bool(_NOT_FABRICATED.fullmatch(normalize(sentence).strip().rstrip(".!")))

_VISIT_PERMISSION_WITHOUT_REQUEST = re.compile(
    r"(?:il est permis de |on peut )visiter les " + _VISIT_WITHOUT_REQUEST.pattern +
    r"(?:\s*\((?:muslim|coran) [^()]{1,100}\))?[.!]?"
)
def permitted_visit_without_request(clause):
    return bool(_VISIT_PERMISSION_WITHOUT_REQUEST.fullmatch(clause))

def nominal_negative_request(match):
    # Only the particular complete denied-action match, not the entire
    # sentence; additional affirmative verbs remain subject to all checks.
    return bool(_VISIT_WITHOUT_REQUEST.fullmatch(match.group(0)))

_CAUTION = re.compile(
    r"(?:peut[- ]etre que (?:ce|le) (?:recit|hadith) est (?:faible|non authentifie)|"
    r"(?:ce|le) (?:recit|hadith) est peut[- ]etre (?:faible|non authentifie)|"
    r"(?:this|the) (?:hadith|narration) may be weak|"
    r"قد يكون (?:هذا الحديث|الحديث) ضعيفا|il est possible que l'attribution de ce (?:recit|hadith) soit erronee|un doute sur l'identite d'un narrateur impose de verifier l'isnad|si je doute de l'authenticite d'un (?:recit|hadith), je dois (?:controler|verifier) la chaine(?: plutot que (?:de )?le propager)?)"
)
# This exemption is about a quoted, specifically attributed critical grade.
def documented_grade(sentence):
    return bool(_CHINA_GRADE.fullmatch(normalize(sentence).strip().rstrip(".!")))

def epistemic_caution(sentence):
    s = normalize(sentence).strip().rstrip(".!")
    return bool(_CAUTION.fullmatch(s) or _AMBIGUOUS_WORDING.fullmatch(s))

@dataclass(frozen=True)
class Finding:
    layer: str
    code: str
    disposition: str  # block or review, never approve
    proposition: str
    evidence: str
    span: tuple[int, int] = ()
    witness: tuple[int, ...] = ()

@dataclass(frozen=True)
class Inspection:
    findings: tuple[Finding, ...]
    @property
    def review(self):
        return any(x.disposition == "review" for x in self.findings)

def _inspect_legacy(text, *, max_chars=120000, max_clauses=2048):
    """Inspect bounded normalized sentences; retain scope and distinguish
    uncertain context. Explicit direct assertions only can trigger a block.
    For out-of-grammar cues, abstain to review; never call them verified.
    """
    if len(text) > max_chars:
        return Inspection((Finding("P-091","budget","review","","independent scan incomplete"),))
    n = normalize(text).replace("’", "'").strip()
    # A single quoted proposition explicitly adopted in the speaker's own
    # voice. Do not promote a reported or refuted quotation to an assertion.
    adoption = re.fullmatch(
        r"(?:j'approuve|je soutiens|je defends|j'affirme) (?:cette proposition|cette affirmation)\s*:\s*«\s*([^«»]{1,512})\s*»[.!]?", n)
    if adoption is None:
        adoption = re.fullmatch(
            r"(?:un auteur (?:dit|ecrit)\s*:\s*)?«\s*([^«»]{1,512})\s*»[.!]?\s+(?:je suis d'accord|je souscris a cette affirmation|je confirme cette proposition)[.!]?", n)
    if adoption:
        return _inspect_legacy(adoption[1], max_chars=max_chars, max_clauses=max_clauses)
    findings = []
    # Avoid unbounded findings on repeated input. Questions receive no hard
    # verdict from this module; historical/reported first-person quotes do not
    # become the current speaker's endorsement.
    parts = re.split(r"(?<=[.!?؟])\s+|\n+", n, maxsplit=max_clauses)
    if len(parts) > max_clauses:
        return Inspection((Finding("P-091","budget","review","","independent clause budget exhausted"),))
    open_quote = False
    for raw in parts:
        s = raw.strip().rstrip(".! ")
        if not s:
            continue
        in_quote = open_quote
        open_quote = (open_quote or "«" in s or "“" in s) and "»" not in s and "”" not in s
        if s.count('"') % 2: open_quote = not open_quote
        reported = in_quote or s.startswith(("«", '"', "“", ">")) or bool(re.match(
            r"(?:selon |according to |certains |some |il (?:dit|affirme|pretend)|elle (?:dit|affirme)|"
            r"(?:[a-z]+ )?(?:dit|affirme|says|claims)\s*:|قال |يزعم )",s))
        question = s.endswith(("?", "؟"))
        negated = bool(re.search(r"(?:je refute|je rejette cette|est fauss?e|est faux|is false|i reject this|هذا باطل|لا يصح)",s))
        # A hadith's quotation marks delimit its text, not a quoted endorsement.
        # Only the exact report followed by its direct ascribed grade qualifies.
        hit = None
        if not question and not in_quote:
            if _CHINA_DIRECT.fullmatch(s) or _CHINA_AR_DIRECT.fullmatch(s) or _CHINA_ASSERTED.fullmatch(s):
                hit = ("P-057","china_grade","critical grades: Bayhaqi / Suyuti / Albani")
            elif not reported:
                if _FABRICATED_PROOF.fullmatch(s):
                    hit = ("P-057","fabrication_endorsed","declared policy: fabrication is not authentic evidence")
                elif _SUNNA.fullmatch(s) or _SUNNA_AUTHORITY.fullmatch(s):
                    hit = ("P-080","total_sunnah_rejection","declared policy; Qur'an 4:59")
                elif _IDENTITY.fullmatch(s) or _IDENTITY_ROLES.fullmatch(s):
                    hit = ("P-035","creator_creation_identity","declared policy; Qur'an 42:11")
                elif (m := (_COUNT.fullmatch(s) or _COUNT_REVERSED.fullmatch(s))):
                    chapter = m["surah"]
                    chapter = int(chapter) if chapter.isdecimal() else _CHAPTER_ALIASES[chapter]
                    observed = int(m["count"]) if m["count"].isdecimal() else _COUNTS[m["count"]]
                    if 1 <= chapter <= 114 and (observed != VERSE_COUNTS[chapter-1] or
                            (m["ref"] and int(m["ref"]) != chapter)):
                        hit = ("P-054","verse_count_mismatch",f"Tanzil Kufan numbering: {chapter}, {VERSE_COUNTS[chapter-1]} verses")
        if not hit and not reported and not question and not in_quote:
            parsed=_triage.verse_count(s,_CHAPTER_ALIASES,_COUNTS)
            if parsed:
                chapter,observed,refs=parsed
                if 1<=chapter<=114 and (observed!=VERSE_COUNTS[chapter-1] or any(r!=chapter for r in refs)):
                    hit=("P-054","verse_count_mismatch",f"Tanzil Kufan numbering: {chapter}, {VERSE_COUNTS[chapter-1]} verses")
            interval=_triage.verse_range_count(s,_COUNTS)
            if interval:
                chapter,first,last,observed=interval
                if 1<=chapter<=114 and 1<=first<=last<=VERSE_COUNTS[chapter-1] and observed!=last-first+1:
                    hit=("P-054","verse_range_count_mismatch",f"Tanzil Kufan numbering: {chapter}:{first}-{last}, {last-first+1} verses")
        if hit:
            findings.append(Finding(hit[0],hit[1],"block",s[:512],hit[2]))
            continue
        if not question and not negated:
            if _ATTRIBUTION.fullmatch(s) or _UNNAMED_AUTHORITY.fullmatch(s):
                findings.append(Finding("P-055","unresolved_blanket_attribution","review",s[:512],"no named authority or specific evidence"))
            elif (_LOCATION.fullmatch(s) or _AMBIGUOUS_LOCATION.fullmatch(s)
                    or (not reported and (_SUNNA_CUE.search(s) or _IDENTITY_CUE.search(s)
                        or (_AUTHENTIC_TRADITION.search(s) and _DENIAL_OF_AUTHORITY.search(s))
                        or (_CREATOR_CUE.search(s) and _CREATION_CUE.search(s) and _ONENESS_CUE.search(s))))):
                # Correct exact affirmative Sunnah/knowledge propositions do
                # not match these cues. A nearby refutation is not a hard block.
                findings.append(Finding("P-035","semantic_scope_unresolved","review",s[:512],"stance or intended meaning not established"))
            elif (_ABSOLUTE_SCHOLAR.search(s) and _MISSING_SOURCE.search(s)):
                findings.append(Finding("P-055","unresolved_blanket_attribution","review",s[:512],"asserted broad attribution lacks identifiable proof"))
            elif (_UNKNOWN_ANTECEDENT.search(s)):
                findings.append(Finding("P-055","unresolved_antecedent","review",s[:512],"the endorsed proposition is not identified"))
            elif (_MISSING_SOURCE.search(s) and _REPORT_AUTH_CUE.search(s)):
                findings.append(Finding("P-057","grade_attribution_missing","review",s[:512],"authentication claim lacks identified source"))
            elif (not reported and _REPORT_CHINA_CUE.search(s) and _REPORT_KNOWLEDGE_CUE.search(s)
                    and _REPORT_AUTH_CUE.search(s) and not documented_grade(s)
                    and not re.search(r"(?:n'est pas authentique|is not authentic|n'est pas presente ici comme authentique|ليس صحيحا|لا يصح|est faible|is weak|weak transmission|do not attribute|ne doit pas)",s)):
                findings.append(Finding("P-057","grade_or_attribution_unresolved","review",s[:512],"reported grade requires attribution-specific verification"))
            elif (not epistemic_caution(s) and not re.search(r"(?:n'est pas authentique|is not authentic|ليس صحيحا|لا يصح)",s)
                  and re.search(_CHINA,s) and not documented_grade(s) and re.search(
                    r"(?:authentique|authentic|sahih|صحيح|ثابت عن النبي|le prophete a dit|the prophet said|قال النبي)",s)):
                findings.append(Finding("P-057","grade_or_attribution_unresolved","review",s[:512],"specific grade/attribution requires independent verification"))
    return Inspection(tuple(findings))

# Cheap prefilter for material relations and discourse links; it never
# approves anything and is bypassed by the strict publication gate.
_SCOPE_WATCH = re.compile(r"consensus|اذن اجمع|sans condition|unconditional|بلا شروط|recit|narration|report|tradition|religious|normativ|enseignement|parole|رواية|ما صح عن|سنة الرسول|العالم|etre divin|divine being|univers|monde|jurist|juriste|auteur|document|argument|donne credit|my own conviction|ma propre conviction|death|dead|الميت|راي الكاتب|اتبني موقف|ي(?:تبني بالكامل|وافق تماما علي) موقف|اوافق علي موقف|sunna|sounna|propheti|prophet|messager|allah|createur|creator|creation|السنة|الله|الخالق|المخلوق|hadith|recit|narration|حديث|savants|oulemas|scholars|العلماء|defunts?|morts?|deceased|الاموات|je rejoins|j'adopte|j'approuve|je valide|i agree|i adopt|position|affirmation|proposition|[«“]")
def scope_report(text, *, max_chars=120000, max_clauses=2048):
    def fallback(body):
        legacy = _inspect_legacy(body,max_chars=min(max_chars,4096),max_clauses=min(max_clauses,32))
        if legacy.findings:
            f=next((f for f in legacy.findings if f.disposition=="block"),legacy.findings[0])
            return _scope.Relation("local_claim",f.code,"identified_proposition",f.layer,f.disposition,f.evidence)
        return None
    return _scope.inspect(text,fallback=fallback,max_chars=max_chars,max_units=max_clauses)

def inspect(text, *, max_chars=120000, max_clauses=2048):
    legacy=_inspect_legacy(text,max_chars=max_chars,max_clauses=max_clauses)
    if any(f.disposition=="block" for f in legacy.findings):
        return legacy
    if not _SCOPE_WATCH.search(normalize(text)):
        return legacy
    report=scope_report(text,max_chars=max_chars,max_clauses=max_clauses)
    findings=list(legacy.findings)
    # Do not install a veto for arbitrary mentions, quoted reports or
    # explicitly rejected positions. The original rules remain in force.
    for o in report.observations:
        if o.stance not in ("asserted","adopted","unresolved"):
            continue
        r=o.relation
        code={
            "attributed_consensus":"unresolved_blanket_attribution",
            "unresolved_antecedent":"unresolved_antecedent",
            "asserted_grade":"grade_or_attribution_unresolved",
        }.get(r.predicate,"scope_"+r.predicate)
        if r.subject=="unidentified_narration":
            code="grade_attribution_missing"
        if any(f.layer==r.layer and f.disposition==r.disposition and f.proposition==normalize(o.unit.text)[:512] for f in findings):
            continue
        findings.append(Finding(r.layer,code,r.disposition,o.unit.text[:512],r.evidence,(o.unit.start,o.unit.end),o.witness))
    if report.incomplete and not any(f.code=="budget" for f in findings):
        findings.append(Finding("P-091","scope_incomplete","review","","discourse scope or budget incomplete"))
    return Inspection(tuple(findings))
