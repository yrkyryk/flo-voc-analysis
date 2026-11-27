import pandas as pd
import pytest

from src.urgency_rules import adjust_urgency, apply_rules


@pytest.mark.parametrize(
    "content",
    [
        "결제는 됐는데 이용권이 안 와요",
        "결제했는데 어플 들어가면 이용권이 없대요",
        "환불 해주세요",
        "이중 결제 됐어요",
        "업데이트 후 실행이 안됩니다",
        "재생이 안 돼요",
        "접속이 안되서 음악 못들었어요",
        "앱이 혼자 꺼져요",
        "자꾸 튕겨요",
        "강제 종료 됩니다",
        "위젯이 먹통",
    ],
)
def test_negative_money_loss_or_unusable_becomes_high(content):
    assert adjust_urgency(content, "negative", "medium") == ("high", "high_keyword")


@pytest.mark.parametrize(
    "content",
    [
        "실행이 안됩니다",
        "재생이 자꾸 안 돼요",
        "재생도 안돼요",
        "재생이 되지 않아요",
        "로그인이 계속 안 돼요",
    ],
)
def test_unusable_variants_become_high(content):
    assert adjust_urgency(content, "negative", "medium") == ("high", "high_keyword")


@pytest.mark.parametrize(
    "content",
    [
        "연결 안정적이지만 추천이 별로예요",
        "재생 안 끊겨서 좋은데 UI가 불편해요",
        "결제했는데 광고 없이 듣는 건 좋지만 가사가 별로",
        "이 노래는 못 들어봤는데 추천이 별로",
    ],
)
def test_lookalike_phrases_stay_medium(content):
    assert adjust_urgency(content, "negative", "medium") == ("medium", "")


def test_missing_content_does_not_crash():
    assert adjust_urgency(None, "negative", "low") == ("medium", "negative_not_low")


def test_high_keyword_ignored_when_not_negative():
    assert adjust_urgency("환불 정책이 궁금해요", "neutral", "low") == ("low", "")


def test_existing_high_is_kept():
    assert adjust_urgency("그냥 별로", "negative", "high") == ("high", "")


def test_negative_low_becomes_medium():
    assert adjust_urgency("검색 기능이 불편해요", "negative", "low") == ("medium", "negative_not_low")


def test_non_negative_low_is_kept():
    assert adjust_urgency("배속 기능 넣어주세요", "neutral", "low") == ("low", "")


def test_plain_complaint_medium_is_kept():
    assert adjust_urgency("추천이 별로예요", "negative", "medium") == ("medium", "")


def test_apply_rules_returns_new_columns_without_mutating():
    df = pd.DataFrame(
        {
            "review_id": ["a", "b"],
            "content": ["앱이 꺼져요", "좋아요"],
            "sentiment": ["negative", "positive"],
            "urgency": ["medium", "low"],
        }
    )
    before = df.copy()
    out = apply_rules(df)
    assert out["urgency_adj"].tolist() == ["high", "low"]
    assert out["urgency_rule"].tolist() == ["high_keyword", ""]
    pd.testing.assert_frame_equal(df, before)
