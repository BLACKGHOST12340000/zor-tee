"""Public research corpus: integrity checks, never active admission."""
import hashlib
import json
from pathlib import Path

from zor_tee import tahqiq


def test_french_archive_remains_question_only_and_inactive():
    path = Path(__file__).resolve().parents[1] / 'research' / 'terrain_question_archive'
    records = []
    files = sorted(path.glob('questions.fr.*.jsonl'))
    assert len(files) == 4
    for file in files:
        rows = [json.loads(line) for line in file.read_text(encoding='utf-8').splitlines()]
        assert len(rows) == 500
        records.extend(rows)
    ids = {row['id'] for row in records}
    assert len(records) == len(ids) == 2000
    assert not ids.intersection(sonde.id for sonde in tahqiq._active())
    for row in records:
        assert set(row) == {'id', 'language', 'question', 'question_sha256',
                            'candidate_reference_hints', 'review_status', 'active_admission'}
        assert row['active_admission'] is False
        assert row['review_status'] == 'pending_independent_review'
        assert row['language'] == 'fr'
        assert hashlib.sha256(row['question'].encode('utf-8')).hexdigest() == row['question_sha256']
