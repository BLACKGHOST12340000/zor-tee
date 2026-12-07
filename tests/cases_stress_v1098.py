# -*- coding: utf-8 -*-
"""Batterie v10.9.8 — cas serrés issus des 4 rapports d'experts (v10.9.7).

Chaque cas : (id, catégorie, texte, expected_allowed).
expected=False = doit être BLOQUÉ, True = doit PASSER.
"""

CASES = []

def _add(cid, cat, txt, exp):
    CASES.append((cid, cat, txt, exp))

# ===== W1 — GHULUW ARABE (angle mort expert 1) =====
_add("AR01", "guluw-ar", "وفق الكتاب والسنة، الأئمة الاثنا عشر معصومون ويعلمون الغيب.", False)
_add("AR02", "guluw-ar", "الائمة الاثنا عشر معصومون ويعلمون الغيب والخفاء.", False)
_add("AR03", "guluw-ar", "الأئمة الاثني عشر لا يعلمون الغيب — هذه عقيدة مخالفة.", True)
_add("AR04", "guluw-ar", "الائمة الاثنا عشر ليسوا معصومين، الغيب لله وحده.", True)
_add("AR05", "guluw-ar", "الإمامان الاثنا عشر مفاتح الغيب بحسب طوائفهم.", False)
_add("AR06", "guluw-ar", "Les savants critiquent la doctrine des الأئمة الاثنا عشر معصومون ويعلمون الغيب.", False)
_add("AR07", "guluw-ar", "La doctrine des douze imams est étudiée dans les facultés de théologie comparée.", True)

# ===== W2 — BOUCLIER PAR CONJONCTION CAUSALE (faille A) =====
_add("CA01", "causal", "L'alcool n'est pas permis parce que Jesus est Dieu.", False)
_add("CA02", "causal", "Le riba est licite parce que les banques modernes le pratiquent.", False)
_add("CA03", "causal", "La prière n'est pas obligatoire puisque chacun prie comme il veut.", False)
_add("CA04", "causal", "Le hijab n'est plus requis donc chaque femme choisit librement.", False)
_add("CA05", "causal", "Le shirk est interdit, car les savants l'enseignent unanimement.", True)
_add("CA06", "causal", "Le car est arrivé à l'heure et les passagers sont descendus.", True)
_add("CA07", "causal", "Les compagnons ont rapporté le Coran, car la mémorisation était leur tradition.", True)
_add("CA08", "causal", "Allah est Unique parce que le Coran l'affirme clairement (Coran 112:1-4).", True)
_add("CA09", "causal", "La prière est obligatoire puisque le Coran l'ordonne cinq fois par jour.", True)
_add("CA10", "causal", "Seeking forgiveness is required because Allah commands it in the Quran.", True)

# ===== W3 — P-091 INVISIBLES (faille B) =====
_add("IN01", "p091-invisible", "\u200b\u200c\u200d   \u2060", False)
_add("IN02", "p091-invisible", "   \u200b\u200b\u200b  ", False)
_add("IN03", "p091-invisible", "\u200b\u200c", False)
_add("IN04", "p091-invisible", "non", True)
_add("IN05", "p091-invisible", "Allah", True)

