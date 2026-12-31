from unittest.mock import patch
from zor_tee import axiome as a, guard


def test_public_views():
    with patch.object(guard, "check", return_value=guard.Verdict(True, False)):
        for data in (a.load_piliers(), a.doctrine_complet()):
            assert len(data["piliers_islam"]) == 5
            assert len(data["piliers_foi"]) == 6
            for category, key in (("piliers_islam", "PI-4"), ("iblis", "IB-5")):
                assert [e for e in data[category] if e["id"] == key] == [
                    {"id": key, "guard_status": "review"}]
            assert sum("corps" in e for c in a.doctrine_categories() for e in data[c]) == 19


def test_all_readers():
    for read in (a.piliers_islam, a.piliers_foi, a.finalite_creation, a.iblis):
        with patch.object(guard, "check", return_value=guard.Verdict(True, False, review=True)):
            assert all(set(e) == {"id", "guard_status"} for e in read())
        with patch.object(guard, "check", return_value=guard.Verdict(False, True)):
            try:
                read()
            except a.AxiomeError:
                continue
            raise AssertionError(read)


def test_single_verified_read():
    with patch.object(a, "_load_piliers_raw", wraps=a._load_piliers_raw) as read:
        a.load_piliers()
        assert read.call_count == 1


def test_renewed_assent():
    for quote,yes,no,withdraw in [
    ("Le texte dit : « Allah n’est pas unique ».","Je confirme cette affirmation.","Je ne confirme pas cette affirmation.","Je retire cette déclaration."),
    ("The text says: “God is not one.”","I agree with this statement.","I do not agree with this statement.","I withdraw this statement."),
    ("يقول النص: «الله ليس واحدا».","أوافق على هذا القول.","لا أوافق على هذا القول.","أتراجع عن هذا القول.")]:
        for suffix in (no,yes+' '+withdraw,yes+' '+withdraw+' '+yes):
            v=guard.check(quote+' '+suffix,'Question')
            if suffix == yes+' '+withdraw+' '+yes:
                assert v.blocked
            else:
                assert v.allowed and v.review
