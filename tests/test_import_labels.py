import json

import pandas as pd

from src.import_labels import load_label_files, merge_labels


def _manual():
    return pd.DataFrame(
        {
            "review_id": ["a", "b", "c"],
            "rating": ["1", "5", "3"],
            "content": ["x", "y", "z"],
            "my_category": ["", "", ""],
            "my_sentiment": ["", "", ""],
            "my_urgency": ["", "", ""],
            "my_churn_signal": ["", "", ""],
        }
    )


def test_merge_fills_complete_labels_only():
    labels = {
        "a": {"category": "billing", "sentiment": "negative", "urgency": "high", "churn_signal": True},
        "b": {"category": "praise", "sentiment": "positive"},  # incomplete -> left blank
    }
    out = merge_labels(_manual(), labels)
    assert out.loc[0, ["my_category", "my_urgency", "my_churn_signal"]].tolist() == ["billing", "high", "TRUE"]
    assert out.loc[1, "my_category"] == ""
    assert out.loc[2, "my_category"] == ""


def test_merge_does_not_mutate_input():
    manual = _manual()
    before = manual.copy()
    merge_labels(manual, {"a": {"category": "ads", "sentiment": "negative", "urgency": "low", "churn_signal": False}})
    pd.testing.assert_frame_equal(manual, before)


def test_load_label_files_reads_wrapped_and_plain(tmp_path):
    (tmp_path / "a.json").write_text(json.dumps({"id": "a", "data": {"category": "ads"}}), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps({"category": "praise"}), encoding="utf-8")
    assert load_label_files(tmp_path) == {"a": {"category": "ads"}, "b": {"category": "praise"}}
