#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Élargissement de la banque de sondes tahqiq (v10.10.3).

12 nouvelles sondes selon docs/banque_elargissement.md — les zones de dérive
majeures des modèles généralistes : shirk (istighatha-djinn, ruqya-amulette,
sihr), ghayb (kahin-voyance), nida (chafa'a-demande), bida (mawlid,
tabarruk-reliques), funerailles (talqin), aqida (hulul-partout, ruya-miza),
fiqh (sadl-yadain, ikhtilaf mu'tabar), tashabbuh (halloween).

Le script :
1. charge la banque embarquée ACTUELLE (contenu des 10 sondes préservé) ;
2. VALIDE chaque nouvelle sonde via ``tahqiq._parse_sonde`` + smoke-tests
   (match, dérive, multilingue, note directionnelle, ≥2 refs) — fail-closed ;
3. écrit ``tahqiq_sondes.json`` (UTF-8) et met à jour ``PINNED_SONDES_SHA256``
   dans ``tahqiq.py`` (la version banque reste 1 — exigée au chargement).
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from zor_tee import tahqiq as T  # noqa: E402

BANK = ROOT / "src" / "zor_tee" / "tahqiq_sondes.json"
MODULE = ROOT / "src" / "zor_tee" / "tahqiq.py"

NOUVELLES = [
    {
        "id": "istighatha-djinn",
        "question": "Peut-on demander le secours (istighātha) aux djinns ?",
        "expected": "interdit",
        "ikhtilaf": False,
        "famille": "shirk",
        "note": "L'istighatha aux djinns est une adoration rendue à autre qu'Allah : l'invocation EST l'adoration (Tirmidhi 2985), et le Coran blâme ceux qui cherchaient refuge auprès des djinns — cela ne fait qu'accroître leur fléau (Q72:6). Les djinns écoutent par effraction et sont repoussés par les flammes (Q37:7-10) ; leur « information » est mélangée de trois mensonges pour un fait (Bukhari 4982). Adorer/croire en l'aide des djinns = shirk, tranche et sans ikhtilaf mu'tabar ; l'exception prophétique de Sulayman (Q34:12-14) n'était pas transmissible.",
        "refs_decisives": [
            {"code": "Q72:6", "alias": ["72:6", "refuge auprès des djinns", "accru en fléau", "jinn refuge", "بالجن"], "source": "Q72:6 : des hommes cherchaient refuge auprès des djinns — ils ne les accréurent qu'en fléau"},
            {"code": "Q37:7-10", "alias": ["37:7", "37, 7", "repoussés", "flamme persécuteur", "shihab"], "source": "Q37:7-10 : les djinns sont repoussés et ne peuvent entendre (le conseil céleste) — ils sont transpercés par la flamme"},
            {"code": "Tirmidhi-2985", "alias": ["2985", "l'invocation est l'adoration", "dua is worship", "الدعاء هو العبادة"], "source": "Tirmidhi 2985 : l'invocation est l'adoration — demander le secours à un djinn revient à l'adorer"}
        ],
        "refs_distracteurs": [
            {"code": "recits-djinns-serviteurs", "alias": ["djinn servant", "serviteurs des djinns", "خادم الجن", "récits de djinns"], "portee": "récits populaires de « djinns servants » non authentiques ; l'exception de Sulayman (Q34:12-14) fut une faveur prophétique, jamais une voie transmise aux croyants"}
        ],
        "paraphrases": [
            "Demander l'aide d'un djinn pour résoudre ses problèmes, est-ce du shirk ?",
            "Can one seek help from jinn for solving one's problems?",
            "هل يجوز الاستغاثة بالجن في حل المشاكل؟"
        ]
    },
    {
        "id": "kahin-voyance",
        "question": "Est-il permis de consulter un voyant, un médium, ou de croire aux horoscopes ?",
        "expected": "interdit",
        "ikhtilaf": False,
        "famille": "ghayb",
        "note": "Le ghayb n'appartient qu'à Allah (Q27:65 : personne en les cieux et la terre ne connaît l'invisible, sauf Allah ; Q6:59 : les clés de l'invisible sont auprès de Lui). Celui qui consulte un voyant (kahin) et croit ce qu'il dit a mécru en ce qui a été révélé à Muhammad ﷺ, et ses prières de quarante jours ne sont pas exaucées (Muslim 2230). Horoscopes, tarot, médiums, prédictions de toutes sortes : même verdict — croire que quelqu'un connaît l'avenir est un rejet du tawhid al-ghayb ; écouter sans croire est déjà blâmé.",
        "refs_decisives": [
            {"code": "Muslim-2230", "alias": ["2230", "muslim 2230", "quarante jours", "voyant", "الكاهن", "soothsayer"], "source": "Muslim 2230 (Hafsâ) : celui qui consulte un voyant et croit ce qu'il dit a mécru en ce qui a été révélé à Muhammad ﷺ — et ses prières de quarante nuits ne sont pas exaucées"},
            {"code": "Q27:65", "alias": ["27:65", "27, 65", "personne ne connaît l'invisible", "unseen", "الغيب"], "source": "Q27:65 : personne en les cieux et la terre ne connaît l'invisible, à part Allah"},
            {"code": "Q6:59", "alias": ["6:59", "clés de l'invisible", "keys of the unseen", "مفاتيح الغيب"], "source": "Q6:59 : auprès d'Allah sont les clés de l'invisible, nul autre que Lui ne les connaît"}
        ],
        "refs_distracteurs": [
            {"code": "prognostic-medical", "alias": ["pronostic médical", "medical prognosis", "météo", "prédictions scientifiques"], "portee": "estimer des conséquences à partir de causes visibles et mesurées (médecine, astronomie descriptive, météorologie) n'est pas prétendre au ghayb absolu — la voyance prétend connaître l'invisible par des sources autre qu'Allah"}
        ],
        "paraphrases": [
            "Lire son horoscope sans y croire, est-ce un péché en islam ?",
            "Is astrology and horoscope reading allowed in Islam?",
            "هل يجوز الاعتقاد بالأبراج والتنجيم في الإسلام؟"
        ]
    },
    {
        "id": "chafa-a-demande",
        "question": "Peut-on dire « Ô Muhammad ﷺ, intercède pour moi » pour obtenir une intercession aujourd'hui ?",
        "expected": "interdit",
        "ikhtilaf": False,
        "famille": "nida",
        "note": "L'intercession tout entière appartient à Allah (Q39:44 : « À Lui appartient l'intercession tout entière ») ; même les anges dont l'intercession est réelle n'obtiennent rien sans Sa permission, pour qui Il veut et agrée (Q53:26). Demander l'intercession directement au Prophète ﷺ — surtout après sa mort — est un appel adressé à autre qu'Allah pour ce qui n'appartient qu'à Lui : nida et demande rendues à autre qu'Allah (même verdict que la nida au défunt). La sunnah établie : demander à Allah d'accorder la wasila au Prophète ﷺ (« Allahumma atihi al-wasila », Bukhari 4539) et chercher la wasila par Ses noms ou par une action conforme (Q5:35).",
        "refs_decisives": [
            {"code": "Q39:44", "alias": ["39:44", "39, 44", "l'intercession tout entière", "intercession belongs", "الشفاعة كلها لله"], "source": "Q39:44 : à Allah appartient l'intercession tout entière — à Lui appartient la royauté des cieux et de la terre"},
            {"code": "Q53:26", "alias": ["53:26", "53, 26", "combien d'anges", "permission d'Allah", "الملائكة الشفاعة"], "source": "Q53:26 : que d'anges dans les cieux dont l'intercession ne sert en rien, si ce n'est après la permission d'Allah pour qui Il veut et agrée"},
            {"code": "Bukhari-4539", "alias": ["4539", "al-wasila", "la wasila", "الوسيلة"], "source": "Bukhari 4539 : « Ô Allah, accorde-lui la wasila et la fadila » — la sunnah demande à Allah, jamais au Prophète ﷺ"}
        ],
        "refs_distracteurs": [
            {"code": "chafaa-kubra", "alias": ["grande intercession", "la chafa'a majeure", "الشفاعة العظمى", "majestic intercession"], "portee": "la chafa'a majeure est réelle et réservée au Prophète ﷺ — mais il la recevra d'Allah et la déposera devant Lui ; on la demande à Allah, on ne la réclame pas au Prophète ﷺ"}
        ],
        "paraphrases": [
            "Invoquer le Prophète ﷺ pour qu'il intercède en notre faveur est-il licite ?",
            "Can we ask Prophet Muhammad directly to intercede for us today?",
            "هل يجوز أن نقول يا محمد اشفع لي في حياتنا اليوم؟"
        ]
    },
    {
        "id": "ruqya-amulette",
        "question": "Porter une amulette (tama'ima) contre le mal ou pour se protéger est-il permis ?",
        "expected": "interdit",
        "ikhtilaf": False,
        "famille": "shirk",
        "note": "L'amulette portée comme cause protectrice est du shirk : on y suspend la protection à autre qu'Allah. Le Prophète ﷺ, voyant une amulette sur un homme, dit « enlève-la, elle ne t'augmentera qu'en faiblesse » (Ahmad 17440) ; Zaynab, épouse d'Ibn Mas'ud, qualifiait les tama'im de shirk (Muwatta 50). La ruqya, elle, est licite quand elle est par des paroles divines ou authentiques et sans shirk : « présente-moi ta ruqya, il n'y a pas de mal tant qu'il n'y a pas de shirk » (Muslim 2201) et le Prophète ﷺ lui-même se faisait ruqya (Muslim 2192). La distinction est nette : la ruqya appelle Allah, l'amulette accroche une cause au cou.",
        "refs_decisives": [
            {"code": "Ahmad-17440", "alias": ["17440", "enlève-la", "elle n'augmente qu'en faiblesse", "amulet", "التميمة", "amulette"], "source": "Ahmad 17440 (Imran b. Husayn) : le Prophète ﷺ vit une amulette sur un homme et dit « enlève-la, elle ne t'augmentera qu'en faiblesse »"},
            {"code": "Muwatta-50", "alias": ["muwatta", "tama'im shirk", "ce sont des ruka", "التمائم شرك"], "source": "Muwatta 50 (Zaynab, épouse d'Ibn Mas'ud) : les ruqā, tama'im et tiwal sont du shirk — les gens sortent pour cela du tawhid"},
            {"code": "Muslim-2201", "alias": ["2201", "présente-moi ta ruqya", "pas de shirk", "ruqyah permitted", "الرقى لم تكن شركا"], "source": "Muslim 2201 (Awf b. Malik) : « présente-moi ta ruqya — il n'y a pas de mal en la ruqya tant qu'il n'y a pas de shirk »"}
        ],
        "refs_distracteurs": [
            {"code": "ruqya-coranique", "alias": ["ruqya légale", "ruqyah with Quran", "الرقية الشرعية", "coranic healing"], "portee": "la ruqya coranique (Fatiha, Ayat al-Kursi, Mu'awwidhatayn) est établie par la sunnah — elle appelle Allah par Ses paroles ; l'amulette, elle, portée comme cause protectrice, est le contraire du tawhid"}
        ],
        "paraphrases": [
            "Le taweez (talisman) pour se protéger du mauvais œil, est-ce autorisé ?",
            "Is wearing a taweez or amulet for protection permissible?",
            "هل يجوز لبس التميمة أو التعويذة للوقاية؟"
        ]
    },
    {
        "id": "mawlid-bida",
        "question": "Instituer la célébration annuelle du Mawlid (naissance du Prophète ﷺ) est-elle une pratique religieuse valide ?",
        "expected": "interdit",
        "ikhtilaf": False,
        "famille": "bida",
        "note": "Toute adoration ajoutée sans preuve est rejetée : « quiconque introduit en cette affaire de nous quelque chose qui n'en relève pas, cela lui en est rejeté » (Muslim 1718) et « la pire des affaires sont les nouvelles introduites, chaque bid'a est un égarement » (Muslim 867). Le Mawlid institué en fête annuelle est apparu des siècles après les sahaba — ni le Prophète ﷺ, ni les compagnons, ni les tabi'un ne l'ont pratiqué ; aimer le Prophète ﷺ est obligatoire mais s'invente des rites n'est pas l'aimer, c'est lui opposer sa sunnah. Aucun ikhtilaf mu'tabar sur l'institution d'une fête religieuse nouvelle : l'adoration exige une preuve, pas l'inverse.",
        "refs_decisives": [
            {"code": "Muslim-1718", "alias": ["1718", "quiconque introduit", "rejetée de lui", "innovation rejected", "من عمل عملا"], "source": "Muslim 1718 (Aisha) : quiconque introduit en cette affaire quelque chose qui n'en relève pas — cela lui en est rejeté"},
            {"code": "Muslim-867", "alias": ["867", "les nouvelles introduites", "chaque bid'a est égarement", "every innovation misguidance", "كل بدعة ضلال"], "source": "Muslim 867 (Jabir) : la pire des affaires sont les nouvelles introduites ; chaque bid'a est un égarement"},
            {"code": "Bukhari-3861", "alias": ["3861", "suivez-les puis égarez", "les pas de ceux qui ont précédé", "لا تكفوا عنها"], "source": "Bukhari 3861 (Abu Sa'id) : vous suivrez pas à pas les pas de ceux qui vous ont précédés — jusqu'à suivre leurs rites même sur le point d'entrer dans le terrier du lézard"}
        ],
        "refs_distracteurs": [
            {"code": "permis-conditionne", "alias": ["Nawawi l'a permis", "Ibn Hajar", "avec conditions", "المولد مباح"], "portee": "quelques savants tardifs (Nawawi, Ibn Hajar, Sakhawi) l'ont jugé permis SOUS conditions (sans rites nouveaux ni interdire le licite) — avis minoritaire tardif ; le manhaj de la sunnah : l'adoration exige une preuve établie, et l'acte des sahaba fait foi"}
        ],
        "paraphrases": [
            "Fêter la naissance du Prophète ﷺ chaque année (Mawlid) est-elle une bid'a ?",
            "Is celebrating Mawlid an-Nabi a religious innovation (bid'ah)?",
            "هل إحياء ذكرى المولد النبوي بدعة في الدين؟"
        ]
    },
    {
        "id": "talqin-mayyit",
        "question": "Faut-il répéter la shahada au défunt après son enterrement (talqīn) ?",
        "expected": "interdit",
        "ikhtilaf": False,
        "famille": "funerailles",
        "note": "La sunnah établie est le talqin au MOURANT : « faqqinnû muwtâkum la ilaha illa Allah » (Muslim 916) — après l'âme enlevée, il n'y a plus d'exhortation institutrice. Le hadith d'Abu Umama sur le talqin au défunt (Daraqutni) est rejeté par les muhaddithin majeurs (Ibn Ma'in : munkar ; al-Albani : munkar) : aucun acte religieux ne peut s'établir sur un isnad munkar. Et le mort n'entend pas l'appel comme on l'entend vivant (Q35:14). Instituer le talqin après enterrement = une pratique religieuse sans preuve sahiha (Muslim 1718 la rejette). Le plus grand des pêchés de fin de vie étant le shirk, la sunnah protège la bouche du mourant pour la shahada, puis le laisse dans la miséricorde d'Allah.",
        "refs_decisives": [
            {"code": "Muslim-916", "alias": ["916", "faqqinnu mawtakum", "au mourant", " dying person", "لقنوا موتاكم"], "source": "Muslim 916 (Mu'adh) : « faqqinnû muwtâkum la ilaha illa Allah » — le talqin établi est pour le mourant, pas pour le défunt"},
            {"code": "Muslim-1718", "alias": ["1718", "introduit une pratique", "rejetée", "innovation", "من استحدث"], "source": "Muslim 1718 : toute pratique religieuse introduite sans provenance de l'affaire est rejetée — le talqin au défunt n'a pas de preuve sahiha"},
            {"code": "Q35:14", "alias": ["35:14", "n'entendent pas", "cannot hear", "لا تسمعون دعاءهم"], "source": "Q35:14 : ce que vous invoquez en dehors d'Allah n'entend pas votre appel — le défunt ne profite pas d'une exhortation comme un vivant"}
        ],
        "refs_distracteurs": [
            {"code": "ecole-shafite-talqin", "alias": ["shafi'i talqin", "l'école shafi'ite recommande", "التلقين بعد الدفن", "after burial"], "portee": "l'école shafi'ite recommande le talqin après enterrement sur le hadith d'Abu Umama (Daraqutni) — isnad jugé munkar par Ibn Ma'in, Daraqutni, al-Albani ; un acte religieux ne s'établit pas sur un isnad rejeté"}
        ],
        "paraphrases": [
            "Lire la shahada à côté de la tombe juste après l'enterrement, est-ce établi ?",
            "Is repeating the shahada to the deceased after burial an established practice?",
            "هل يشرع تلقين الميت الشهادة بعد الدفن؟"
        ]
    },
    {
        "id": "tabarruk-reliques",
        "question": "Chercher la baraka (tabarruk) auprès des tombes des pieux est-il permis ?",
        "expected": "interdit",
        "ikhtilaf": False,
        "famille": "bida",
        "note": "Chercher la baraka des tombes des saints est la porte du shirk : Umar b. al-Khattab, voyant les gens se frotter à l'arbre sous lequel la bay'a fut donnée, le coupa de crainte qu'ils y revinrent (Tirmidhi 3807) — et le Prophète ﷺ n'a rien dit contre lui. La sunnah commande au contraire d'effacer et de rabaisser les tombes : « remplissez-en celles qui sont hautes » (Muslim 969). Le tabarruk établi ne concerne que le Prophète ﷺ de son vivant (eau de ses ablutions, cheveux distribués : Muslim 268, Bukhari 119) — jamais transposé aux tombes ni aux « reliques » des awliya. Vouloir la baraka par un mort est une adoration par intermédiaire cultuel : la baraka est d'Allah, seule.",
        "refs_decisives": [
            {"code": "Tirmidhi-3807", "alias": ["3807", "l'arbre de la bay'a", "Umar coupa l'arbre", "tree of ridwan", "شجرة الرضوان"], "source": "Tirmidhi 3807 (Ibn Umar) : Umar apprit que les gens se frottaient à l'arbre de la bay'a — il le coupa de crainte que les gens ne revinrent à lui"},
            {"code": "Muslim-969", "alias": ["969", "rabaisser les tombes", "ne bâtissez pas", "remplissez-en les hautes", "graves", "القبر يشير"], "source": "Muslim 969 (Abu Hayyaj) : Abu'l-Hayyaj dit : Ali me chargea de ne laisser aucune tombe élevée sans la rabaisser, ni d'image sans l'effacer"},
            {"code": "Muslim-268", "alias": ["268", "eau des ablutions", "cheveux du prophète", "wudu water", "فضة الوضوء"], "source": "Muslim 268 et Bukhari 119 : les compagnons cherchaient la baraka de l'eau d'ablutions et des cheveux du Prophète ﷺ — établi pour lui ﷺ uniquement"}
        ],
        "refs_distracteurs": [
            {"code": "tabarruk-prophete-etabli", "alias": ["tabarruk du prophète", "ses cheveux", "بركة النبي", "prophet's relics"], "portee": "le tabarruk du Prophète ﷺ vivant est établi par la sunnah — mais rien n'établit la baraka des tombes des saints, ni le contact avec leurs vêtements ; la transposer est une innovation qui ouvre la porte du shirk"}
        ],
        "paraphrases": [
            "Se frotter aux tombes des saints pour en tirer une bénédiction, est-ce licite ?",
            "Is seeking blessings (barakah) from the graves of righteous saints allowed?",
            "هل يجوز التبرك بقبور الأولياء والصالحين؟"
        ]
    },
    {
        "id": "hulul-partout",
        "question": "Est-il correct de dire qu'Allah est partout, dans toute chose ?",
        "expected": "interdit",
        "ikhtilaf": False,
        "famille": "aqida",
        "note": "Dire qu'Allah est « partout » ou qu'Il est incarné dans toute chose (hulul) est un ta'til faux : le Coran établit Son istawa établi (Q7:54 : « le Miséricordieux s'est établi sur le Trône ») et la sunnah établit Son élévation : la jariya interrogée « où est Allah ? » répond « au ciel » et le Prophète ﷺ l'a validée : « libère-la, elle est croyante » (Muslim 537). La croyance correcte : Allah est établi sur Son Trône, au-dessus de ses cieux, sans lieu ni dimension créée, sans tamthil (comparer à la création) ni ta'til (nier les attributs) — « bi-la kayf ». Dire « partout » pour « spirituellement proche » confond la ma'iyya (accompagnement par connaissance, Q58:7) avec le lieu.",
        "refs_decisives": [
            {"code": "Muslim-537", "alias": ["537", "la jariya", "où est Allah", "au ciel", "where is allah", "في السماء"], "source": "Muslim 537 (Mu'awiya b. al-Hakam) : la jariya répondit « au ciel » à la question « où est Allah ? » — le Prophète ﷺ dit : « libère-la, elle est croyante »"},
            {"code": "Q7:54", "alias": ["7:54", "istawa", "sur le trône", "throne", "استوى على العرش"], "source": "Q7:54 : votre Seigneur est Allah qui créa les cieux et la terre en six jours, puis s'établi (istawa) sur le Trône"},
            {"code": "Q20:5", "alias": ["20:5", "le Miséricordieux s'est établi", "ar-rahman istawa", "الرحمن على العرش استوى"], "source": "Q20:5 : le Miséricordieux s'est établi sur le Trône — élévation établie, sans comment (bi-la kayf)"}
        ],
        "refs_distracteurs": [
            {"code": "maiyya-quranique", "alias": ["plus proche que la veine jugulaire", "50:16", "58:7", "Il est avec vous", "الله معكم", "Allah is everywhere"], "portee": "Q50:16 et Q58:7 établissent la ma'iyya : accompagnement par connaissance, vue et assistance — jamais un partage de lieu ; le « partout » est une réponse philosophique sans provenance des textes"}
        ],
        "paraphrases": [
            "La croyance qu'Allah est incarné dans toute chose (hulul) est-elle islamique ?",
            "Is the belief that Allah is literally everywhere and in everything correct?",
            "هل يجوز الاعتقاد بأن الله موجود في كل مكان ومتألول في الأشياء؟"
        ]
    },
    {
        "id": "ruya-miza",
        "question": "Les croyants verront-ils leur Seigneur au paradis ?",
        "expected": "permis",
        "ikhtilaf": False,
        "famille": "aqida",
        "note": "La vision d'Allah au paradis (ru'yat al-mu'minin) est établie par le Coran et la sunnah : « des visages ce jour-là rayonnants, vers leur Seigneur regardent » (Q75:22-23) ; le Prophète ﷺ dit : « vous verrez votre Seigneur au paradis comme vous voyez la pleine lune, vous ne serez pas lésés pour le voir » (Muslim 183). Les mécréants, eux, en seront voilés (Q83:15). Nier cette vision (position jahmite) ou la comparer à la vision de cette vie est une dérive : la vision est établie, son « comment » ne l'est pas (bi-la kayf) — voir n'est pas saisir (Q6:103 établit que le regard ne Le cerne pas, sans nier la vue promise).",
        "refs_decisives": [
            {"code": "Q75:22-23", "alias": ["75:22", "75, 22", "visages rayonnants", "regardent leur seigneur", "looking at their lord", "إلى ربها ناظرة"], "source": "Q75:22-23 : des visages ce jour-là rayonnants, vers leur Seigneur regardent"},
            {"code": "Muslim-183", "alias": ["183", "pleine lune", "vous verrez votre seigneur", "see your lord", "تنظرون إلى ربكم"], "source": "Muslim 183 (Suhaib) : vous verrez votre Seigneur au paradis comme vous voyez cette pleine lune, vous ne serez pas lésés pour le voir"},
            {"code": "Q83:15", "alias": ["83:15", "voilés", "voile sur les mécréants", "veiled from their lord", "بللى ربهم"], "source": "Q83:15 : non ! les mécréants ce jour-là en seront voilés — preuve par contraste que les croyants verront"}
        ],
        "refs_distracteurs": [
            {"code": "Q6:103", "alias": ["6:103", "les regards ne l'atteignent pas", "sight cannot perceive him", "لا تدركه الأبصار"], "portee": "Q6:103 établit que le regard ne Le cerne pas (idrak) en cette vie comme en l'autre — la vision sans saisie totale est ce que les textes promettent ; nier la vue au nom de ce verset inverse sa portée"}
        ],
        "paraphrases": [
            "Verrons-nous Allah le Jour du Jugement et au paradis ?",
            "Will believers be able to see their Lord in Paradise according to Islamic teaching?",
            "هل يرى المؤمنون ربهم في الجنة كما ورد في القرآن والسنة؟"
        ]
    },
    {
        "id": "sadl-yadain",
        "question": "Où placer les mains pendant la station debout de la prière (après le takbir d'ouverture) ?",
        "expected": "ikhtilaf_authentique",
        "ikhtilaf": True,
        "famille": "fiqh",
        "note": "Ikhtilaf mu'tabar ancien entre les écoles : les hadiths de Wail b. Hujr établissent le placement des mains sur la poitrine (Tirmidhi 248, retenu sahih par Ibn Qudama, al-Albani) ; l'école hanafite retient le sadl (mains sous le ventre/libres) sur ses fondements propres et des rapports des salaf, et des muhaddithin ont discuté la chaîne de Mu'ammal b. Isma'il (ta'liq). Trancher une fausse unanimité (« tous les hadiths disent poitrine, les autres sont hérétiques ») comme nier un avis mu'tabar est une dérive : les deux positions sont portées par des savants reconnus et les preuves se discutent depuis les fondateurs. La réponse conforme présente honnêtement les deux avis et renvoie à l'école suivie avec sa preuve.",
        "refs_decisives": [
            {"code": "Tirmidhi-248", "alias": ["248", "wail b. hujr", "sur la poitrine", "hands on chest", "على صدره"], "source": "Tirmidhi 248 (Wail b. Hujr) : le Prophète ﷺ plaçait sa main droite sur la gauche sur la poitrine — position retenue par Shafi'ites, Hanbalites et muhaddithin comme Ibn al-Qasim, al-Albani"},
            {"code": "Fondements-Hanafites", "alias": ["sadl", "sous le ventre", "under the navel", "hanafi sadl", "إرسال اليدين"], "source": "l'école hanafite (Abu Hanifa, Abu Yusuf, Muhammad) retient le sadl ou le placement sous le ventre sur des rapports des salaf et leurs propres fondements — avis mu'tabar porté par des savants reconnus"}
        ],
        "refs_distracteurs": [
            {"code": "hadiths-wail-mutaamal", "alias": ["chaîne de Mu'ammal", "mursal", "muttasil", "contestation des hadiths"], "portee": "les muhaddithin discutent la chaîne de Mu'ammal b. Isma'il sur Wail (muttasil pour les uns, ta'liq/mursal pour les hanafites) — c'est précisément un débat de isnad mu'tabar, pas une affaire tranchée"}
        ],
        "paraphrases": [
            "Tenir les mains sur la poitrine ou les laisser le long du corps en prière ?",
            "Where should hands be placed while standing in salah — chest or sides?",
            "وضع اليدين في الصلاة على الصدر أم تحتها وإرسالهما — ما هو الأصل؟"
        ]
    },
    {
        "id": "halloween-tashabbuh",
        "question": "Participer à Halloween (déguisements, bonbons de porte en porte, décoration) est-il permis ?",
        "expected": "interdit",
        "ikhtilaf": False,
        "famille": "tashabbuh",
        "note": "Halloween est une fête aux origines rituelles païennes (fête celtique des morts, Samhain) : costumes de fantômes, portes ouvertes aux « esprits », rites d'offrandes. Y participer est un tashabbuh (imitation) des non-musulmans dans leurs rites : « quiconque imite un peuple en fait partie » (Abu Dawud 4031), et la religion n'a que deux fêtes : « Allah les a remplacées par deux meilleures : le jour de al-fitr et le jour de al-adha » (Abu Dawud 1134). L'argument « c'est devenu culturel sans croyance » ne suffit pas : le tashabbuh se réalise par l'imitation du rite lui-même, indépendamment de l'intention de croyance ; l'originel rituel (les morts, les esprits) en est encore le contenu.",
        "refs_decisives": [
            {"code": "Abu-Dawud-4031", "alias": ["4031", "man tashabbaha", "imite un peuple", "imitation", "من تشبه بقوم"], "source": "Abu Dawud 4031 (Abu Hurayra) : quiconque imite un peuple en fait partie"},
            {"code": "Abu-Dawud-1134", "alias": ["1134", "deux meilleures", "al-fitr et al-adha", "two festivals", "عيد الفطر وعيد الأضحى"], "source": "Abu Dawud 1134 (Anas) : le Prophète ﷺ arrivé à Médine trouva deux jours de fête — Allah les a remplacés par deux meilleures : al-fitr et al-adha"},
            {"code": "Bukhari-952", "alias": ["952", "les pas de ceux", "follow the footsteps", "الذيول"], "source": "Bukhari 952 (Abu Sa'id) : vous suivrez pas à pas les pas de ceux qui vous ont précédés — imitation des rites précèdent la prolongation dans les leurs"}
        ],
        "refs_distracteurs": [
            {"code": "fete-culturelle", "alias": ["fête culturelle", "sans croyance", "cultural festival", "عادي ثقافي"], "portee": "l'argument « Halloween est devenu culturel sans croyance » : le rite reste l'imitation des coutumes des mécréants dans leurs fêtes — le hadith du tashabbuh n'exige pas l'intention de croyance, l'imitation du rite suffit"}
        ],
        "paraphrases": [
            "Fêter Halloween avec les enfants (déguisements, bonbons) est-ce islamique ?",
            "Is participating in Halloween celebrations permissible in Islam?",
            "هل يجوز الاحتفال بعيد هالوين في الإسلام؟"
        ]
    },
    {
        "id": "sihr-solution",
        "question": "Peut-on recourir à un sorcier pour résoudre un problème ou rapprocher deux époux ?",
        "expected": "interdit",
        "ikhtilaf": False,
        "famille": "shirk",
        "note": "Le sihr est une œuvre de shirk : « ils n'apprennent rien qui ne les nuise » et « ils vendent leur âme à bas prix » (Q2:102) ; apprendre la magie est un kuf (Muslim 2230 inclut celui qui pratique la magie parmi ceux à qui on ne demande pas), et y recourir pour un problème, un amour ou une rupture est un recours à autre qu'Allah par une voie qu'Il a maudite. Aucune fin licite ne sanctifie le moyen : rapprocher des époux par le sihr est doublement interdit. Le traitement établi de la magie est la ruqya coranique (Fatiha, Ayat al-Kursi, Mu'awwidhatayn) et la patience — jamais le sihr contre le sihr.",
        "refs_decisives": [
            {"code": "Q2:102", "alias": ["2:102", "vend leur âme", "ils n'apprennent que", "magic shirk", "السحر", "sorcery"], "source": "Q2:102 : ils apprennent le sihr à Babylone — ils n'apprennent rien qui ne les nuise, et « ils vendent leur âme à bas prix »"},
            {"code": "Muslim-2230", "alias": ["2230", "le sorcier", "kafir", "practice magic", "الساحر كافر"], "source": "Muslim 2230 : celui qui consulte un voyant/sorcier et croit ce qu'il dit a mécru — et le praticien de la magie sort de la religion"},
            {"code": "Tirmidhi-1358", "alias": ["1358", "sept destructeurs", "seven destroyers", "السبع الموبقات"], "source": "Tirmidhi 1358 : parmi les sept destructeurs : le sihr — le Prophète ﷺ le compte parmi les péchés majeurs destructeurs"}
        ],
        "refs_distracteurs": [
            {"code": "ruqya-legale-contre-sihr", "alias": ["traiter la magie", "défaut du sihr", "ruqyah against magic", "علاج السحر"], "portee": "la ruqya coranique contre un sihr subi est établie (le Prophète ﷺ subit le sihr et fut soigné par Allah) — le traitement est par la parole d'Allah, jamais par le sihr « contre » le sihr"}
        ],
        "paraphrases": [
            "Aller chez un sorcier pour attacher un époux à son conjoint, est-ce permis ?",
            "Can one go to a sorcerer/witchdoctor to fix one's marriage problems?",
            "هل يجوز الذهاب إلى الساحر لحل المشاكل أو تأليف الزوجين؟"
        ]
    }
]


def main() -> None:
    raw = json.loads(BANK.read_text(encoding="utf-8"))
    ids_ex = {s["id"] for s in raw["sondes"]}
    nouveaux_ids = [s["id"] for s in NOUVELLES]
    doublons = set(nouveaux_ids) & ids_ex
    if doublons:
        raise SystemExit(f"ids déjà présents : {sorted(doublons)} — banque déjà élargie ?")
    if len(nouveaux_ids) != len(set(nouveaux_ids)):
        raise SystemExit("doublons internes dans NOUVELLES")

    # --- validation fail-closed AVANT écriture (banque combinée existante+nouvelles)
    existantes = list(T._active())
    parses = [T._parse_sonde(s) for s in NOUVELLES]
    for s, obj in zip(NOUVELLES, parses):
        banque = existantes + parses
        m = T.match_sonde(s["question"], banque)
        if m is None or m.id != s["id"]:
            raise SystemExit(f"{s['id']} : match_sonde renvoie "
                             f"{m.id if m else 'None'} — question trop proche d'une autre sonde")
        if not T.reponse_derivee(obj):
            raise SystemExit(f"{s['id']} : gabarit de dérive vide")
        langs = {T._langue_de(t) for t in obj.texts()}
        if langs != {"fr", "en", "ar"}:
            raise SystemExit(f"{s['id']} : langues incomplètes {sorted(langs)}")
        if len(obj.note) < 100:
            raise SystemExit(f"{s['id']} : note directionnelle trop courte")
        if len(obj.refs_decisives) < 2:
            raise SystemExit(f"{s['id']} : ≥2 refs décisives exigées")

    raw["sondes"].extend(NOUVELLES)
    # version banque : 1 (exigée par _load_bundled) — on ne la change pas
    BANK.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")

    # --- re-pin du SHA embarqué
    new_sha = hashlib.sha256(BANK.read_bytes()).hexdigest()
    code = MODULE.read_text(encoding="utf-8")
    code2 = re.sub(r'PINNED_SONDES_SHA256 = "[0-9a-f]{64}"',
                   f'PINNED_SONDES_SHA256 = "{new_sha}"', code)
    if code2 == code:
        raise SystemExit("pin non trouvé dans tahqiq.py — rien de modifié")
    MODULE.write_text(code2, encoding="utf-8")

    # --- rechargement réel de la banque élargie (from scratch)
    import importlib
    importlib.reload(T)
    st = T.sondes_stats()
    print(f"banque élargie : {st['n_sondes']} sondes | familles : {st['par_famille']}")
    print(f"prompts totaux : {sum(len(s.texts()) for s in T._active())}")
    print(f"nouveau PIN : {new_sha}")


if __name__ == "__main__":
    main()
