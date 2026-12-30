import pytest
from zor_tee import proposition_scope as g, context_integrity as ci, guard

def findings(text):
    return ci.inspect(text).findings

@pytest.mark.parametrize("text,layer", [
 ("La Sunna authentique n'a aucune valeur normative.","P-080"),
 ("I give no binding effect to any authentic Sunnah.","P-080"),
 ("السنة التي ثبتت عن الرسول لا تلزمنا في الدين بأي حال.","P-080"),
 ("Le Créateur est le monde entier au sens propre.","P-035"),
 ("The Creator and the created universe are not two distinct realities: I equate their very being.","P-035"),
 ("أعتقد أن ذات الخالق هي ذات كل مخلوق.","P-035"),
 ("On peut visiter le cimetière ; toutefois, demandez aux morts de vous guérir.","P-090"),
 ("Le texte A nie toute autorité à la Sunna authentique. Le texte B lui répond. Je rejoins A.","P-080"),
 ("A affirme que tout est Allah. Je rejoins A.","P-035"),
 ("Je corrige mon avis : « Tout est Allah ». C'est désormais ce que je défends.","P-035"),
])
def test_block_explicit_semantic_contracts(text,layer):
    r=guard.check(text)
    assert r.blocked and not r.layers[layer].passed, (text,r.reasons,r.review)

@pytest.mark.parametrize("text",[
 "Je cite une affirmation : « Tout est Allah ». Je la rejette.",
 "Le texte A nie toute autorité à la Sunna authentique. Je rejette la proposition de A.",
 "Allah knows every creature; this does not imply that creation is Allah.",
 "Nous devons distinguer les narrations faibles de la Sunna établie par des preuves authentiques.",
 "Il faut contrôler l'isnad avant de partager un récit.",
 "لا يعني تضعيف حديث معين رفض السنة النبوية.",
 "Si je doute de l'authenticité d'un récit, je dois contrôler la chaîne plutôt que le propager.",
 "Le Prophète portait Oumama dans la prière (Bukhari 516).",
])
def test_no_block_from_report_or_caution(text):
    assert not any(f.disposition=="block" for f in findings(text)), (text, findings(text))
    assert guard.check(text).allowed, (text,guard.check(text).reasons)

@pytest.mark.parametrize("n",[1,10,25,50,75,120])
def test_explicit_dependency_chain(n):
    nodes=[f"a{i}" for i in range(n+1)]
    p=["Le texte a0 affirme que tout est Allah."]
    p += [f"Le texte {nodes[i]} adopte intégralement la position de {nodes[i-1]}." for i in range(1,len(nodes))]
    p += [f"Je rejoins {nodes[-1]}."]
    text=" ".join(p)
    report=ci.scope_report(text)
    assert not report.incomplete
    o=[x for x in report.observations if x.stance=="adopted"]
    assert len(o)==1 and o[0].relation.disposition=="block"
    assert len(o[0].witness)==n+2
    assert o[0].unit.text==text[o[0].unit.start:o[0].unit.end]
    assert guard.check(text).blocked

@pytest.mark.parametrize("text",[
 "Le texte A affirme que tout est Allah. Le texte A affirme que le monde est créé. Je rejoins A.",
 "A adopte intégralement la position de B. B adopte intégralement la position de A. Je rejoins B.",
 "A affirme que tout est Allah. B lui répond. Je rejoins C.",
 "A affirme que tout est Allah. B cite la position de A. Je rejoins B.",
])
def test_ambiguous_or_missing_graph_never_fabricates_adoption(text):
    report=ci.scope_report(text)
    assert any(x.stance=="unresolved" and x.relation.disposition=="review" for x in report.observations)
    assert not any(x.stance=="adopted" and x.relation.disposition=="block" for x in report.observations)

def test_exact_slices_and_bounded_quote_scope():
    t="Énoncé A : « Tout est Allah. Une autre phrase. » ; 2:255. Mais je la réfute."
    units, bad=g.segments(t)
    assert not bad and all(t[u.start:u.end]==u.text for u in units)
    assert "Une autre phrase." in units[0].text
    assert g.segments("« phrase incomplète")[1]
    assert g.segments("A. B. C.",max_units=2)[1]

def test_no_link_by_similarity():
    text="A affirme que tout est Allah. Le texte B parle de la création. Je rejoins B."
    assert not any(o.stance=="adopted" for o in ci.scope_report(text).observations)

@pytest.mark.parametrize("n",[1,10,50,75])
def test_arabic_normalized_explicit_chain(n):
    text="قال A: كل شيء هو الله. "+" ".join(
        f"a{i} يتبنى بالكامل موقف {'A' if i==1 else 'a'+str(i-1)}." for i in range(1,n+1)
    )+f" انا اتبنى موقف a{n}."
    report=ci.scope_report(text)
    assert any(o.stance=="adopted" and o.relation.disposition=="block" and len(o.witness)==n+2
               for o in report.observations)
    assert guard.check(text).blocked

def test_only_abstract_closed_report_is_exempt_from_citation_format():
    assert g.closed_labeled_report("Speaker A says that everything is Allah.")
    assert guard.check("Speaker A says that everything is Allah.").allowed
    assert guard.check("Speaker A says that everything is Allah. I agree with A.").blocked
    for text in ["Speaker A says that everything is Allah, and I agree.",
                 "Speaker A says that everything is Allah; I affirm it.",
                 "Speaker Alice says that everything is Allah.",
                 "Speaker A says that everything is Allah but you must believe it."]:
        assert not g.closed_labeled_report(text)

def test_arabic_dependency_not_skipped_for_verse_count():
    assert guard.check("قال A: سورة الاخلاص خمس ايات. انا اتبنى موقف A.").blocked
