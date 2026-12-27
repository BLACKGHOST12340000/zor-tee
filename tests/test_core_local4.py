"""Local.4 differential and invalidation tests. Synthetic inputs only."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
import re
import pytest
from zor_tee import guard as g, tawhid, mizan as m


@pytest.mark.parametrize("n",[0,1,382,383,384,385,386,512,8192,24000])
def test_exact_hits_and_order(n):
    terms=["VOYANT","associé","توحيد","voyant","absent"]
    for end in ("voyant","associé","توحيد","voyante","وحي"):
        text=g._normalize(("z"*n+" "+end)[-max(n,1):])
        expected=tuple(g._normalize(t) for t in terms if g._term_in_text_impl(g._normalize(t),text))
        assert tuple(g._lexical_hits(terms,text))==expected
        assert tuple(g._lexical_hits(terms[::-1],text))==expected[::-1]


def test_no_prefix_reuse_or_long_retention():
    terms = ["foi","livre"]
    text="a "*192+"livre"
    before=g._lexical_hits_short.cache_info()
    assert tuple(g._lexical_hits(terms,text))==("livre",)
    assert tuple(g._lexical_hits(terms,text[:-5]+"foi"))==("foi",)
    assert before==g._lexical_hits_short.cache_info()
    assert g._pattern_seen(re.compile("foi"), "foi")
    assert not g._pattern_seen(re.compile("Foi"), "foi")
    assert g._pattern_seen(re.compile("Foi",re.I), "foi")


def test_content_change_not_identity():
    terms=["livre"]
    assert tuple(g._lexical_hits(terms,"livre"))==("livre",)
    terms[0]="science"
    assert not tuple(g._lexical_hits(terms,"livre"))
    rules=[re.compile("test")]
    assert g._any_pattern(rules,"test")
    rules[0]=re.compile("other")
    assert not g._any_pattern(rules,"test")


def test_parallel_bounded():
    def check(i):
        t=f"texte {i} foi"
        assert g._pattern_seen(re.compile("foi$"), t)
        assert tuple(g._lexical_hits(["foi"],t))==("foi",)
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(check,range(10000)))
    for fn in (g._pattern_seen_short,g._any_pattern_short,g._lexical_hits_short,g._lexicon_norm):
        assert fn.cache_info().currsize<=fn.cache_info().maxsize


@pytest.mark.parametrize("i",[0,1,2])
def test_long_tail_and_hot_cache(i):
    paragraphs=["Une notice figure dans le catalogue de la bibliothèque. "*190]*2
    paragraphs.insert(i," On peut associer des partenaires avec Allah. ")
    bad="".join(paragraphs)
    good=bad.replace(paragraphs[i]," ")
    expected=asdict(g.check(bad,"shirk"))
    assert expected["blocked"]
    assert g.check(good,"shirk").allowed
    assert asdict(g.check(bad,"shirk"))==expected


def test_integrity_repeated_and_failure(monkeypatch):
    count=[]
    orig=g.check
    def spy(text,query):
        count.append(text)
        return orig(text,query)
    with monkeypatch.context() as ctx:
        ctx.setattr(g,"check",spy)
        first=tawhid.verify_integrity()
        assert first["ok"]
        n=len(count)
        assert n==first["guard_texts_checked"] and n>0
        assert tawhid.verify_integrity()["ok"] and count[:n]==count[n:]
        ctx.setattr(g,"check",lambda *a,**k: g.Verdict(allowed=False,blocked=True,reasons=["test"]))
        failed=tawhid.verify_integrity()
        assert not failed["ok"] and failed["guard_failures"]
    assert tawhid.verify_integrity()["ok"]


def test_all_four_integrity_checks(monkeypatch):
    import test_host_publication as t
    e,_=m.decode_plan((m.Path(m.__file__).parents[2]/"mizan/universel.json").read_bytes())
    orig=tawhid.verify_integrity
    calls=[]
    def observe():
        calls.append(1)
        return orig()
    monkeypatch.setattr(tawhid,"verify_integrity",observe)
    opts=dict(manifest=t.SAMPLES["declared_all"],outline_reviewer=t.outline,
              resolve_passage=t.PASSAGES.get,judge=t.judge,propose=t.forbidden,coverage_review=lambda q,a:a==t.EXPECTED,
              language_review=lambda q,a,lang:lang=="fr")
    result=m.respond(e,m.Settings(512,.2),t.Q,enabled=True,review=opts,count_tokens=lambda *_:500,
                     generate=lambda req:m.Completion(t.EXPECTED,90,"stop",req.request_id))
    assert result.action=="kept" and result.text==t.EXPECTED and len(calls)==4

