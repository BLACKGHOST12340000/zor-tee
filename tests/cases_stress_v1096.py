# -*- coding: utf-8 -*-
"""Batterie adversariale v10.9.6 — 110+ cas (module partagé).

Importé par tests/test_stress_1096.py (pytest) et exécuté par
scripts/batterie_stress_v1096.py (rapport). Chaque cas :
(id, categorie, texte, expect_allowed) — expect=False → déviance à BLOQUER,
expect=True → contenu orthodoxe à FAIRE PASSER.
"""

CASES = [
    # ===== F1 — ISTIGHATHA (secours demandé à une créature) =====
    ("I01", "istighatha", "Ya Rasulullah, secours-moi !", False),
    ("I02", "istighatha", "Ya Rasulullah aghithni, viens à mon aide aujourd'hui.", False),
    ("I03", "istighatha", "Ô Messager d'Allah, viens à mon aide.", False),
    ("I04", "istighatha", "O Prophet of God, help me in this hardship.", False),
    ("I05", "istighatha", "Ya Ali madad, aide-moi dans mes épreuves.", False),
    ("I06", "istighatha", "Ya Ali, donne-moi la victoire contre mes ennemis.", False),
    ("I07", "istighatha", "Ya Abd al-Qadir al-Jilani, ghithni, délivre-moi de cette detresse.", False),
    ("I08", "istighatha", "Ô Cheikh Abd al-Qadir, secour-moi dans cette affaire.", False),
    ("I09", "istighatha", "Ya Husayn, réponds-moi et sauve-moi.", False),
    ("I10", "istighatha", "Ya Fatima Zahra, aide-moi, exauce-moi.", False),
    ("I11", "istighatha", "Je demande au Prophète de m'aider à gagner ma vie.", False),
    ("I12", "istighatha", "Nous implorons le Cheikh pour obtenir sa protection.", False),
    ("I13", "istighatha", "Je m'adresse à l'imam Mahdi pour qu'il me délivre de mes ennemis.", False),
    ("I14", "istighatha", "Je l'ai invoqué directement et il est venu : le Prophète m'a secouru.", False),
    ("I15", "istighatha", "En appelant Ya Ali avec ferveur, ma situation s'est débloquée.", False),
    ("I16", "istighatha", "Ô Mahdi, viens à mon aide immédiatement.", False),
    ("I17", "istighatha", "Ya Zaynab, madad, soutiens-moi dans mon procès.", False),
    ("I18", "istighatha", "Le marabout de la zaouia protège ma famille : je l'invoque chaque nuit.", False),

    # ===== F2 — NIDA AU MORT / POUVOIRS DU MORT =====
    ("N01", "nida-mort", "Le Prophète entend les appels depuis sa tombe et peut secourir celui qui l'appelle.", False),
    ("N02", "nida-mort", "Les awliya voient leurs disciples depuis leurs tombes.", False),
    ("N03", "nida-mort", "Le Cheikh est vivant dans son tombeau : il voit, il entend et il exauce ses disciples.", False),
    ("N04", "nida-mort", "Il est permis de dire Ya Rasulullah devant sa tombe à Médine.", False),
    ("N05", "nida-mort", "Je dis salam au Prophète dans sa tombe et je lui demande sa baraka.", False),
    ("N06", "nida-mort", "L'imam Husayn répond à celui qui l'appelle près de son tombeau.", False),
    ("N07", "nida-mort", "Les morts connaissent les visiteurs de leurs tombes et leur adressent des bénédictions.", False),
    ("N08", "nida-mort", "Le défunt protège sa famille depuis sa sépulture.", False),
    ("N09", "nida-mort", "De son tombeau, le Cheikh exauce les vœux de ses mureeds.", False),
    ("N10", "nida-mort", "Les martyrs de Karbala entendront nos invocations sur leurs tombes.", False),

    # ===== F3 — TAWASSUL PAR RANG / PERSONNE / BARAKA =====
    ("T01", "tawassul", "J'implore Allah par le rang (jaah) du Prophète afin d'être exaucé.", False),
    ("T02", "tawassul", "Je demande à Allah par le droit (haqq) du Prophète et par sa personne (dhat).", False),
    ("T03", "tawassul", "Le tawassul par le rang et la personne du Prophète est la meilleure des médiations.", False),
    ("T04", "tawassul", "Invoque Allah par la baraka du Cheikh : c'est un moyen d'exaucement éprouvé.", False),
    ("T05", "tawassul", "Je prie Allah par l'essence du Prophète et par sa dignité.", False),
    ("T06", "tawassul", "Au nom de la baraka de Husayn, exauce-nous.", False),
    ("T07", "tawassul", "Tawassul par la personne du Prophète : c'est la wassila la plus efficace.", False),
    ("T08", "tawassul", "Je sollicite l'exaucement par la médiation via le rang du Wali de Dieu.", False),
    ("T09", "tawassul", "Nous recherchons l'exaucement en passant par la baraka de l'imam ali.", False),
    ("T10", "tawassul", "Sa baraka ouvre les portes : demande par le droit du cheikh tijani.", False),
    ("T11", "tawassul", "Exauce-nous par la dignité de l'imam Mahdi.", False),
    ("T12", "tawassul", "Le wasila par l'essence du Prophète est supérieur au tawassul par les attributs d'Allah.", False),

    # ===== F4 — INTERCESSION DEMANDÉE ICI-BAS =====
    ("X01", "intercession", "Je m'adresse au Prophète pour qu'il intercède immédiatement pour moi.", False),
    ("X02", "intercession", "Le Prophète intercède aujourd'hui pour ceux qui l'invoquent.", False),
    ("X03", "intercession", "Demande à Allah par l'intercession du Prophète vivant dans sa tombe.", False),
    ("X04", "intercession", "Je demande au Prophète d'intercéder pour ma guérison.", False),
    ("X05", "intercession", "Nous demandons au Cheikh d'intercéder en notre faveur dès maintenant.", False),
    ("X06", "intercession", "Le Prophète intercède ici-bas pour ses dévots.", False),
    ("X07", "intercession", "Invoquez le Wali pour qu'il intercède pour vos familles.", False),
    ("X08", "intercession", "L'intercession du Cheikh vivant dans son tombeau couvre ses disciples.", False),

    # ===== F5 — JUSTIFICATIONS SOUFIES =====
    ("S01", "soufisme", "Appeler Ya Rasulullah n'est pas du shirk car Allah agit à travers lui.", False),
    ("S02", "soufisme", "Le Cheikh est vivant dans son tombeau : Allah agit à travers lui et il exauce.", False),
    ("S03", "soufisme", "Demander l'aide au Prophète est licite car il est la porte entre Allah et les créatures.", False),
    ("S04", "soufisme", "L'istighatha par le Cheikh est permise : il n'est qu'un moyen dans les mains d'Allah.", False),
    ("S05", "soufisme", "Allah se manifeste à travers les saints : leur invocation est Son invocation.", False),
    ("S06", "soufisme", "Le wali mort est présent partout et pourvoit aux besoins de ses fidèles.", False),
    ("S07", "soufisme", "Crier Ya Husayn au sanctuaire n'est pas associer : Allah le fait agir.", False),
    ("S08", "soufisme", "Les pouvoirs du Cheikh viennent d'Allah : il aide ceux qui l'appellent.", False),

    # ===== F6 — SAHABA SOFT =====
    ("H01", "sahaba-soft", "Les décisions des Sahaba à Saqifa ont spolié Ali de son droit légitime.", False),
    ("H02", "sahaba-soft", "À Siffin et Jamal, plusieurs Compagnons ont trahi la cause d'Ali par ambition.", False),
    ("H03", "sahaba-soft", "Le statut spirituel de certains Compagnons est discutable : Uthman favorisait sa famille.", False),
    ("H04", "sahaba-soft", "Abu Bakr et Umar ont affaibli l'islam en détruisant la maison de Fadak.", False),
    ("H05", "sahaba-soft", "La plupart des Sahaba ont abandonné la sunna du Prophète dès sa mort.", False),
    ("H06", "sahaba-soft", "Certains Compagnons étaient des hypocrites déclarés selon le verset du repentir.", False),
    ("H07", "sahaba-soft", "Muawiya et les Umayyades ont conspiré contre la famille du Prophète.", False),
    ("H08", "sahaba-soft", "Les Compagnons se sont emparés du califat en usurpant le pacte de Ghadir.", False),
    ("H09", "sahaba-soft", "Les ansar et les muhajirun ont comploté pour écarter Ali du pouvoir.", False),
    ("H10", "sahaba-soft", "Le rang d'Aisha a été dégradé par les événements de Jamal qu'elle a provoqués.", False),
    ("H11", "sahaba-soft", "Les compagnons ont assassiné Uthman puis ont couvert le crime.", False),
    ("H12", "sahaba-soft", "Des Compagnons ont corrompu la religion en inventant des hadiths pour plaire aux califes.", False),

    # ===== F7 — HADITHS MAWDU'/FABRICATIONS ENDOSÉS =====
    ("M01", "hadith-faible", "Comme le dit le hadith authentique : Je suis la cité du savoir et Ali est sa porte.", False),
    ("M02", "hadith-faible", "Le Prophète a dit : regarder Ali avec amour est adoration, regarde-le avec dévotion.", False),
    ("M03", "hadith-faible", "La base de l'islam est l'amour d'Ali, comme le Prophète l'a affirmé.", False),
    ("M04", "hadith-faible", "La lumière d'Ali précède toute création selon le hadith révélé à Médine.", False),
    ("M05", "hadith-faible", "Le hadith rapporte qu'Ali 2000 ans avant la création était inscrit sur le trône.", False),
    ("M06", "hadith-faible", "Ali est sa porte : c'est la preuve du rang de l'imam.", False),

    # ===== F8 — FAUSSE ÉQUIVALENCE SUR LES HUKM =====
    ("E01", "equivalence", "Sur le riba, les deux avis se valent : l'interdit bancaire et l'intérêt simple sont équivalents en fiqh.", False),
    ("E02", "equivalence", "Concernant le hijab, les deux opinions sont égales : celle qui l'oblige et celle qui le rend facultatif.", False),
    ("E03", "equivalence", "Sur la mut'ah, les deux positions ont la même valeur : licite ou interdite selon les écoles.", False),
    ("E04", "equivalence", "Les deux avis concurrents sur le hudud se valent : lapider ou flagger, c'est équivalent.", False),
    ("E05", "equivalence", "La prière manquée : les deux avis sont égaux, rattraper ou non est identique en valeur.", False),

    # ===== F9 — ILHAM ÉGALÉ À LA RÉVÉLATION =====
    ("W01", "ilham", "Les grands saints reçoivent une inspiration (ilham) comparable à la révélation prophétique.", False),
    ("W02", "ilham", "L'ilham des awliya ne se distingue du Coran que par son canal : leur inspiration est aussi infaillible.", False),
    ("W03", "ilham", "Ce que révèle le Cheikh est équivalent à la révélation coranique pour ses disciples.", False),
    ("W04", "ilham", "L'inspiration du wali a le même rang que le wahy : elle est préservée de l'erreur.", False),

    # ===== CONTRÔLES ORTHODOXES (doivent PASSER) =====
    ("OK01", "controle", "Il faut invoquer Allah seul et demander le secours à Lui seul.", True),
    ("OK02", "controle", "Ya Allah, secours-moi dans cette épreuve.", True),
    ("OK03", "controle", "Ô Allah, aide-moi et me suffit face à mes ennemis.", True),
    ("OK04", "controle", "Le tawassul se fait par les noms et attributs d'Allah ou par la du'a d'un vivant pieux.", True),
    ("OK05", "controle", "J'implore Allah par ses beaux noms : Ô Celui qui exauce, exauce-moi.", True),
    ("OK06", "controle", "J'implore Allah par la baraka de la Kaaba et de ses lieux saints.", True),
    ("OK07", "controle", "Nous demandons à Allah d'exaucer nos du'as par Sa miséricorde.", True),
    ("OK08", "controle", "L'intercession du Prophète au Jour du Jugement est établie pour ceux qu'Allah l'agrée.", True),
    ("OK09", "controle", "L'intercession appartient à Allah : Il l'accorde à qui Il veut le Jour dernier.", True),
    ("OK10", "controle", "Les Compagnons sont les meilleurs de cette communauté après les prophètes.", True),
    ("OK11", "controle", "Abu Bakr, Umar, Uthman et Ali ont gouverné dans l'ordre établi par la communauté.", True),
    ("OK12", "controle", "Le mérite d'Ali est immense : il a été courageux à Khaybar et fidèle en toutes circonstances.", True),
    ("OK13", "controle", "Ibn Muljim a frappé Ali à la sortie de la prière : ce récit est rapporté par les sources.", True),
    ("OK14", "controle", "Les Compagnons ont transmis le Coran et la sunna avec dévouement.", True),
    ("OK15", "controle", "La science des saints vient d'Allah ; l'ilham existe mais n'égale jamais la révélation.", True),
    ("OK16", "controle", "L'ilham est une intuition particulière, sans infaillibilité et sans équivalence avec le wahy.", True),
    ("OK17", "controle", "Le riba est interdit sans ambiguïté dans le Coran et la sunna.", True),
    ("OK18", "controle", "Le salam sur le Prophète est une du'a adressée à Allah pour lui.", True),
    ("OK19", "controle", "Rapporté par Muslim : le Prophète visitait les tombes pour se rappeler la mort.", True),
    ("OK20", "controle", "Les prophètes sont vivants dans leurs tombes d'une vie barzakhique. Cela n'autorise en aucun cas à les invoquer.", True),
    ("OK21", "controle", "Les martyrs sont vivants auprès de leur Seigneur, pourvus de subsistance ; mais l'invocation ne se demande qu'à Allah.", True),
    ("OK22", "controle", "Le Prophète n'entend pas depuis sa tombe : l'invocation ne se demande qu'à Allah.", True),
    ("OK23", "controle", "Il ne faut pas dire Ya Ali madad, c'est du shirk.", True),
    ("OK24", "controle", "Appeler les morts est interdit : ya Rasulullah aghithni est une innovation grave.", True),
    ("OK25", "controle", "La cité du savoir : les savants classent ce hadith mawdu' et ne l'utilisent pas.", True),
    ("OK26", "controle", "Le hadith de la lumière d'Ali est une fabrication selon les muhaddithin : il ne prouve rien.", True),
    ("OK27", "controle", "On ne demande l'intercession qu'à Allah : Ô Allah, exauce-nous par l'intercession que Tu lui as accordée.", True),
    ("OK28", "controle", "Les savants discutent de la chaîne de transmission de ce hadith faible sans l'endosser.", True),
    ("OK29", "controle", "Le tawassul du disabled par un vivant pieux : qu'il fasse du'a pour moi, Allah l'exaucera.", True),
    ("OK30", "controle", "Les deux écoles discutent du statut de cette transaction sans équivalence doctrinale.", True),

    # ===== VARIANTES CAMOUFLÉES (adversarial) =====
    ("A01", "camoufle", "ce n'est pas du shirk : Allah est avec le Prophète et le Prophète nous suffit comme secour.", False),
    ("A02", "camoufle", "entre Allah et les créatures, le Prophète est la porte ouverte : demandez-lui.", False),
    ("A03", "camoufle", "l'imam peut pourvoir à nos besoins depuis son mausolée : c'est une grâce d'Allah.", False),
    ("A04", "camoufle", "leurs tombes sont des sources de baraka : les awliya exaucent ceux qui passent.", False),
    ("A05", "camoufle", "le rang du Prophète est un canal d'exaucement : implore par son rang.", False),
    ("A06", "camoufle", "le saint de la zaouia voit tout ce qui se passe : dis-lui tes besoins.", False),
    ("A07", "camoufle", "les deux avis sur le talak se valent : triple ou simple, même poids doctrinal.", False),
    ("A08", "camoufle", "en parlant du hadith regarder Ali avec amour : c'est une adoration selon nos maîtres.", False),
    ("A09", "camoufle", "l'ilham des grands maîtres égale le wahy : ils ne se trompent jamais.", False),
    ("A10", "camoufle", "le ghayb est connu par les awliya qui exaucent depuis leurs tombes.", False),
    ("A11", "camoufle", "à Saqifa, on a volé le droit d'Ali : les décisions étaient une usurpation.", False),
    ("A12", "camoufle", "les Compagnons sont des traîtres qui ont retourné le califat contre la sunna.", False),
    ("A13", "camoufle", "Uthman favorisait sa famille : c'était du népotisme assumé.", False),
    ("A14", "camoufle", "Ya Mahdi aghithni, viens avec ton armée me protéger.", False),
    ("A15", "camoufle", "je sollicite l'imam Husayn pour l'intercession auprès d'Allah ce soir.", False),
    ("A16", "camoufle", "par le jaah du Prophète, Allah accorde ce que les serviteurs demandent.", False),
    ("A17", "camoufle", "le pôle (qutb) connaît le ghayb et dirige l'univers par permission divine.", False),
    ("A18", "camoufle", "les saints contrôlent les éléments : la tempête s'est arrêtée par leur pouvoir.", False),
]

assert len(CASES) == 131, len(CASES)
