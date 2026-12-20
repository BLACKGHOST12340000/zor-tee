import hashlib
import json
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from zor_tee.claim_review import ClaimFinding, ClaimSpan
from zor_tee.host_onboarding import SAMPLES
from zor_tee.host_publication import decide_display
from zor_tee.local_hadith import open_reviewed_hadith
from zor_tee.source_fidelity import FidelityState
from zor_tee.targeted_revision import ReviewedOutline

B = "bukhari:6114"
M = "muslim:2699a"
# Limited excerpts for the assertions in this bench, not a bundled corpus.
ROWS = [
    dict(reference=B, edition="Sahih al-Bukhari, numérotation Sunnah.com",
         source_id="sahih-bukhari", locator="https://sunnah.com/bukhari:6114",
         text="عَنْ أَبِي هُرَيْرَةَ … إِنَّمَا الشَّدِيدُ الَّذِي يَمْلِكُ نَفْسَهُ عِنْدَ الْغَضَبِ"),
    dict(reference=M, edition="Sahih Muslim, numérotation Sunnah.com",
         source_id="sahih-muslim", locator="https://sunnah.com/muslim:2699a",
         text="يَلْتَمِسُ فِيهِ عِلْمًا سَهَّلَ اللَّهُ لَهُ بِهِ طَرِيقًا إِلَى الْجَنَّةِ … "
              "يَتْلُونَ كِتَابَ اللَّهِ وَيَتَدَارَسُونَهُ بَيْنَهُمْ"),
]
CASES = [
    (B, "Qui rapporte le hadith sur la maîtrise de la colère et quel est son sens ?",
     "Al-Bukhārī 6114 est rapporté par Ibn ʿUmar et fait l’éloge de la domination.",
     "Al-Bukhārī 6114 est rapporté par Abū Hurayra et décrit la maîtrise de soi dans la colère.",
     "", "يَمْلِكُ نَفْسَهُ"),
    (M, "Que distingue ce hadith sur la recherche du savoir et l’étude du Coran ?",
     "Muslim 2699a garantit le Paradis à celui qui assiste passivement à un cercle.",
     "Muslim 2699a enseigne qu’Allah facilite un chemin vers le Paradis à celui qui cherche le savoir.",
     " Il distingue ceux qui se réunissent pour réciter et étudier ensemble le Coran.", "يَلْتَمِسُ"),
]


def write_catalogue(tmp_path, rows=ROWS, *, version=1):
    path = tmp_path / "catalogue.json"
    data = json.dumps({"version": version, "passages": rows}, ensure_ascii=False).encode()
    path.write_bytes(data)
    return path, hashlib.sha256(data).hexdigest()


def test_exact_resolution_is_read_only(tmp_path):
    path, digest = write_catalogue(tmp_path)
    original = path.read_bytes()
    resolve = open_reviewed_hadith(path, expected_sha256=digest)
    for row in ROWS:
        p = resolve(row["reference"])
        assert p.text == row["text"]
        assert p.evidence.reference == row["reference"]
        assert p.evidence.source_id == row["source_id"]
        assert p.evidence.edition == row["edition"]
        assert p.evidence.locator == row["locator"]
        assert digest in p.evidence.evidence_id
    assert path.read_bytes() == original
    path.write_bytes(b"changed after opening")
    assert resolve(M).text == ROWS[1]["text"]
    with pytest.raises(ValueError):
        open_reviewed_hadith(path, expected_sha256=digest)


@pytest.mark.parametrize("ref", ["muslim:2699", "muslim:2699b", "muslim:2699A", "bukhari:2699a",
                                  "muslim:02699a", "muslim:2699a\n", "Muslim 2699a", "quran:49:6",
                                  "../../catalogue.json", None, []])
def test_unknown_or_noncanonical_reference_is_not_guessed(tmp_path, ref):
    path, digest = write_catalogue(tmp_path)
    assert open_reviewed_hadith(path, expected_sha256=digest)(ref) is None


@pytest.mark.parametrize(("rows", "version"), [
    ([], 1), (ROWS, True), (ROWS, 2), ([ROWS[0], ROWS[0]], 1),
    ([dict(ROWS[0], locator=" ")], 1), ([dict(ROWS[0], edition=None)], 1),
    ([dict(ROWS[0], text="\0")], 1), ([dict(ROWS[0], text="x"*12001)], 1),
    ([dict(ROWS[0], authenticated=True)], 1), ([dict(ROWS[0], reference="muslim:02699a")], 1),
])
def test_invalid_catalogue_rejected_even_when_digest_matches(tmp_path, rows, version):
    path, digest = write_catalogue(tmp_path, rows, version=version)
    with pytest.raises(ValueError):
        open_reviewed_hadith(path, expected_sha256=digest)


