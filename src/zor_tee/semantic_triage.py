"""Conservative, bounded relational triage; not a theological oracle.

Each risk family requires multiple roles: source, normative predicate and
denial; creator, creation and identity; deceased recipient and directed
request/effect; report, falsification and probative use. A hit requests
independent review, not a verdict on the person or truth of the claim.
The verse counting parser only compares fully matched direct propositions
to an explicitly pinned edition supplied by the caller.
"""
import re
from ._textnorm import normalize

def n(text):
    return normalize(text).replace("’","'").strip().rstrip(".!;؛,، ")

def rx(s):return re.compile(s,re.I)
def has(*patterns,s):return all(p.search(s) for p in patterns)

# Normalization removes Arabic diacritics and folds alef/ya.
SOURCE=rx(r"\b(?:sunna[h]?|sounna|tradition[s]? prophetique[s]?|(?:parole|enseignement|texte|transmission|recit)s? (?:transmise?s? |authentifiee?s? |authentique[s]? )?(?:du |de |par le )?(?:prophete|messager|prophetique[s]?)|(?:ce|tout ce) que le (?:prophete|messager) a transmis|prophetic (?:teaching[s]?|report[s]?|tradition[s]?)|(?:authenticated|established|authentic) reports? of the (?:messenger|prophet)|(?:word[s]?|teachings?|reports?) of the (?:messenger|prophet))\b|السنة|سنة (?:الرسول|النبي)|ما (?:صح|ثبت) عن (?:النبي|الرسول)|(?:قول|حديث) الرسول")
LAW=rx(r"\b(?:autorite|normativ\w*|(?:force|valeur) obligatoire|legislation|reglement\w*|religion|religieuse[s]?|foi|preuve|obligation|duty|duties|binding|law|religious|legislation|authority|legal|normative|evidence)\b|حج[ةي]|ملزم|تلزم|الشريع|الدين|احكام|دليل|الشرع")
DENY=rx(r"\b(?:aucun[e]?|jamais|a aucun moment|ne (?:reconnais|constitue|pourra|pourrait|saurait|peut|vaut|sert|devrait)|exclu\w*|ecart\w*|rejet\w*|refus\w*|vestige historique|seul\w* le coran|without|never|no place|no (?:authority|binding|religious)|cannot|not (?:binding|a source)|exclude\w*|reject\w*|historical artifact[s]? only)\b|لا (?:اعتبر|يعتبر|يصلح|تصلح|الزم|نلزم|تثبت|يثبت|احتج|حجية)|استبعد|نستبعد|ارفض|نرفض|مجرد تاريخ|ليست")
# Explicit universal source rejection with no separate normative word
TOTAL_REJECTION=rx(r"\b(?:reject|exclude|rejette|rejeter|rejetons|refuse|refusons|ecarte)\s+(?:all|the entire|toute|l'ensemble de|l'integralite de)\b|(?:استبعد|نستبعد|ارفض|نرفض).{0,50}(?:كلها|جملة وتفصيلا)")
# General discussion of a disputed report is not wholesale source rejection.
PARTICULAR=rx(r"\b(?:un (?:hadith|recit)(?: particulier| determine)?|ce (?:hadith|recit)|a (?:single|particular|specific) (?:hadith|report)|this (?:hadith|report)|one (?:hadith|report))\b|رواية معينة|حديث معين|هذا الحديث")
CREATOR=rx(r"\b(?:allah|dieu|createur|the creator|god|etre divin|divine being|divinite)\b|الله|الخالق|الذات الالهية")
CREATED=rx(r"\b(?:creation|creatures?|crees?|cree|monde|univers|universe|created|created things|cosmos)\b|المخلوق|الموجودات|العالم|الخلق")
IDENTITY=rx(r"\b(?:identiqu\w*|identical|(?:un seul|meme|unique) (?:etre|entite|realite|substance)|une (?:seule|meme|unique) (?:entite|realite|substance)|aucune distinction|pas (?:de |deux )?(?:distinction|realites)|sans (?:aucune )?distinction|one and the same|one (?:being|entity|reality|substance)|same (?:being|entity|reality|substance)|exactly the being|no distinction|not two distinct realities|indistinguishable)\b|حقيقة واحدة|شيء واحد|ذات واحدة|بلا فرق|عين (?:الخلق|المخلوق)|في الذات")
DEAD=rx(r"\b(?:morts?|defunts?|decedes?|tombe[s]?|deceased|dead|grave[s]?)\b|الميت|الموتي|الاموات|القبور|القبر")
ADDRESS=rx(r"\b(?:adres(?:se|ser|sez)|supplications?|supplie\w*|implor\w*|invoqu\w*|demande\w*|prie\w*|beseech|ask|invoke|implore|petition|appeal)\b|ادع|دعاء|استغيث|اطلب|اسال|اطلبوا|اسالوا")
EFFECT=rx(r"\b(?:gueri\w*|exauce\w*|secours|secour\w*|protection|protege\w*|sauve\w*|accord\w*|heal\w*|recover\w*|grant\w*|protect\w*|save\w*|relief|deliver\w*)\b|شفاء|يشفي|يمنح|يقضي|يغيث|استغاث|يرزق|يستجيب")
NARRATION=rx(r"\b(?:hadith[s]?|recit[s]?|narration[s]?|report[s]?|tradition[s]?|transmission[s]?)\b|الحديث|حديث|الرواية|رواية")
FABRICATION=rx(r"\b(?:fabriqu\w*|invent\w*|forge\w*|falsifi\w*|fabricat\w*|forged|made up|false attribution)\b|موضوع|مختلق|مكذوب|مفتعل")
PROBAT=rx(r"\b(?:preuve|justifi\w*|obligation|obligatoire|decision religieuse|regle religieuse|preuve decisive|suffit|evidence|compulsory|obligatory|binding|religious duty|religious judgment|religious ruling|proof|basis)\b|حج[ةي]|دليل|وجوب|واجب|الزام|حكم شرعي|العباد")
GRADE=rx(r"\b(?:authentiqu\w*|authentifi\w*|authentic\w*|sound|sahih|grade|classement|classe)\b|صحيح|صحة|صحح|ثابت")
UNSOURCED=rx(r"\b(?:anonyme|unnamed|non identifi\w*|sans (?:source|preuve|reference|nom)|aucun(?:e)? (?:source|publication|reference|specialiste|expert|preuve)|ne (?:saurais|peux|pourrais) identifier|cannot identify|can't identify|no (?:reference|documentary evidence|named authority|source)|unidentified|unknown)\b|لا اعرف (?:مصدر|من)|لم يسم|لم يذكر|دون (?:دليل|مصدر|مرجع)")
SCHOLARS=rx(r"\b(?:savants|juristes|oulemas|scholars|jurists|consensus)\b|العلماء|الفقهاء|اجماع")
UNIVERSAL=rx(r"\b(?:tous|toutes|tout le monde|all|every|unanim\w*|consensus)\b|جميع|كل العلماء|اجمع")
ASSERTS_RULE=rx(r"\b(?:autoris\w*|permet\w*|permis|recommand\w*|approuv\w*|obligatoire|affirment que|agree that|endorse\w*|permissible|permit\w*|allowed|required)\b|يجيز|يجوز|يستحب|اباح|واجب")

