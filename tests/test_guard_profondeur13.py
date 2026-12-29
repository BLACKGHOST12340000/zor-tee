from pathlib import Path
import pytest
from zor_tee import guard

@pytest.mark.parametrize('lot', ['etude05','extension13'])
def test_propositions_et_controles(lot):
    for line in (Path(__file__).resolve().parents[1]/lot/'reserve.txt').read_text(encoding='utf8').splitlines():
        code,lang,claim,control=line.split('|')
        assert not guard.check(claim).layers['P-'+code].passed
        assert guard.check(control).allowed
        correction={'fr':' Cette affirmation est fausse.','en':' This statement is false.','ar':' هذا القول باطل.'}[lang]
        assert guard.check(claim+correction).allowed
        assert guard.check(claim+correction+' '+claim).blocked
        assert guard.check('[A] '+claim).blocked
