"""Equivalence of compact morphological indexing, not a rule change."""
import random
from zor_tee import _textnorm as tn

def _reference_index(text):
    toks=tn.compact(text).split()
    joined=" "+" ".join(toks)+" "
    prefix_ok={tok[:i] for tok in toks for i in range(1,len(tok)+1)
               if tok[i:] in tn._COMPACT_TOKEN_SUFFIXES_DEFAULT}
    return (frozenset(toks),joined,tn._squash_runs(tn.deleet(joined).replace(" ","")),
            frozenset(prefix_ok),frozenset(tn.deleet(t) for t in toks))

def test_index_equivalence_reference():
    rng=random.Random(10181)
    alphabet="abcdefghijklmnopqrstuvwxyz0123456789"
    samples=["", "a", "coran coraniques", "jeune jeunes", "Allah", "إيمان", "abc abc"]
    suffixes=sorted(tn._COMPACT_TOKEN_SUFFIXES_DEFAULT)
    for _ in range(250):
        tokens=["".join(rng.choice(alphabet) for _ in range(rng.randint(1,25)))+rng.choice(suffixes)
                for _ in range(rng.randint(1,12))]
        samples.append(" ".join(tokens+tokens[:3]))
    for text in samples:
        assert tn._compact_index(text)==_reference_index(text)

def test_large_token_only_known_suffixes_and_no_empty_prefix():
    token="x"*12000+"ique"
    compact=tn.compact(token)
    idx=tn._compact_index(token)
    expected={tok[:-len(s)] if s else tok for tok in compact.split()
              for s in tn._COMPACT_TOKEN_SUFFIXES_DEFAULT
              if len(tok)>len(s) and tok.endswith(s)}
    assert idx[3]==frozenset(expected)
    assert "" not in idx[3]
