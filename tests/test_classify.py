import json

import pytest

from src.classify import (
    LABEL_SCHEMA,
    ReviewLabel,
    build_batch_request,
    build_system_prompt,
    build_user_message,
    parse_label,
)
from src.taxonomy import CATEGORY_CODES


class TestPrompt:
    def test_system_prompt_lists_every_category(self):
        prompt = build_system_prompt()
        for code in CATEGORY_CODES:
            assert code in prompt

    def test_system_prompt_is_stable(self):
        # Same bytes every call so prompt caching can hit.
        assert build_system_prompt() == build_system_prompt()

    def test_user_message_contains_review_fields(self):
        msg = build_user_message(app_name="FLO", rating=1, content="재생이 끊겨요")
        assert "FLO" in msg and "1" in msg and "재생이 끊겨요" in msg


class TestSchema:
    def test_schema_is_strict(self):
        assert LABEL_SCHEMA["additionalProperties"] is False
        assert set(LABEL_SCHEMA["required"]) == set(LABEL_SCHEMA["properties"])

    def test_category_enum_matches_taxonomy(self):
        assert tuple(LABEL_SCHEMA["properties"]["category"]["enum"]) == CATEGORY_CODES


class TestParseLabel:
    def test_valid_json(self):
        text = json.dumps(
            {"category": "billing", "sentiment": "negative", "urgency": "high", "churn_signal": True}
        )
        label = parse_label(text)
        assert label == ReviewLabel(
            category="billing", sentiment="negative", urgency="high", churn_signal=True
        )

    @pytest.mark.parametrize(
        "payload",
        [
            '{"category": "unknown", "sentiment": "negative", "urgency": "high", "churn_signal": false}',
            '{"category": "ads", "sentiment": "angry", "urgency": "high", "churn_signal": false}',
            '{"category": "ads", "sentiment": "negative"}',
            "not json",
        ],
    )
    def test_invalid_payload_raises(self, payload):
        with pytest.raises(ValueError):
            parse_label(payload)


class TestBatchRequest:
    def test_custom_id_and_params(self):
        req = build_batch_request(
            review_id="abc-123", app_name="FLO", rating=2, content="광고 많음", model="m"
        )
        assert req["custom_id"] == "abc-123"
        assert req["params"]["model"] == "m"
        assert req["params"]["output_config"]["format"]["schema"] == LABEL_SCHEMA
        assert "광고 많음" in req["params"]["messages"][0]["content"]

    def test_rejects_invalid_custom_id(self):
        with pytest.raises(ValueError):
            build_batch_request(
                review_id="bad id!", app_name="FLO", rating=2, content="x", model="m"
            )
