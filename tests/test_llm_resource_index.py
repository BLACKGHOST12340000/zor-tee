"""The resource map is navigation, not an import or trust mechanism."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _index():
    return json.loads((ROOT / "docs/LLM_RESOURCE_INDEX.json").read_text(encoding="utf-8"))


def test_order_and_all_paths_are_unambiguous():
    index = _index()
    assert index["purpose"] == "navigation_only_non_executable"
    assert index["trust_by_reading_order"] is False
    assert index["automatic_ingestion"] is False
    assert index["paths_relative_to"] == "repository_root"
    steps = index["steps"]
    assert [s["order"] for s in steps] == list(range(1, len(steps) + 1))
    paths = [rel for s in steps for rel in s["paths"]]
    assert len(paths) == len(set(paths))
    for rel in paths:
        path = Path(rel)
        assert not path.is_absolute() and ".." not in path.parts
        assert (ROOT / path).is_file()
    bundled = {p.relative_to(ROOT).as_posix() for p in (ROOT / "src/zor_tee").glob("*.json")}
    assert bundled <= set(paths)


def test_distinguish_library_archive_and_blind_evaluation():
    index = _index()
    assert index["pdf_identity"] == ["book_id", "file"]
    groups = {s["role"]: s for s in index["steps"]}
    assert groups["library"]["status"] == "bibliography_evidence_queue_not_active_import"
    assert groups["terrain_documentary"]["status"] == "inactive_candidates_answers_withheld_from_blind_evaluation"
    assert groups["archive_and_candidates"]["status"] == "research_only_no_training_or_automatic_import"
    assert "rag_index.json" in groups["archive_and_candidates"]["paths"]
    assert index["blind_terrain_entrypoint"] == "src/zor_tee/terrain_chat.py"
