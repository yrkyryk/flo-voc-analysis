import pandas as pd
import pytest

from src.evaluate import FIELDS, compare, normalize_manual, summarize


def _manual(rows):
    return pd.DataFrame(
        rows, columns=["review_id", "rating", "content", "my_category", "my_sentiment", "my_urgency", "my_churn_signal"]
    )


def _ai(rows):
    return pd.DataFrame(rows, columns=["review_id", "category", "sentiment", "urgency", "churn_signal"])


class TestNormalizeManual:
    def test_cleans_case_spaces_and_bool_variants(self):
        df = _manual([
            ("a", 1, "x", " Billing ", "NEGATIVE", "High", "TRUE"),
            ("b", 5, "y", "praise", "positive", "low", "false"),
            ("c", 3, "z", "ads", "neutral", "medium", "1"),
            ("d", 2, "w", "library", "negative", "medium", "아니오"),
        ])
        out = normalize_manual(df)
        assert out["my_category"].tolist() == ["billing", "praise", "ads", "library"]
        assert out["my_churn_signal"].tolist() == [True, False, True, False]

    def test_drops_fully_blank_rows(self):
        df = _manual([("a", 1, "x", "", "", "", ""), ("b", 5, "y", "praise", "positive", "low", "FALSE")])
        assert normalize_manual(df)["review_id"].tolist() == ["b"]

    def test_invalid_value_raises_with_row(self):
        df = _manual([("a", 1, "x", "billling", "negative", "high", "TRUE")])
        with pytest.raises(ValueError, match="a.*billling"):
            normalize_manual(df)

    def test_partially_filled_row_raises(self):
        df = _manual([("a", 1, "x", "billing", "", "high", "TRUE")])
        with pytest.raises(ValueError, match="my_sentiment"):
            normalize_manual(df)


class TestCompare:
    def test_joins_and_flags_matches(self):
        manual = normalize_manual(_manual([
            ("a", 1, "x", "billing", "negative", "high", "TRUE"),
            ("b", 5, "y", "praise", "positive", "low", "FALSE"),
        ]))
        ai = _ai([("a", "billing", "negative", "medium", True), ("b", "feature_ui", "positive", "low", False)])
        out = compare(manual, ai)
        assert out["category_match"].tolist() == [True, False]
        assert out["urgency_match"].tolist() == [False, True]

    def test_missing_ai_label_raises(self):
        manual = normalize_manual(_manual([("a", 1, "x", "billing", "negative", "high", "TRUE")]))
        with pytest.raises(ValueError, match="no AI label"):
            compare(manual, _ai([]))


class TestSummarize:
    def test_accuracy_per_field(self):
        manual = normalize_manual(_manual([
            ("a", 1, "x", "billing", "negative", "high", "TRUE"),
            ("b", 5, "y", "praise", "positive", "low", "FALSE"),
        ]))
        ai = _ai([("a", "billing", "negative", "medium", True), ("b", "feature_ui", "positive", "low", False)])
        summary = summarize(compare(manual, ai)).set_index("field")
        assert list(summary.index) == list(FIELDS)
        assert summary.loc["category", "accuracy_pct"] == 50.0
        assert summary.loc["sentiment", "accuracy_pct"] == 100.0
        assert summary.loc["category", "n"] == 2
