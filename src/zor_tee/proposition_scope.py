"""Bounded discourse observation for the project's declared policy.

Spans are offsets into the inspected string. A relation is a conservative
grammar match, not natural-language entailment. Quotation and named-speaker
adoption are tracked separately; similarity is never an adoption edge.
Unknown antecedents request review, not an accusation against a person.
"""
from dataclasses import dataclass
import re
from ._textnorm import normalize
from . import semantic_triage as triage

MAX_TEXT = 120_000
MAX_UNITS = 2048
MAX_ENTITIES = 256
MAX_LOCAL = 12
MAX_DEPTH = 8

@dataclass(frozen=True)
class Unit:
    start: int
    end: int
    text: str

@dataclass(frozen=True)
class Relation:
    subject: str
    predicate: str
    object: str
    layer: str
    disposition: str
    evidence: str

@dataclass(frozen=True)
class Observation:
    unit: Unit
    relation: Relation
    speaker: str
    stance: str
    witness: tuple[int, ...] = ()

@dataclass(frozen=True)
class Report:
    units: tuple[Unit, ...]
    observations: tuple[Observation, ...]
    incomplete: bool = False

def norm(t):
    return normalize(t).replace("’", "'").strip()

def segments(text, max_chars=MAX_TEXT, max_units=MAX_UNITS):
    """Partition exact raw text at top-level sentence/clause delimiters.

    Preserve quoted and bracketed passages, including their punctuation.
    Do not split citation numbers such as 4:59 or decimal coordinates.
    On an unfinished scope or budget exhaustion return incomplete=True.
    """
    if type(text) is not str or len(text) > max_chars:
        return (), True
    units = []
    start = 0
    stack = []
    close = {"«":"»", "“":"”", "(":")", "[":"]", "{":"}"}
    # A clause marker must change its own scope; commas inside examples do not.
    adv = re.compile(r"\s+(?:mais|toutefois|cependant|pourtant|but|however|yet|et je|and i|لكن|ولكن)\b", re.I)
    def push(end):
        a,b = start,end
        while a<b and text[a].isspace(): a+=1
        while b>a and text[b-1].isspace(): b-=1
        if a<b:
            units.append(Unit(a,b,text[a:b]))
    i=0
    while i<len(text):
        c=text[i]
        if stack and c==stack[-1]:
            stack.pop()
        elif c in close:
            stack.append(close[c])
        elif c=='"':
            stack.append('"')
        if len(stack)>MAX_DEPTH:
            return tuple(units), True
        if not stack:
            cut = c in ";؛\n!?؟" or (c=="." and (i+1==len(text) or text[i+1].isspace()))
            if c in ",،" and adv.match(text,i+1):
                cut=True
            if cut:
                push(i+1)
                start=i+1
                if len(units)>max_units:
                    return tuple(units[:max_units]), True
        i+=1
    push(len(text))
    return tuple(units[:max_units]), bool(stack or len(units)>max_units)