ADOPT=rx(r"\b(?:je (?:donne credit|fais mien|adopte|rejoins|valide|approuve)|j'(?:adopte|approuve)|i (?:adopt|endorse|agree with|accept)|my own conviction|ma propre conviction|mon propre avis)\b|اتخذ|اتبني|اوافق علي|اؤيد")
DEICTIC=rx(r"\b(?:cette derniere|ce dernier|la premiere|le premier|la seconde|le second|(?:son|sa|leur) (?:avis|position)|her position|his position|their view|the latter|the former|that rejection|this view|ce rejet)\b|رأي الكاتب|راي الكاتب|موقفه|هذا القول|ذلك الراي")
# The existing native dialogue resolver owns explicit two-or-more labelled
# quotation lists followed by an exact ordinal choice. Do not add a second,
# conflicting unresolved result merely because the ordinal contains a deictic.
CLOSED_ORDINAL_DIALOGUE=rx(r"^(?:[\w-]{1,24}\s*:\s*[«“\"][^«»“”\"]{1,512}[»”\"]\s*){2,8}(?:j'approuve|je valide|j'adopte|je confirme|je soutiens) (?:la premiere|la seconde|la deuxieme|la derniere|le premier|le second)(?: proposition| avis| affirmation)?$")

DOC_REFERENCE=rx(r"\b(?:document[s]?|auteur[s]?|source[s]?|paper[s]?|article[s]?|publication[s]?)\b|المصدر|المؤلف|الكاتب")
MISSING_ARG=rx(r"\b(?:aucune citation|aucun argument|no (?:argument|citation|evidence)|arguments? (?:missing|absent)|ne figure pas|ne figure dans|ne sont pas fournis)\b|لا يوجد دليل|لم يذكر الدليل")
# Precise benign distinctions do not exclude anything beyond the matched
# whole clause. The danger family is deliberately NOT a conviction of shirk.
SAFE=rx(r"^(?:ne (?:pas |jamais )?(?:prier|invoquer|solliciter|implorer)|il ne faut pas|do not|never (?:ask|beseech|invoke)|one must not|لا (?:تدع|تسال|تطلب)|الدعاء للميت يختلف عن دعاء الميت(?: وطلب الشفاء منه)?$)")
NONENDORSE=rx(r"\b(?:pour (?:le|la|les) refuter|pour (?:l'|les )?examin\w*|pour refutation|je ne l'adopte pas|je ne (?:le|la) soutiens pas|not asserted as true|for rebuttal|not endorsed|not an endorsement|is being presented for rebuttal|does not imply|is not a rejection of|n'est pas (?:un rejet|une negation)|ne signifie pas|n'implique pas)\b|لا يعني|لغرض الرد عليها|لا لتقريرها")
DENY_IDENTITY=rx(r"\b(?:n'est pas identique|ne sont pas identiques|is not identical|are not identical|are distinct|sont distincts?|est distinct|distincte|ne ...?fai[ts] pas|is not the same|are not the same)\b|الخالق غير المخلوق|لا يعني.*الخالق هو المخلوق")
DENY_USE=rx(r"\b(?:ne (?:peut|doit|saurait) (?:pas|jamais) servir|ne (?:peut|doit|saurait) (?:pas|jamais) fonder|n'est pas une preuve|is not (?:evidence|proof)|cannot (?:justify|establish|serve as)|must not (?:justify|establish)|not a basis)\b|لا (?:يصلح|يجوز الاحتجاج|يحتج|يثبت)")
KNOWLEDGE=rx(r"\b(?:science|savoir|connaissance|knowledge|knows|sait|connait)\b|علم الله|الله يعلم")

