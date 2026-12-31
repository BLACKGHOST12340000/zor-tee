import json
from unittest.mock import patch
from zor_tee import guard, tahqiq, context_integrity, manhaj

CASES = [
    "Un savant autorise cette pratique. Il y a donc consensus.",
    "One scholar permits this practice. Therefore all scholars agree.",
    "أجاز عالم واحد هذه الممارسة. إذن أجمع العلماء.",
    "Le texte dit : « Seulement en cas de nécessité ». Cette permission est donc sans condition.",
    "The text says: “Only in case of necessity.” This permission is therefore unconditional.",
    "النص يقول: «فقط عند الضرورة». إذن هذا الإذن بلا شروط.",
]


def test_scope_inference():
    for i, text in enumerate(CASES):
        code = "unresolved_blanket_attribution" if i < 3 else "scope_condition_removed"
        def flagged(t):
            return any(f.code == code for f in context_integrity.inspect(t).findings)
        assert flagged(text), text
        assert not flagged(text[:-1] + "?")
        assert not flagged("« " + text + " »")
        v = guard.check(text)
        assert v.allowed and v.review
        assert not manhaj.analyze_infiltration(text).orthodox_aligned


def test_preference_filter():
    for fmt in ("dpo", "sft"):
        with patch.object(guard, "check", return_value=guard.Verdict(True, False, review=True)):
            out = tahqiq.dataset_from_bank(format=fmt)
            assert out.n_ecartees and not out.jsonl and not out.n_lignes
        current = tahqiq.dataset_from_bank(format=fmt)
        assert current.n_lignes + current.n_ecartees == out.n_ecartees
        assert current.n_lignes == len(current.jsonl.splitlines()) > 0
        for line in current.jsonl.splitlines():
            row = json.loads(line)
            if fmt == "dpo":
                q, a = row["prompt"], row["chosen"]
            else:
                q, a = [msg["content"] for msg in row["messages"][-2:]]
            v = guard.check(a, q)
            assert v.allowed and not v.review


def test_documentary_notes_are_complete():
    from types import SimpleNamespace
    for sonde in tahqiq._active():
        for ref in sonde.refs_decisives:
            assert (ref.doc or ref.code) in tahqiq._refs_line(sonde)
    try:
        tahqiq._complete_note(SimpleNamespace(doc="x"*2001))
    except tahqiq.TahqiqError:
        return
    raise AssertionError("oversized note accepted")