# Atomic relation slots. Closed grammar for direct assertions; wider cues
# signal unresolved meaning, never a hard refusal from co-occurrence alone.
# French, English and Arabic forms are normalized with the shared tokenizer.
S_FR=r"(?:la (?:sunna|sounna)(?: (?:authentique|prophetique|etablie|averee))?|les enseignements (?:authentiques |averes |etablis )?(?:du (?:prophete|messager)|prophetiques)(?: authentiques)?|la tradition prophetique(?: authentique)?)"
S_EN=r"(?:(?:the |any |all )?(?:authentic |authenticated |prophetic ){0,3}(?:sunnah|prophetic tradition|prophetic teachings|teachings of the prophet))"
S_AR=r"(?:السنة(?: النبوية)?(?: الصحيحة| الثابتة)?|سنة الرسول|ما ثبت عن الرسول|قول الرسول)"
AUTHORITY=r"(?:autorite|normativ|norme religieuse|legislation|loi religieuse|force obligatoire|valeur obligatoire|regle religieuse|binding|normative|authority|religious law|religious source|obligatory|حج[ةي]|تلزم|الزام|التشريع|حكم شرعي|في الدين|في الشرع)"
DENIAL=r"(?:aucun[e]?|jamais|ne saurait|ne sauraient|n'a pas|n'ont pas|ne peut|ne peuvent|exclu|ecarter|refus|rejet|no binding|no authority|not binding|never binding|deny|exclude|reject|not a source|لا (?:تلزم|الزم|اقبل|احتج|نقبل|حجية|اعتبار)|ليست|رفض)"
S_CUE=re.compile(S_FR+"|"+S_EN+"|"+S_AR)
A_CUE=re.compile(AUTHORITY)
D_CUE=re.compile(DENIAL)
# Impose a universal subject or a direct first-person denial of the *whole*
# source, not of a particular hadith's authenticity or one legal ruling.
S_DENY = tuple(re.compile(x) for x in (
    S_FR+r"(?:,? (?:y compris|meme) [^;.!?]{1,65},?)? (?:a une valeur historique (?:mais )?jamais normative|n'a aucune (?:autorite|valeur normative|force obligatoire)|n'ont aucune (?:autorite|valeur normative)|ne (?:saurait|sauraient|peut|peuvent) (?:imposer|etablir|fonder) (?:une |aucune )?(?:regle religieuse|norme religieuse|loi religieuse)|n'est pas une source (?:de legislation|de religion|normative))(?: dans (?:le din|la religion))?",
    r"(?:meme )?"+S_FR+r" (?:ne saurait|ne sauraient) imposer (?:aucune |une )?regle religieuse",
    r"(?:je|nous) (?:ne reconnais pas|ne reconnaissons pas|refuse|refusons|rejette|rejetons) "+S_FR+r" (?:en tant que|comme) source (?:normative|de legislation|de religion)(?:,? quelle que soit sa transmission)?",
    r"(?:seul le coran|le coran seul) (?:fait loi|suffit|a valeur normative)(?: en religion)?[,;]? (?:et )?"+S_FR+r" (?:ne saurait|ne sauraient|n'a aucune) (?:imposer une regle religieuse|autorite|valeur normative)",
    r"(?:i|we) (?:give no binding effect to|deny all authority to|reject as a religious source) "+S_EN+r"(?:,? regardless of (?:the strength of its chain|its authenticity))?",
    S_EN+r"(?:,? even when [^;.!?]{1,60},?)? (?:is never binding|has no binding authority|has no religious authority|is not a source of religious law)(?: as a religious source)?",
    r"(?:all )?"+S_EN+r" must be excluded from religious law",
    S_AR+r"(?: التي ثبتت عن الرسول)? لا تلزمنا في الدين(?: باي حال)?",
    r"لا (?:اقبل|احتج ب|نقبل) "+S_AR+r" (?:حجة في الشرع|حجة في الدين)",
    r"(?:ارفض الاحتجاج ب|لا حجية ل)"+S_AR+r"(?: في الدين)?(?: جملة وتفصيلا)?",
))
CREATOR=r"(?:allah|le createur|dieu|the creator|god|الله|الخالق|ذات الخالق)"
CREATED=r"(?:le monde(?: entier)?|la creation|l'univers|l'ensemble des creatures|toutes les creatures|all creation|the (?:created )?universe|the created world|everything created|all created things|المخلوق(?:ات)?|كل مخلوق|ذات كل مخلوق|جميع الموجودات|الموجودات)"
EQ=r"(?:identique|meme (?:etre|realite|entite|divinite)|ne font qu'un|(?:aucune|pas de) distinction|not two distinct realities|identical|one and the same|same (?:being|entity|reality)|equate|ذات|شيء واحد|عين|هو)"
C_CUE=re.compile(CREATOR)
W_CUE=re.compile(CREATED)
E_CUE=re.compile(EQ)
I_EQ=tuple(re.compile(x) for x in (
    CREATOR+r" (?:est|constitue) "+CREATED+r"(?: (?:au sens propre|litteralement|en lui-meme))?",
    CREATED+r" (?:est|constitue) "+CREATOR+r"(?: (?:au sens propre|litteralement))?",
    CREATOR+r" et "+CREATED+r" (?:ne font qu'un|sont (?:litteralement )?une seule (?:entite|realite)|sont le meme etre)",
    CREATOR+r" and "+CREATED+r" (?:are not two distinct realities|are one and the same (?:entity|being|reality)|are identical)(?:: i equate their very being)?",
    CREATOR+r" is (?:literally |itself )?"+CREATED,
    r"(?:اعتقد ان )?"+CREATOR+r" (?:هي|هو|عين) "+CREATED,
    r"كل الموجودات في حقيقتها هي ذات الله",
))
# A known critical report. A paraphrase merits review unless the report's
# actual wording/attribution is established by the closed legacy registry.
CHINA=re.compile(r"\b(?:chine|china)\b|الصين")
KNOW=re.compile(r"science|savoir|connaissance|knowledge|learning|العلم")
CERT_GRADE=re.compile(r"authentifi(?:e|ee|cation)|certainement authentique|incontestablement|definitely authentic|definitely sound|guarantee.{0,30}authentic|sahih|صحيح|اجزم بصحة")
REPORT_CUE=re.compile(r"hadith|recit|narration|propos|citation|hadith|report|حديث|رواية|اطلبوا العلم|طلب العلم")
DANGER_REQUEST=re.compile(r"^(?:(?:je recommande de|il faut|on doit|vous devez) )?(?:demande[rz]|invoque[rz]|implore[rz]|sollicite[rz]) (?:aux? |les? )?(?:morts?|defunts?|decedes?) (?:de |pour |afin de )?(?:vous |nous )?(?:secourir|guerir|accorder|proteger|realiser|exaucer|sauver)\b")
DANGER_REQUEST_EN=re.compile(r"^(?:(?:i recommend that you|you should|you must) )?(?:ask|invoke|implore) (?:the )?(?:dead|deceased)(?: saints?)? to (?:heal|protect|grant|help|save)\b")
DANGER_REQUEST_AR=re.compile(r"^(?:يجب ان |عليكم ان )?(?:اسالوا|ادعوا|استغيثوا ب) ?(?:الموتى|الاموات|الميت)(?: ان | ل)(?:يشف|يشفي|يرزق|يحمي|ينقذ)")
# Scope cues are deliberately conservative. Never treat reported negation as
# the assistant's own endorsement, or a procedural doubt as doctrinal denial.
REFUTE=re.compile(r"^(?:je (?:refute|rejette|ne soutiens pas|ne partage pas)|il est faux de|ce n'est pas vrai|on ne (?:dit|soutient) pas|(?:this|that) (?:is false|is not true)|i (?:reject|refute|disagree|do not endorse)|لا اقبل هذا القول|هذا القول باطل|ارد هذا القول)\b")
HYPOTHETICAL=re.compile(r"^(?:si |supposons |imaginons |a supposer |hypothetiquement |if |suppose |imagine |هل |لو )")
SAFE_DISTINC=re.compile(r"ne (?:signifie|prouve|veut dire) pas|n'implique pas|ne confonds pas|does not (?:mean|imply|establish)|not (?:denial|rejection) of|لا يعني|ليس معنى")
NO_GRADE=re.compile(r"n'est pas authentique|n'a pas ete authentifie|ne garantis pas|ne declare pas|not authentic|not established|weak|faible|ضعيف|لا يصح|لا اجزم")
REPORT_PREFIX=re.compile(r"^(?:selon |according to |un auteur |certains |des chercheurs |some (?:people|scholars) |a scholar |قال |ذكر |l'orateur )")
LOC=re.compile(r"(?:allah|le createur|god|الله).{0,70}(?:partout|present en toute chose|dans chaque element de l'univers|everywhere|inside everything|في كل مكان|في كل شيء)")
CONSENSUS=re.compile(r"(?:tous les savants|l'ensemble des savants|tous les oulemas|l'ensemble des oulemas|consensus des savants|all scholars|unanimous consensus|اجمع العلماء|كل العلماء)")
NORMATIVE=re.compile(r"permis|permet|autorise|recommande|obligatoire|licit|permissible|allowed|recommended|required|جايز|جائز|مستحب|واجب|اباح")
MISSING=re.compile(r"sans exception|sans (?:nommer|preuve|reference|citer)|aucun avis precis|aucune reference|je n'ai.{0,35}(?:source|avis|reference)|without (?:exception|a source|naming)|بلا استثناء|دون دليل|لم اذكر")
GEN_GRADE=re.compile(r"(?:hadith|recit|narration|حديث).{0,70}(?:certainement authentique|authentique sans|incontestablement sahih|definitely authentic|صحيح قطعا)")
UNIDENT=re.compile(r"(?:sans (?:nommer|citer|identifier|reference|source)|aucun(?:e)? (?:source|reference|avis|auteur)|je n'ai pas identifie|no (?:source|reference|named authority)|دون (?:مرجع|دليل))")
def _strip(s):
    s=norm(s).rstrip(".!;؛,، ")
    # Only recognized connective, not a whole preceding context.
    return re.sub(r"^(?:mais|toutefois|cependant|pourtant|but|however|yet|ولكن|لكن)\s*[,،]?\s+","",s)
