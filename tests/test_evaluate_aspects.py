import json

from src.evaluate_aspects import load_manual, score


def test_score_counts_triples_per_review():
    manual = {"a": {("sound", "praise"), ("ads", "complaint")}, "b": set(), "c": {("catalog", "complaint")}}
    ai = {"a": {("sound", "praise")}, "b": {("ads", "complaint")}, "c": {("catalog", "complaint")}}
    s = score(manual, ai)
    assert (s["tp"], s["fp"], s["fn"]) == (2, 1, 1)
    assert s["precision"] == round(2 / 3 * 100, 1)
    assert s["recall"] == round(2 / 3 * 100, 1)
    assert s["exact_reviews"] == 1  # only c matches exactly


def test_score_handles_no_mentions_without_dividing_by_zero():
    s = score({"a": set()}, {"a": set()})
    assert s["precision"] is None and s["recall"] is None and s["exact_reviews"] == 1


def test_load_manual_reads_done_labels_only(tmp_path):
    (tmp_path / "a.json").write_text(json.dumps({"praise": ["sound"], "complaint": ["ads"], "done": True}), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps({"data": {"praise": [], "complaint": [], "done": True}}), encoding="utf-8")
    (tmp_path / "c.json").write_text(json.dumps({"praise": ["ads"], "complaint": [], "done": False}), encoding="utf-8")
    assert load_manual(tmp_path) == {"a": {("sound", "praise"), ("ads", "complaint")}, "b": set()}
