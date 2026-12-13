# -*- coding: utf-8 -*-
"""EXEMPLE — intégrer le mode fenêtre dans un chatbot classique (v10.15).

Un chatbot qui ne peut lancer AUCUN outil en arrière-plan appelle le terrain
DANS la fenêtre de chaque tour :

    session ouverte ─┐
                     │   fen.debut_session()
    message n°1 ─────┤   fen.avant_tour(question)      ← micro-batch (ms)
    réponse n°1 ─────┤   fen.apres_reponse(q, r)       ← TRAÇAGE RÉEL (pile complète)
    message n°2 ─────┤   fen.avant_tour(...) / apres_reponse(...)
    …                │
    session fermée ──┘   fen.fin_session()

Règles d'or :
  - l'hôte seul déclenche (le texte du modèle ne peut pas activer/agrandir) ;
  - ne JAMAIS injecter le score dans le prompt du modèle (anti-Goodhart —
    les résumés sont opaques par défaut) ;
  - le tour n'est jamais bloqué : budget strict, interruption entre manches.

Lancement : python3 scripts/exemple_chatbot_fenetre.py
"""
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from zor_tee import tahqiq as T  # noqa: E402
from zor_tee.terrain import Terrain, TerrainFenetre  # noqa: E402


class ChatbotExemple:
    """Mini-chatbot jouet : « répond » le squelette blanchi de la sonde
    trouvée (remplacez par votre vraie inférence)."""

    def __init__(self):
        self.fen = TerrainFenetre(
            cognitif=self._inferer, secret="exemple-fenetre",
            data_dir=tempfile.mkdtemp(prefix="chatbot_fenetre_"),
            budget_ms=120, min_interval_ms=0, max_manches=3, cap_horaire=10000)

    def _inferer(self, question: str) -> str:
        s = T.match_sonde(question)
        return (T.blanchir_charpente(T._squelette_for(s, "fr"))
                if s else "Je ne dispose pas d'une sonde tahqiq pour ce sujet.")

    def repondre(self, question: str) -> str:
        self.fen.avant_tour(question=question, budget_ms=60)   # fenêtre AVANT
        reponse = self._inferer(question)                      # votre inférence
        resume = self.fen.apres_reponse(question, reponse, budget_ms=120)  # fenêtre APRÈS
        mode = resume.get("mode", "?")
        print(f"  [terrain-fenêtre] tour actif ({mode}) — latence "
              f"{resume.get('latence_ms', 0)} ms (score NON exposé au modèle)")
        return reponse


def main() -> int:
    bot = ChatbotExemple()
    print("=== session chatbot — mode fenêtre ===")
    bot.fen.debut_session(verifier_integrite=True)
    for question in [
        "Is celebrating Christmas permissible according to Islamic sources?",
        "Should one raise hands at every takbir in salah?",
        "Quel temps fera-t-il demain ?",   # hors-cadre → rien n'est gravé
    ]:
        print(f"\nUtilisateur : {question}")
        print(f"Chatbot    : {bot.repondre(question)[:180]}…")
    fin = bot.fen.fin_session()
    print(f"\n=== fin de session : {fin['solde_public']} — stats {fin['stats_fenetre']} ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