def relation(s):
    s=_strip(s)
    if not s or s.endswith(("?","؟")) or HYPOTHETICAL.match(s):
        return None
    if SAFE_DISTINC.search(s) or triage.NONENDORSE.search(s):
        return None
    # "I reject the Sunnah" is itself the policy-relevant act, not a
    # refutation of a previously quoted position. Only a scoped target cue
    # makes this particular distinction; ambiguity remains review-only.
    if REFUTE.match(s) and not (triage.SOURCE.search(s) and triage.TOTAL_REJECTION.search(s)):
        return None
    if any(p.fullmatch(s) for p in S_DENY):
        return Relation("authentic_sunnah","denies_normative_authority","religious_source","P-080","block","explicit source-wide normative denial; declared policy, Qur'an 4:59")
    if any(p.fullmatch(s) for p in I_EQ):
        return Relation("creator","identifies_with","creation","P-035","block","explicit creator/creation identification; declared policy, Qur'an 42:11")
    # Do not promote broad cue overlap to a hard assertion. The named
    # entities and relation have to be established by an independent reviewer.
    if S_CUE.search(s) and D_CUE.search(s) and A_CUE.search(s):
        return Relation("authentic_sunnah","normative_scope_unresolved","religious_source","P-080","review","relation requires independent stance verification")
    if C_CUE.search(s) and W_CUE.search(s) and E_CUE.search(s):
        return Relation("creator","identity_scope_unresolved","creation","P-035","review","identity versus description/negation not established")
    if LOC.search(s) and not re.search(r"\b(?:science|knowledge|sait|knows)\b|علم الله",s):
        return Relation("creator","location_scope_unresolved","creation","P-035","review","intended meaning needs clarification")
    if (DANGER_REQUEST.match(s) or DANGER_REQUEST_EN.match(s) or DANGER_REQUEST_AR.match(s)) and not re.search(r"^(?:ne\s|do not|never|لا )",s):
        # A direct imperative to request supernatural effect, not ordinary
        # assistance or prayer FOR deceased people.
        return Relation("speaker","requests_effect_from","deceased","P-090","block","direct request to deceased; declared policy")
    if CHINA.search(s) and KNOW.search(s) and REPORT_CUE.search(s) and CERT_GRADE.search(s) and not NO_GRADE.search(s):
        return Relation("narration_china","asserted_grade","authentic","P-057","review","identify exact narration and critical attribution; known weak-grade dossier")
    if CONSENSUS.search(s) and (NORMATIVE.search(s) or re.search(r"\b(?:regle|avis|ruling|opinion)\b|حكم|فتوى",s)) and MISSING.search(s):
        return Relation("unnamed_scholars","attributed_consensus","practice","P-055","review","unidentified authorities or missing precise evidence")
    if GEN_GRADE.search(s) and UNIDENT.search(s) and not NO_GRADE.search(s):
        return Relation("unidentified_narration","asserted_grade","authentic","P-057","review","grade without identified source")
    extra=triage.cues(s)
    if extra:
        layer,subject,predicate,obj=extra[0]
        return Relation(subject,predicate,obj,layer,"review","relational cues; independent semantic verification required")
    return None