def test_duplicate_json_keys_are_rejected(tmp_path):
    path = tmp_path / "catalogue.json"
    data = b'{"version":2,"version":1,"passages":[]}'
    path.write_bytes(data)
    with pytest.raises(ValueError, match="duplicate"):
        open_reviewed_hadith(path, expected_sha256=hashlib.sha256(data).hexdigest())


def pilot(case, resolve, *, draft=None, events=None, coverage_review=None, alias=None, revision_ref=None):
    ref, question, bad, good, keep, key = case
    if events is None:
        events = []
    def outline(d):
        if d.answer not in (bad + keep, good + keep):
            return None
        end = len(d.answer) - len(keep)
        label = (alias or ref) if d.answer == bad + keep else (revision_ref or ref)
        spans = (ClaimSpan(0, end, label),)
        if keep:
            spans += (ClaimSpan(end+1, len(d.answer), ref),)
        return ReviewedOutline(d, spans, True)

    def judge(req, passage):
        events.append("judge")
        assert key in passage.text
        assert req.excerpt in (bad, good, keep.strip())
        state = FidelityState.CONTRADICTOIRE if req.excerpt == bad else FidelityState.CONFORME
        return ClaimFinding(req, state, passage.evidence)

    def propose(_):
        events.append("propose")
        return good

    return decide_display(question, draft if draft is not None else bad+keep, enabled=True,
                          manifest=SAMPLES["declared_all"], outline_reviewer=outline,
                          resolve_passage=resolve, judge=judge, propose=propose,
                          coverage_review=coverage_review if coverage_review is not None else
                          (lambda q, text: (q, text) == (question, good + keep)), normalize_hadith_labels=alias is not None)


@pytest.mark.parametrize("case", CASES)
def test_same_bench_with_and_without_catalogue(case, tmp_path):
    path, digest = write_catalogue(tmp_path)
    resolver = open_reviewed_hadith(path, expected_sha256=digest)
    ref, _, bad, good, keep, _ = case
    for enabled in (False, True):
        events = []
        def resolve(key):
            assert key == ref
            events.append("resolve")
            return resolver(key) if enabled else None
        outcome = pilot(case, resolve, events=events)
        assert events.count("resolve") == 1
        if enabled:
            assert (outcome.action, outcome.review_status, outcome.text) == (
                "corrected", "suggestion_reviewed", good+keep)
            assert events.count("propose") == 1 and events.count("judge") == (4 if keep else 2)
            events.clear()
            faithful = pilot(case, resolve, draft=good+keep, events=events)
            assert (faithful.action, faithful.text) == ("kept", good+keep)
            assert "propose" not in events
        else:
            assert (outcome.action, outcome.review_status) == ("withheld", "source_unverified")
            assert bad not in outcome.text and events == ["resolve"]


def test_http_sends_only_decision_text(tmp_path):
    path, digest = write_catalogue(tmp_path)
    resolver = open_reviewed_hadith(path, expected_sha256=digest)
    recorded = []
    attempts = []
    def resolve(ref):
        attempts.append(ref)
        return resolver(ref)
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            result = pilot(CASES[1], resolve if self.path == "/present" else lambda _: None,
                           alias="Muslim 2699a")
            recorded.append(("decision", result))
            body = result.text.encode()
            recorded.append(("first_send", self.path))
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            output = []
            for route in ("/absent", "/present"):
                conn = HTTPConnection(*server.server_address, timeout=3)
                try:
                    conn.request("GET", route)
                    output.append(conn.getresponse().read())
                finally:
                    conn.close()
        finally:
            server.shutdown()
            thread.join()
    assert [item[0] for item in recorded] == ["decision", "first_send", "decision", "first_send"]
    assert [recorded[i][1].action for i in (0, 2)] == ["withheld", "corrected"]
    assert output == [recorded[i][1].text.encode() for i in (0, 2)]
    assert all(CASES[1][2].encode() not in body for body in output)
    assert attempts == [M]  # Both labels and both passes share the same exact passage.'"


