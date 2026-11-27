from datetime import datetime

import pandas as pd
import pytest

from src.clean import clean_reviews, normalize_text


def _raw_df():
    return pd.DataFrame(
        [
            {
                "reviewId": "a1",
                "userName": "user one",
                "content": "  재생이   자꾸\n끊겨요  ",
                "score": 1,
                "thumbsUpCount": 3,
                "reviewCreatedVersion": "7.1.0",
                "appVersion": "7.1.0",
                "at": datetime(2026, 3, 1, 10, 0),
                "replyContent": "불편을 드려 죄송합니다",
                "repliedAt": datetime(2026, 3, 2, 9, 0),
            },
            {
                "reviewId": "a1",  # duplicate
                "userName": "user one",
                "content": "재생이 자꾸 끊겨요",
                "score": 1,
                "thumbsUpCount": 3,
                "reviewCreatedVersion": "7.1.0",
                "appVersion": "7.1.0",
                "at": datetime(2026, 3, 1, 10, 0),
                "replyContent": None,
                "repliedAt": None,
            },
            {
                "reviewId": "a2",
                "userName": "user two",
                "content": "   ",  # empty after strip
                "score": 5,
                "thumbsUpCount": 0,
                "reviewCreatedVersion": None,
                "appVersion": None,
                "at": datetime(2026, 4, 1),
                "replyContent": None,
                "repliedAt": None,
            },
            {
                "reviewId": "a3",
                "userName": "user three",
                "content": "오래된 리뷰",
                "score": 3,
                "thumbsUpCount": 0,
                "reviewCreatedVersion": "6.0.0",
                "appVersion": "6.0.0",
                "at": datetime(2024, 1, 1),  # before window
                "replyContent": None,
                "repliedAt": None,
            },
            {
                "reviewId": "a4",
                "userName": "user four",
                "content": "추천이 좋아요",
                "score": 5,
                "thumbsUpCount": 1,
                "reviewCreatedVersion": None,
                "appVersion": None,
                "at": datetime(2026, 5, 1),
                "replyContent": None,
                "repliedAt": None,
            },
        ]
    )


class TestNormalizeText:
    def test_collapses_whitespace(self):
        assert normalize_text("  a   b\n\tc ") == "a b c"

    @pytest.mark.parametrize("value", [None, float("nan")])
    def test_missing_becomes_empty(self, value):
        assert normalize_text(value) == ""


class TestCleanReviews:
    def test_output_columns_exclude_user_name(self):
        out = clean_reviews(_raw_df(), "FLO", since=datetime(2025, 11, 25))
        assert list(out.columns) == [
            "review_id",
            "app_name",
            "rating",
            "content",
            "content_length",
            "thumbs_up",
            "app_version",
            "created_at",
            "reply_content",
            "replied_at",
        ]

    def test_drops_duplicates_empty_and_old(self):
        out = clean_reviews(_raw_df(), "FLO", since=datetime(2025, 11, 25))
        assert out["review_id"].tolist() == ["a1", "a4"]

    def test_normalizes_content_and_length(self):
        out = clean_reviews(_raw_df(), "FLO", since=datetime(2025, 11, 25))
        row = out[out["review_id"] == "a1"].iloc[0]
        assert row["content"] == "재생이 자꾸 끊겨요"
        assert row["content_length"] == len("재생이 자꾸 끊겨요")
        assert row["app_name"] == "FLO"

    def test_does_not_mutate_input(self):
        raw = _raw_df()
        before = raw.copy()
        clean_reviews(raw, "FLO", since=datetime(2025, 11, 25))
        pd.testing.assert_frame_equal(raw, before)

    def test_missing_required_column_raises(self):
        with pytest.raises(ValueError, match="content"):
            clean_reviews(_raw_df().drop(columns=["content"]), "FLO", since=datetime(2025, 11, 25))