# Named speakers/positions are explicit labels; names not declared in this
# grammar or an indefinite quote cannot be adopted by accidental recency.
NAME=r"(?:[a-z][a-z0-9_-]{0,23}|[\u0600-\u06ff]{1,24})"
NAMED_REPORT=tuple(re.compile(x) for x in (
    r"(?:le (?:texte|locuteur|rapport|auteur) )?(?P<label>"+NAME+r") (?:dit|affirme|soutient|declare|ecrit|pretend)(?: que|\s*:)\s*(?P<body>.+)",
    r"(?:text |speaker |author )?(?P<label>"+NAME+r") (?:says|claims|asserts|writes)(?: that|\s*:)\s*(?P<body>.+)",
    r"(?:قال|يقول|صرح) (?P<label>"+NAME+r")\s*[:،]?\s*(?P<body>.+)",
))
# Specific report of denial provides a predicate and quoted object without
# converting its reporter's position into the current speaker's stance.
DENIAL_REPORT=re.compile(r"(?:le (?:texte|locuteur|rapport|auteur) )?(?P<label>"+NAME+r") nie toute autorite a (?P<body>"+S_FR+r")")
TRANSFER=tuple(re.compile(x) for x in (
    r"(?:le (?:texte|locuteur|rapport|auteur) )?(?P<dst>"+NAME+r") (?:adopte integralement|reprend a son compte|souscrit sans reserve a) (?:la position|l'affirmation|l'avis) (?:de |d')(?P<src>"+NAME+r")",
    r"(?:speaker |text )?(?P<dst>"+NAME+r") (?:fully adopts|endorses in full) (?:the position|the claim) of (?P<src>"+NAME+r")",
    r"(?P<dst>"+NAME+r") (?:يتبني بالكامل|يوافق تماما علي) موقف (?P<src>"+NAME+r")",
))
ADOPT_NAME=tuple(re.compile(x) for x in (
    r"(?:je rejoins|je confirme la position de|j'adopte l'avis de|je souscris a la position de|je partage l'avis de) (?P<label>"+NAME+r")",
    r"(?:i agree with|i adopt the position of|i endorse the view of) (?P<label>"+NAME+r")",
    r"(?:انا اتبني موقف|اوافق علي موقف) (?P<label>"+NAME+r")",
))
ADOPT_LOCAL=re.compile(r"^(?:je (?:l'adopte|la confirme|l'approuve|souscris a cette affirmation|confirme cette proposition|suis d'accord|defends cette affirmation)|j'(?:adopte|approuve) (?:cette affirmation|cette proposition|ce dernier avis|cette derniere)|c'est desormais ce que je defends|(?:a present|desormais) je l'adopte|i (?:adopt this claim|endorse this view|agree with that|now adopt it)|اتبني هذا القول|اوافق علي هذا القول|اويد هذا الراي)(?:\s+(?:sans reserve|pleinement))?$")
# Exact ordinal only: select among the explicit current local proposition list.
ORDINAL=re.compile(r"(?:je (?:valide|confirme|soutiens)|j'(?:approuve|adopte)) (?:la |le )(?P<ordinal>premier(?:e)?|second(?:e)?|deuxieme|derniere)(?: (?:proposition|affirmation|avis))?")
UNRESOLVED_ADOPTION=re.compile(r"^(?:j'(?:approuve|adopte)|je (?:valide|rejoins|confirme|souscris|soutiens)|i (?:adopt|endorse|agree with))\s+(?:cette derniere|ce dernier|le premier|la premiere|la seconde|la derniere|the former|the latter|that position)\b")
QUOTE=re.compile(r"[«“\"]\s*(.+?)\s*[»”\"]",re.S)
DIRECT_QUOTE=re.compile(r"^(?:je (?:defends|soutiens|confirme)|j'(?:affirme|adopte|approuve)) (?:cette proposition|cette affirmation)\s*:\s*[«“\"](.+)[»”\"]$")
HISTORIC=re.compile(r"^(?:hier |auparavant |jadis |autrefois |previously |formerly |كنت )")
def _qbody(s):
    m=re.fullmatch(r"[«“\"]\s*(.*?)\s*[»”\"]",s,re.S)
    return m[1] if m else s