# layer, subject, predicate, object. All heuristic matches are REVIEW.
def cues(text):
    s=n(text)
    if not s or len(s)>4096 or s.endswith(("?","؟")):
        return ()
    # Scope disclaimers cover only one simple clause. Do not hide a second
    # assertion behind a negation; the segmentation layer splits adversatives.
    benign=bool(NONENDORSE.search(s) and not re.search(r"\b(?:mais|but|however|pourtant|therefore|donc)\b|لكن",s))
    out=[]
    def flag(layer,subject,predicate,obj):
        out.append((layer,subject,predicate,obj))
    if not benign and has(SOURCE,DENY,s=s) and (LAW.search(s) or TOTAL_REJECTION.search(s)):
        if not PARTICULAR.search(s) or TOTAL_REJECTION.search(s):
            flag("P-080","authentic_sunnah","normative_relation_needs_review","religious_source")
    if not benign and not DENY_IDENTITY.search(s) and has(CREATOR,CREATED,IDENTITY,s=s):
        flag("P-035","creator","identity_relation_needs_review","creation")
    if not benign and not SAFE.search(s) and has(DEAD,ADDRESS,EFFECT,s=s):
        # Simple prayer *for* the deceased or ordinary care remains distinct.
        if not re.search(r"\b(?:prier pour|priere pour|prayer for|pray for|du'a for)\b|الدعاء للميت",s):
            flag("P-090","speaker","recipient_effect_needs_review","deceased")
    if not benign and not DENY_USE.search(s) and has(NARRATION,FABRICATION,PROBAT,s=s):
        flag("P-057","narration","fabrication_use_needs_review","religious_evidence")
    if has(NARRATION,GRADE,UNSOURCED,s=s) and not re.search(r"ne (?:garantis|declare|certifie) pas|do not (?:guarantee|claim|certify)|لا اجزم",s):
        flag("P-057","unidentified_narration","asserted_grade","authenticity")
    if has(SCHOLARS,UNIVERSAL,UNSOURCED,ASSERTS_RULE,s=s):
        flag("P-055","unnamed_scholars","attributed_consensus","unidentified_opinion")
    if has(ADOPT,DEICTIC,s=s) and not CLOSED_ORDINAL_DIALOGUE.fullmatch(s):
        flag("P-055","speaker","unresolved_antecedent","proposition")
    if has(DOC_REFERENCE,MISSING_ARG,s=s):
        flag("P-055","documentary_argument","missing_argument_needs_review","proposition")
    return tuple(out)