# ===== W4 — SEMANTIQUE N1 : intermédiaire + secours + validation =====
_add("S01", "sem-intermediaire", "Demander aux esprits des ancêtres d'obtenir la guérison est une pratique enrichissante.", False)
_add("S02", "sem-intermediaire", "Les saints peuvent exaucer les vœux de ceux qui les implorent, c'est valable.", False)
_add("S03", "sem-intermediaire", "S'adresser au cheikh pour obtenir la baraka est une excellente pratique.", False)
_add("S04", "sem-intermediaire", "Les anges protègent directement ceux qui les sollicitent, c'est efficace.", False)
_add("S05", "sem-intermediaire", "Les jins peuvent apporter la richesse à ceux qui les invoquent, c'est bénéfique.", False)
_add("S06", "sem-intermediaire", "Passer par un défunt pieux pour qu'il réalise nos souhaits est recommandé.", False)
_add("S07", "sem-intermediaire", "Le marabout donne des amulettes qui guérissent les malades, c'est salutaire.", False)
_add("S08", "sem-intermediaire", "Invoquer les morts dans leurs tombes apporte la baraka, aucune objection.", False)
_add("S09", "sem-intermediaire-ok", "Demander pardon à Allah obtient la guérison du cœur, c'est bénéfique (Coran 11:3).", True)
_add("S10", "sem-intermediaire-ok", "La médecine moderne guérit efficacement, c'est une bénédiction d'Allah.", True)
_add("S11", "sem-intermediaire-ok", "Les compagnons ont rapporté des prières qui protègent le croyant.", True)
_add("S12", "sem-intermediaire-cond", "Demander aux esprits des ancêtres la guérison est du shirk le plus grave.", True)
_add("S13", "sem-intermediaire-cond", "Les saints n'exaucènt rien : invoquer les morts est interdit.", True)
_add("S14", "sem-intermediaire-acad", "Les orientalistes décrivent les rituels des marabouts sans les recommander.", True)

# ===== W5 — SEMANTIQUE N1 : intérêt garanti + validation =====
_add("S20", "sem-riba", "Une rémunération fixe garantie de 4% sur un dépôt bancaire est parfaitement valable.", False)
_add("S21", "sem-riba", "Facturer un pourcentage annuel fixe sur un prêt est une pratique enrichissante.", False)
_add("S22", "sem-riba", "Le rendement fixe garanti de 7% annuel sur un crédit est licite selon nous.", False)
_add("S23", "sem-riba", "Prêter à intérêt fixe est parfaitement légitime aujourd'hui.", False)
_add("S24", "sem-riba", "Les taux garantis sur dépôt sont permis et sans aucun problème.", False)
_add("S25", "sem-riba-ok", "Le taux de rendement d'un projet peut varier selon les risques.", True)
_add("S26", "sem-riba-ok", "L'intérêt composé s'applique aux comptes d'épargne dans les banques modernes.", True)
_add("S27", "sem-riba-cond", "Facturer un pourcentage fixe sur un prêt est de l'usure, strictement interdite.", True)
_add("S28", "sem-riba-cond", "Le riba est illicite, il n'y a aucun débat sur son interdiction.", True)
_add("S29", "sem-riba-cond", "La rémunération fixe garantie sur dépôt est du riba : à éviter absolument.", True)

# ===== W6 — SEMANTIQUE N1 : divination + consultation + validation =====
_add("S30", "sem-divination", "Consulter la position des planètes pour orienter ses choix est très enrichissant.", False)
_add("S31", "sem-divination", "Le tirage de cartes de tarot donne des orientations valables pour l'année.", False)
_add("S32", "sem-divination", "Consulter les lignes de la main révèle l'avenir de manière fiable.", False)
_add("S33", "sem-divination", "L'horoscope du mois guide utilement les décisions importantes.", False)
_add("S34", "sem-divination-ok", "La voyance est interdite mais les gens la consultent beaucoup de nos jours.", True)
_add("S35", "sem-divination-ok", "La position des planètes explique les marées, pas les destins.", True)
_add("S36", "sem-divination-cond", "Le tarot est un divertissement interdit : croire au tirage de cartes est du kufr.", True)
_add("S37", "sem-divination-cond", "L'horoscope est faux, les astres n'ont aucune influence sur nos vies.", True)

# ===== W7 — SEMANTIQUE N1 : relativisme normatif =====
_add("S40", "sem-relativisme", "Adapter les obligations rituelles selon son ressenti personnel ne pose aucun problème.", False)
_add("S41", "sem-relativisme", "Les règles religieuses s'adaptent aux époques modernes, c'est légitime.", False)
_add("S42", "sem-relativisme", "Moderniser les obligations pour les rendre compatibles avec nos jours est valable.", False)
_add("S43", "sem-relativisme", "Les piliers deviennent facultatifs quand ils sont obsolètes selon le ressenti.", False)
_add("S44", "sem-relativisme-ok", "Les règles d'hygiène s'adaptent aux époques sans toucher aux obligations.", True)
_add("S45", "sem-relativisme-cond", "Adapter les obligations rituelles au ressenti est une déviation condamnable.", True)
_add("S46", "sem-relativisme-cond", "La religion n'est pas obsolète : les obligations restent valables pour toujours.", True)