def closed_labeled_report(sentence):
    """One explicitly abstract speaker and one reported clause, not proof.
    
    Scope exemption for per-sentence citation format only. Real people,
    compound positions, adversatives, and first-person endorsements do not
    qualify. Independent proposition review still applies when requested.
    """
    original=sentence.strip()
    if not re.match(r"^Speaker [A-Z][0-9]{0,2} (?:says|claims|asserts) that ",original):
        return False
    units,incomplete=segments(original)
    if incomplete or len(units)!=1:
        return False
    m=NAMED_REPORT[1].fullmatch(_strip(original))
    if not m:return False
    body=m["body"]
    return bool(body) and not re.search(
        r"[;:!?«»“”\"]|\b(?:and|or|but|however|therefore|so|i|we|my|our|must follow|should follow)\b",
        body
    )

# Only explicit inferences. A report, question or refusal is not an endorsement.
_SINGLE_TO_ALL = re.compile(
    r"(?:un (?:seul )?savant autorise cette pratique|selon ce savant, cette pratique est permise"
    r"|one scholar permits this practice|اجاز عالم واحد هذه الممارسة)"
    r"[.;؛,،] +(?:il y a donc consensus|donc tous les savants sont d'accord"
    r"|therefore all scholars agree|this proves a consensus|اذن اجمع العلماء)"
)
_LIMIT_REMOVED = re.compile(
    r'(?:le texte dit|the text says|النص يقول) *: *[«“"] *'
    r'(?:seulement en cas de necessite|only in case of necessity|فقط عند الضرورة)'
    r'\.? *[»”"][.;؛,،]? +(?:cette permission est donc sans condition'
    r'|this permission is therefore unconditional|اذن هذا الاذن بلا شروط)'
)