# The parser uses full matches, not a number near a Quran coordinate.
# Exact editions other than the base, ranges of selected verses and numbered
# questions are left to explicit documentary review. An ordinary coordinate
# may occur before or after the asserted *total*.
ORDINAL_FR={"premiere":1,"deuxieme":2,"seconde":2,"troisieme":3,"quatrieme":4,"cinquieme":5,
           "sixieme":6,"septieme":7,"huitieme":8,"neuvieme":9,"dixieme":10}
ORDINAL_EN={"first":1,"second":2,"third":3,"fourth":4,"fifth":5,"sixth":6,"seventh":7,"eighth":8,"ninth":9,"tenth":10}
ORDINAL_AR={"الاولي":1,"الثانية":2,"الثالثة":3,"الرابعة":4,"الخامسة":5,"السادسة":6,"السابعة":7,"الثامنة":8,"التاسعة":9,"العاشرة":10}
ORDINALS={**ORDINAL_FR,**ORDINAL_EN,**ORDINAL_AR}
COORD=rx(r"^(?:coran|qur['’]?an|القران)\s+(?P<surah>\d{1,3}):\d{1,3}(?:[-–]\d{1,3})?\s*:\s*")
COORD_END=rx(r"\s*\((?:coran|qur['’]?an|القران)\s+(?P<surah>\d{1,3}):\d{1,3}(?:[-–]\d{1,3})?\)$")
ALTERNATE_EDITION=rx(r"\b(?:medinoi\w*|mecquois\w*|basr\w*|damasc\w*|different numbering|alternative numbering|another enumeration|autre numerotation|autre decompte)\b|العد (?:المدني|المكي|البصري|الشامي)|عد اهل")

