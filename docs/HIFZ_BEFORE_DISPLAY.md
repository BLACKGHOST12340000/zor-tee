# Hifz : un brouillon rappelé, pas une preuve

Le chemin hôte facultatif `zor_tee.host_hifz_publication.decide_hifz_display` lit une mémoire déjà ouverte via `store.peek(question)`, sans compter les consultations, modifier le magasin ou apprendre automatiquement. Il ne réutilise ni le score de proximité ni les références indicatives issues de M10 comme preuves. Le texte rappelé reste un brouillon privé, même si la ressemblance est de 1,0.

Appelez cette fonction **avant** tout envoi. Donnez-lui les fonctions hôte de plan revu, résolution du passage exact, fidélité, proposition de correction et contrôle indépendant de portée (`coverage_review(question, texte_final)`). Le plan et le juge portent sur la **question actuelle**, pas sur celle de l'ancienne fiche. Une proposition de correction repasse par une revue de l'ensemble du texte et par le même contrôle de portée. Une réserve ou un verdict non confirmé ne rend pas le brouillon publiable.

N'envoyez que `decision.text` (s'il existe), jamais `store.answer()`, `store.lookup()` ou `store.peek()` directement au navigateur. Absence, conflit, erreur ou intégration indisponible ne délivrent aucun candidat. Une revue peut renvoyer le message de repli générique du pilote. Pour proposer un autre texte, repartez d'un brouillon neuf et d'une revue indépendante ; n'utilisez pas le texte rappelé comme réponse de secours.

L'ancienne API Hifz reste disponible pour compatibilité ; elle ne prouve ni la fidélité à une source, ni la portée de la réponse pour un autre tour. Un manifeste correct ne prouve pas davantage que l'intégration est branchée sur un chat.