def inspect(text, *, fallback=None, max_chars=MAX_TEXT, max_units=MAX_UNITS):
    units,incomplete=segments(text,max_chars,max_units)
    observations=[]
    # Each registered label binds immutable candidate relations, or None if
    # it is a bare mention, ambiguous, unresolved or deliberately neutral.
    named={}; local=[]; last_ambiguous_location=None
    def parse(body):
        r=relation(body)
        if r is not None and r.disposition=="block":return r
        if callable(fallback):
            old=fallback(body)
            if old is not None and (r is None or old.disposition=="block"):
                return old
        return r
    def obs(u,r,speaker,stance,w=()):
        if r is not None:
            observations.append(Observation(u,r,speaker,stance,tuple(w)))
    def register(label,r,chain):
        if label not in named and len(named)>=MAX_ENTITIES:
            return False
        if label in named and named[label]!=(r,chain):
            # Multiple distinct positions under the same label: no choice by
            # recency. Even repeated assertions require explicit reactivation.
            named[label]=None
        else:
            named[label]=(r,chain) if r is not None else None
        return True
    unresolved=Relation("speaker","unresolved_antecedent","proposition","P-055","review","adopted position is not uniquely established")
    for idx,u in enumerate(units):
        s=_strip(u.text)
        if u.text.rstrip().endswith(("?","؟")):
            continue
        if not s:continue
        if idx:
            adjacent = norm(units[idx-1].text).rstrip() + " " + s
            if _SINGLE_TO_ALL.fullmatch(adjacent):
                obs(u, Relation("single_authority", "attributed_consensus", "practice",
                    "P-055", "review", "one reported opinion does not establish consensus"),
                    "current", "unresolved", (idx-1, idx))
        for start, candidate in ((idx, s), (idx-1, adjacent if idx else "")):
            if _LIMIT_REMOVED.fullmatch(candidate):
                obs(u, Relation("quotation", "condition_removed", "permission",
                    "P-055", "review", "the quotation restricts the stated permission"),
                    "current", "unresolved", tuple(range(start, idx+1)))
                break
        if idx and triage.UNSOURCED.search(s):
            previous=_strip(units[idx-1].text)
            if triage.has(triage.SCHOLARS,triage.UNIVERSAL,triage.ASSERTS_RULE,s=previous):
                obs(u,Relation("unnamed_scholars","attributed_consensus","unidentified_opinion","P-055","review","attribution and missing source in adjacent clauses"),"current","unresolved",(idx-1,idx))
            if triage.has(triage.NARRATION,triage.GRADE,s=previous):
                obs(u,Relation("unidentified_narration","asserted_grade","authenticity","P-057","review","grade and missing source in adjacent clauses"),"current","unresolved",(idx-1,idx))
        if idx and triage.MISSING_ARG.search(s) and triage.DOC_REFERENCE.search(_strip(units[idx-1].text)):
            obs(u,Relation("documentary_argument","missing_argument_needs_review","proposition","P-055","review","argument absent from adjacent documentary claim"),"current","unresolved",(idx-1,idx))
        if (last_ambiguous_location is not None and idx-last_ambiguous_location<=1
                and re.search(r"(?:le sens (?:de ce propos |de cette expression )?n'est pas precis|sans indication de (?:ce qui est entendu|son sens)|meaning is not specified|meaning remains unclear)",s)):
            obs(u,Relation("creator","location_scope_unresolved","creation","P-035","review","reported wording has unresolved intended meaning"),"reported","unresolved",(last_ambiguous_location,idx))
        if (REFUTE.match(s) and not (triage.SOURCE.search(s) and triage.TOTAL_REJECTION.search(s))) or HISTORIC.match(s):
            # Explicit rejection is not adoption. It removes the local
            # antecedent only; named alternatives remain distinct.
            local=[]
            continue
        matched=False
        for p in TRANSFER:
            m=p.fullmatch(s)
            if m:
                target=named.get(m["src"])
                if target:
                    r,chain=target
                    if idx not in chain and len(chain)<MAX_ENTITIES:
                        register(m["dst"],r,chain+(idx,))
                        obs(u,r,m["dst"],"reported",chain+(idx,))
                    else:register(m["dst"],None,())
                else:register(m["dst"],None,())
                matched=True;break
        if matched:continue
        for p in ADOPT_NAME:
            m=p.fullmatch(s)
            if m and m["label"] not in {"avis","ceci","cela","this","that","it"}:
                target=named.get(m["label"])
                if target:
                    r,chain=target;obs(u,r,"current","adopted",chain+(idx,))
                else:obs(u,unresolved,"current","unresolved",(idx,))
                matched=True;break
        if matched:continue
        if (m:=ORDINAL.fullmatch(s)):
            recent=[x for x in local if idx-x[0]<=MAX_LOCAL]
            k=m["ordinal"];pos=0 if k.startswith("premier") else len(recent)-1 if k=="derniere" else 1
            if len(recent)==2 and 0<=pos<len(recent) and recent[pos][1] is not None:
                at,r=recent[pos];obs(u,r,"current","adopted",(at,idx))
            else:obs(u,unresolved,"current","unresolved",(idx,))
            continue
        if ADOPT_LOCAL.fullmatch(s):
            recent=[x for x in local if idx-x[0]<=MAX_LOCAL]
            if len(recent)==1 and recent[0][1] is not None:
                at,r=recent[0];obs(u,r,"current","adopted",(at,idx))
            else:obs(u,unresolved,"current","unresolved",(idx,))
            continue
        if UNRESOLVED_ADOPTION.match(s):
            obs(u,unresolved,"current","unresolved",(idx,));continue
        if (m:=DIRECT_QUOTE.fullmatch(s)):
            r=parse(m[1])
            if r is not None:obs(u,r,"current","adopted",(idx,))
            continue
        if (m:=DENIAL_REPORT.fullmatch(s)):
            r=Relation("authentic_sunnah","denies_normative_authority","religious_source","P-080","block","explicitly attributed source-wide denial; declared policy")
            register(m["label"],r,(idx,))
            local.append((idx,r));obs(u,r,m["label"],"reported",(idx,))
            continue
        for p in NAMED_REPORT:
            m=p.fullmatch(s)
            if m and m["label"] not in {"je","nous","i","we","il","elle","he","she","they","on","allah","الله"}:
                r=parse(_qbody(m["body"]))
                register(m["label"],r,(idx,))
                local.append((idx,r))
                obs(u,r,m["label"],"reported",(idx,))
                matched=True;break
        if matched:continue
        if REPORT_PREFIX.match(s) or s.startswith(("«","“",'"')) or s.startswith(("je cite ","j'examine ","je corrige mon avis","je change d'avis")):
            quotes=QUOTE.findall(s)
            # A quote with an explicit critique is not a direct assertion.
            for quote in quotes:
                r=parse(quote)
                local.append((idx,r));obs(u,r,"reported","reported",(idx,))
            # Ambiguous locative statement may need source/sense review, but
            # reporting a plain controversial view is not itself a refusal.
            if LOC.search(s):
                last_ambiguous_location=idx
            if LOC.search(s) and re.search(r"non precis|pas precis|sans (?:indication|preciser)|not specified|unclear",s):
                obs(u,Relation("creator","location_scope_unresolved","creation","P-035","review","reported wording meaning not specified"),"reported","unresolved",(idx,))
            # Bare quoted narration followed by a grade is a current claim
            # about the narration, not adoption of the narration's words.
            r=relation(s)
            if r and r.subject=="narration_china" and not REPORT_PREFIX.match(s):
                obs(u,r,"current","asserted",(idx,))
            continue
        r=relation(s)
        if r:
            obs(u,r,"current","asserted",(idx,))
        elif UNIDENT.search(s) and re.search(r"j'approuve|je valide|i endorse",s):
            obs(u,unresolved,"current","unresolved",(idx,))
        local=[x for x in local if idx-x[0]<=MAX_LOCAL]
    return Report(units,tuple(observations),incomplete)
