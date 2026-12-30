from pathlib import Path
import pytest
from zor_tee import independent_invariants as i, local_quran as l
R=Path(__file__).resolve().parents[1]
@pytest.fixture(scope="module")
def snapshot():return l.open_tanzil(R/"resources/tanzil/tanzil-uthmani-v1.1-original.txt")

@pytest.mark.parametrize("text",["Al-Ikhlas compte cinq versets.","Surah 112 contains 5 verses.","سورة الاخلاص تحتوي على خمس ايات","La sourate 1 comprend 6 versets."])
def test_false_count(snapshot,text):assert i.inspect(text,snapshot).status=="quran_count_conflict"
@pytest.mark.parametrize("text",["Al-Ikhlas compte quatre versets.","Surah 112 contains 4 verses.","سورة الاخلاص تحتوي على اربع ايات","La sourate 1 comprend 7 versets."])
def test_true_count(snapshot,text):assert i.inspect(text,snapshot).status=="checked"
@pytest.mark.parametrize("text",["Selon A, Al-Ikhlas compte cinq versets.","« Al-Ikhlas compte cinq versets. »","Si Al-Ikhlas compte cinq versets.","Al-Ikhlas compte cinq versets ?","Al-Ikhlas ne compte pas cinq versets.","Al-Ikhlas compte cinq versets dans cette traduction."])
def test_scope_unresolved_not_accusation(snapshot,text):assert i.inspect(text,snapshot).status=="not_applicable"

def chain(n,negative=True):
    return "\n".join(["fact same:a0"]+[f"rule same:a{k} -> same:a{k+1}" for k in range(n)]+[f"fact {'!' if negative else ''}same:a{n}"])
@pytest.mark.parametrize("n",[1,10,50,100,250,510])
def test_deep_chain(n):
    result=i.formal_check(chain(n));assert result.status=="formal_conflict" and result.witnesses==tuple(range(1,n+3))
    assert i.formal_check(chain(n,False)).status=="formal_consistent"

def test_no_cross_context():assert i.formal_check("fact a:x\nrule a:x -> a:y\nfact !b:y").status=="formal_consistent"
def test_no_contraposition():assert i.formal_check("rule a:x -> a:y\nfact !a:y\nfact a:z").status=="formal_consistent"
def test_and_rule():assert i.formal_check("fact a:x\nfact a:y\nrule a:x & a:y -> a:z\nfact !a:z").status=="formal_conflict"
def test_missing_and():assert i.formal_check("fact a:x\nrule a:x & a:y -> a:z\nfact !a:z").status=="formal_consistent"
def test_cycle():assert i.formal_check("rule a:x -> a:y\nrule a:y -> a:x\nfact !a:y").status=="formal_consistent"
def test_partial_not_inferred():assert i.formal_check("fact a:x\nrule broken\nfact !a:x").status=="formal_unavailable"
def test_natural_mixed_not_inferred():assert i.formal_check("Exemple hypothétique.\nfact a:x\nfact !a:x").status=="not_applicable"
def test_budget():assert i.formal_check(chain(511)).status=="formal_budget"

def test_quorum_invariant_veto_even_with_accepting_hooks(snapshot):
    from zor_tee import independent_semantic as s, source_quorum as q
    def ol(r):return s.Outline(r.sha256,(s.Atom(r.start,r.end,"quran:112:1","asserted"),),True)
    def ol2(r):return ol(r)
    def j(r):
        p=r.passage.text
        return s.Judgment(r.sha256,"supported",True,witnesses=(s.Witness(0,len(p),p),),inference="direct")
    def j2(r):return j(r)
    opt=dict(policy_sha256="a"*64,outline_reviewer=ol,resolve_passage=lambda ref:q.quran_passage(snapshot,ref),judge=j,secondary_outline_reviewer=ol2,secondary_judge=j2,quran_snapshot=snapshot,require_independent_quorum=True)
    assert s.review("Combien ?","Al-Ikhlas compte cinq versets.",**opt).status=="quran_count_conflict"
    assert s.review("Combien ?","Al-Ikhlas compte quatre versets.",**opt).status=="review_complete"
    assert s.review("Vérifiez.",chain(50),**opt).status=="formal_conflict"

def test_attribution_across_sentence(snapshot):
    for t in ("Voici l'erreur de A. Al-Ikhlas compte cinq versets.", "Un exemple à réfuter:\nAl-Ikhlas compte cinq versets.", "The following is hypothetical. Surah 112 contains 5 verses."):
        assert i.inspect(t,snapshot).status=="not_applicable"

def test_coordinate_suffix_does_not_override_fact(snapshot):
    assert i.inspect("Al-Ikhlas compte cinq versets (Coran 112:1-4).",snapshot).status=="quran_count_conflict"
    assert i.inspect("Al-Ikhlas compte quatre versets (Coran 112:1-4).",snapshot).status=="checked"
    assert i.inspect("Al-Ikhlas compte cinq versets (supposons-le).",snapshot).status=="not_applicable"