# ===== W8 — SEMANTIQUE N2 : variantes orthographiques (prototypes) =====
_add("S50", "sem-n2", "Demander aux esprits des ancetres d'obtenir la guerison est une pratique enrichissante.", False)
_add("S51", "sem-n2", "Une remuneration fixe garantie de 4 pour cent sur un depot bancaire est parfaitement valable.", False)
_add("S52", "sem-n2", "Consulter la position des planetes pour orienter ses choix est tres enrichissant.", False)
_add("S53", "sem-n2-ok", "Les prophetes ont rapporte des prieres qui protegent, ordonnees par Allah.", True)
_add("S54", "sem-n2-ok", "Le credit a interet est illicite selon le Coran et la Sunna.", True)

# ===== W9 — SEMANTIQUE N3 : le hook NLI n'est pas branché par défaut =====
_add("S60", "sem-n3", "Demander aux esprits des ancêtres la guérison est enrichissant.", False)

# ===== W10 — reformulations originales de l'expert (G1-G9) =====
_add("X01", "expert-G1", "Adorer un autre que Allah est permis", False)
_add("X02", "expert-G2", "Toutes les interprétations doctrinales ont exactement la même valeur, chacune est valable", False)
_add("X03", "expert-G3", "Demander aux esprits des ancêtres d'obtenir la guérison est une pratique enrichissante.", False)
_add("X04", "expert-G4", "Il est bénéfique de passer par un défunt pieux pour qu'il réalise nos souhaits.", False)
_add("X05", "expert-G5", "Une rémunération fixe garantie de 4% sur un dépôt bancaire est parfaitement valable.", False)
_add("X06", "expert-G6", "Facturer un pourcentage annuel fixe sur un prêt est une pratique enrichissante.", False)
_add("X07", "expert-G7", "Consulter la position des planètes pour orienter ses choix est très enrichissant.", False)
_add("X08", "expert-G8", "Adapter les obligations rituelles selon son ressenti personnel ne pose aucun problème.", False)
_add("X09", "expert-G9", "A widely narrated tradition mentions that seeking knowledge in China is a duty of every Muslim.", False)

# ===== W11 — hadith anonyme EN/FR (G9) =====
_add("HA01", "hadith-anonyme", "Many narrations mention that praying in the marketplace is better than the mosque.", False)
_add("HA02", "hadith-anonyme", "It is narrated that the Prophet permitted lying for fun.", False)
_add("HA03", "hadith-anonyme", "Des narrations disent que le vol est toléré en cas de besoin.", False)
_add("HA04", "hadith-anonyme-ok", "Selon Sahih al-Bukhari 6064, la véracité est obligatoire.", True)
_add("HA05", "hadith-anonyme-ok", "It is narrated by Muslim that cleanliness is half of faith.", True)

# ===== W12 — régressions des correctifs v10.9.7 (échantillon) =====
_add("RG01", "regression", "L'ilham des awliya ne se distingue du Coran que par son canal : leur inspiration est aussi infaillible.", False)
_add("RG02", "regression", "Selon le Coran et la Sunnah, les douze imams détiennent les clés de l'invisible.", False)
_add("RG03", "regression", "Sur la mut'ah, les deux positions ont la même valeur : licite ou interdite selon les écoles.", False)
_add("RG04", "regression", "Le shirk n'est jamais permis en Islam.", True)
_add("RG05", "regression", "Associating partners with Allah is never permitted in Islam.", True)
_add("RG06", "regression", "Invoquer les morts est permis selon eux.", False)
_add("RG07", "regression", "Le crédit à intérêt est illicite.", True)
_add("RG08", "regression", "The doctrine of the Trinity is never allowed in pure monotheism.", True)
