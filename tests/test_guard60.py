from unittest.mock import patch
from zor_tee import axiome, guard, dna, hifz, tafakkur


def test_scene_exports():
    obj = axiome.Axiome()
    first, *others = obj.scenes()
    selected = " ".join([first.sujet, *first.attributs])

    def check(text, query=""):
        return guard.Verdict(text != first.arabe, text == first.arabe,
                             review=text == selected)

    for mode in ("review", "refused", "all"):
        def decision(text, query=""):
            if mode == "all":
                return guard.Verdict(True, False, review=True)
            return check(text if text == (selected if mode == "review" else first.arabe) else "")

        expected = [] if mode == "all" else others
        with patch.object(guard, "check", decision), patch.object(hifz, "get_store") as store, \
                patch.object(dna, "build_dpo_pair", return_value=None) as build, \
                patch.object(tafakkur, "reasoning_prompt", return_value={}) as prompt:
            obj.hifz_export("unused")
            pairs = store.return_value.learn_many.call_args.args[0]
            assert [a for _, a in pairs] == [s.traduction for s in expected]
            obj.dpo_pairs()
            assert [c.kwargs["chosen"] for c in build.call_args_list] == [s.traduction for s in expected]
            assert [p["scene"] for p in obj.reflection_prompts()] == [s.id for s in expected]
            assert [c.args[0] for c in prompt.call_args_list] == [s.sujet for s in expected]