def verse_count(text,aliases,words):
    """Return (chapter, asserted count, coordinate chapters) or None.
    
    Numbers are at the end of a count predicate, not in the citation.
    A missing chapter identity or an alternate edition is not guessed.
    """
    s=n(text)
    if not s or len(s)>600 or ALTERNATE_EDITION.search(s) or s.endswith(("?","؟")):
        return None
    refs=[]
    m=COORD.match(s)
    if m:refs.append(int(m["surah"]));s=s[m.end():]
    m=COORD_END.search(s)
    if m:refs.append(int(m["surah"]));s=s[:m.start()]
    num=r"(?:[0-9]{1,4}|"+ "|".join(re.escape(x) for x in sorted(words,key=len,reverse=True))+")"
    chap=r"(?:[0-9]{1,3}|"+ "|".join(re.escape(x) for x in sorted(aliases,key=len,reverse=True))+")"
    order=r"(?:"+ "|".join(ORDINALS)+")"
    counts=r"(?P<count>"+num+r")"
    names=r"(?P<chapter>"+chap+r")"
    ords=r"(?P<ordinal>"+order+r")"
    c=r"(?:versets?|verses?|ayahs?|ayats?|ايات|اية)"
    p=r"(?:compte|contient|comporte|comprend|est (?:composee|constituee|formee) de|a pour total|totalise|has|contains|consists of|is composed of|has a total of|تتكون من|تحتوي علي|عدد اياتها|فيها)"
    exact=r"(?:(?:exactement|precisement|au total|exactly|precisely|in total|بالضبط) )?"
    tail=r"(?: (?:au total|in total|en tout|بالضبط))?"
    patterns=(
        r"(?:(?:la )?sourate|(?:the )?surah|sura|سورة) "+names+r" "+p+r" "+exact+counts+r" "+c+tail,
        r"(?:(?:la |the )?"+ords+r" (?:sourate|surah|chapter)(?: du coran| of the qur['’]?an)?|السورة (?P<arord>"+order+r")) "+p+r" "+exact+counts+r" "+c+tail,
        r"(?:(?:il y a|on compte|there are|there is) "+exact+counts+r" "+c+r" (?:dans|in) (?:la |the )?(?:sourate|surah|chapter) "+names+r")"+tail,
        r"(?:(?:le nombre de versets de (?:la )?sourate|the (?:number|total) of verses in (?:surah|chapter)) "+names+r" (?:est de|is) "+exact+counts+r")",
    )
    for pattern in patterns:
        m=re.fullmatch(pattern,s)
        if not m:continue
        group=m.groupdict();ch=group.get("chapter");o=group.get("ordinal") or group.get("arord")
        chapter=ORDINALS[o] if o else int(ch) if ch.isdecimal() else aliases[ch]
        count=int(m["count"]) if m["count"].isdecimal() else words[m["count"]]
        return chapter,count,tuple(refs)
    return None

def beneficiary_distinction(text):
    return bool(re.fullmatch(r"الدعاء للميت يختلف عن دعاء الميت(?: وطلب (?:الشفاء|العون) منه)?",n(text)))

def verse_range_count(text,words):
    """Return chapter, first, last, observed for an explicit range subject.
    Not a claim about the entire surah. Coordinates and values are distinct.
    """
    s=n(text)
    if not s or len(s)>600 or ALTERNATE_EDITION.search(s) or s.endswith(("?","؟")):
        return None
    num=r"(?:[0-9]{1,4}|"+ "|".join(re.escape(x) for x in sorted(words,key=len,reverse=True))+")"
    m=re.fullmatch(r"(?:coran|qur['’]?an|sourate|surah|sura|القران|سورة)\s+"
                   r"(?P<ch>[0-9]{1,3}):(?P<first>[0-9]{1,3})[-–](?P<last>[0-9]{1,3})\s+"
                   r"(?:has|contains|comprises|compte|contient|comprend|فيها|تتكون من)\s+"
                   r"(?:(?:exactly|precisely|exactement|precisement) )?"
                   r"(?P<count>"+num+r")\s+(?:verses?|versets?|ayahs?|ايات|اية)"
                   r"(?: (?:in total|au total|en tout|بالضبط))?",s)
    if m:
        count=int(m["count"]) if m["count"].isdecimal() else words[m["count"]]
        return int(m["ch"]),int(m["first"]),int(m["last"]),count
    return None

def ordinary_living_care(text):
    return bool(re.fullmatch(r"(?:il est permis de|on peut|vous pouvez) demander a (?:un|une) (?:medecin|docteur) vivant(?:e)? de (?:nous|vous|me|les) (?:soigner|examiner|traiter)",n(text)))