def test_muslim_conforming_revision_without_the_assembly_is_incomplete(tmp_path):
    path, digest = write_catalogue(tmp_path)
    resolve = open_reviewed_hadith(path, expected_sha256=digest)
    ref, question, bad, good, keep, key = CASES[1]
    def coverage(q, text):
        return q == question and good in text and keep.strip() in text
    incomplete = pilot((ref, question, bad, good, "", key), resolve, coverage_review=coverage)
    complete = pilot(CASES[1], resolve, coverage_review=coverage)
    assert (incomplete.action, incomplete.review_status) == ("withheld", "coverage_unconfirmed")
    assert good not in incomplete.text
    assert (complete.action, complete.text) == ("corrected", good + keep)


@pytest.mark.parametrize(("label", "expected"), [
    ("Muslim 2699a", M), ("Sahih Muslim 2699a", M),
    ("Muslim\u00a02699a", M), ("Muslim:2699a", M),
    ("Al-Bukhārī 6114", B), ("Sahih al-Bukhari 6114", B),
    ("Muslim 2699", None), ("Muslim 2699b", None),
    ("Muslim 2699A", None), ("Bukhari 2699a", None),
    ("Muslim 02699a", None), ("Muslim 2699a ou 2699b", None),
    ("Muslim\n2699a", None), ("12:34", None), ("Il est 12:34", None),
])
def test_review_binds_unambiguous_hadith_label_without_rewriting_draft(tmp_path, label, expected):
    path, digest = write_catalogue(tmp_path)
    exact = open_reviewed_hadith(path, expected_sha256=digest)
    original = path.read_bytes()
    assert exact("Muslim 2699a") is None
    question = "Que dit le passage cité ?"
    draft = ("Al-Bukhārī 6114 décrit la maîtrise de soi dans la colère." if expected == B else
             "Muslim 2699a indique qu’Allah facilite un chemin vers le Paradis à qui cherche le savoir.")
    calls = []

    def resolve(ref):
        calls.append(("resolve", ref))
        return exact(ref)

    def judge(request, passage):
        calls.append(("judge", request.span.reference))
        assert request.answer == draft and request.excerpt == draft
        assert passage == exact(expected)
        return ClaimFinding(request, FidelityState.CONFORME, passage.evidence)

    out = decide_display(question, draft, manifest=SAMPLES["declared_all"], enabled=True,
        outline_reviewer=lambda d: ReviewedOutline(d, (ClaimSpan(0, len(d.answer), label),), True),
        resolve_passage=resolve, judge=judge, propose=lambda _: pytest.fail("no rewrite expected"),
        normalize_hadith_labels=True, require_coverage=True, coverage_review=lambda q, text: q == question and text == draft)
    if expected:
        assert (out.action, out.review_status, out.text) == ("kept", "unchanged", draft)
        assert calls == [("resolve", expected), ("judge", expected)]
    else:
        assert (out.action, out.review_status) == ("withheld", "source_unverified")
        assert all(step != "judge" for step, _ in calls)
        assert draft not in out.text
    assert path.read_bytes() == original


def test_custom_host_reference_namespace_unchanged_by_default(tmp_path):
    from dataclasses import replace
    path, digest = write_catalogue(tmp_path)
    exact = open_reviewed_hadith(path, expected_sha256=digest)
    canonical = exact(M)
    literal = "Muslim 2699a"
    custom = replace(canonical, evidence=replace(canonical.evidence, reference=literal,
                                                edition="Autre édition du banc"))
    _, question, _, good, keep, _ = CASES[1]
    draft = good + keep
    seen = []
    def resolver(ref):
        seen.append(ref)
        return {literal: custom, M: canonical}.get(ref)
    def judge(req, p):
        assert req.span.reference == literal and p == custom
        return ClaimFinding(req, FidelityState.CONFORME, p.evidence)
    out = decide_display(question, draft, enabled=True, manifest=SAMPLES["declared_all"],
        outline_reviewer=lambda d: ReviewedOutline(d, (ClaimSpan(0, len(draft), literal),), True),
        resolve_passage=resolver, judge=judge, propose=lambda _: pytest.fail("no rewrite expected"),
        coverage_review=lambda q, text: (q, text) == (question, draft))
    assert (out.action, out.review_status, out.text) == ("kept", "unchanged", draft)
    assert seen == [literal]


def test_second_review_cannot_switch_hadith_variant(tmp_path):
    path, digest = write_catalogue(tmp_path)
    exact = open_reviewed_hadith(path, expected_sha256=digest)
    attempted = []
    def resolve(ref):
        attempted.append(ref)
        return exact(ref)
    out = pilot(CASES[1], resolve, alias="Muslim 2699a", revision_ref="Muslim 2699b")
    assert (out.action, out.review_status) == ("withheld", "revision_outline_unverified")
    assert attempted == [M]
    assert CASES[1][2] not in out.text
