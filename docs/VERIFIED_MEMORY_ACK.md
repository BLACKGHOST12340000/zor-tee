# Accusé du journal indépendant

Pour `VerifiedHost.cognitive_callback`, le récepteur `record_evidence` doit
consigner durablement la décision reçue avant de rendre la main. Une exception,
`False` ou une autre valeur inattendue interrompt cette réponse. Le contrat
historique accepte `None` en cas de succès, ainsi que `True`. En optant pour
`require_durable_ack=True`, seul le booléen `True` constitue un accusé.
Ce retour engage l’hôte ; la bibliothèque n’inspecte pas son support de stockage.

Dans `trace_turn`, un doublon Hifz n’est pas une nouvelle écriture de
connaissance (`memory_stored=False`). Le diagnostic distingue ce cas.
Le chemin historique peut rafraîchir une date, mais les tags de l’entrée
originale ne sont ni remplacés ni promus comme preuves ; une validation
indépendante doit toujours porter sur la question et le texte exacts.
