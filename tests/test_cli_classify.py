import json

import duckdb
import pytest

from src import cli_classify
from src.classify import LABEL_SCHEMA, ReviewLabel
from src.cli_classify import (
    CHUNK_SCHEMA,
    CliError,
    build_chunk_prompt,
    parse_cli_output,
)

ROWS = [
    ("id-1", "FLO", 1, "광고 너무 많아요"),
    ("id-2", "Melon", 5, '좋아요 "최고"'),
]


def _label(review_id: str, category: str = "ads") -> dict:
    return {
        "review_id": review_id,
        "category": category,
        "sentiment": "negative",
        "urgency": "medium",
        "churn_signal": False,
    }


def _cli_json(labels: list[dict], **extra) -> str:
    return json.dumps({"is_error": False, "structured_output": {"labels": labels}, **extra})


class TestChunkSchema:
    def test_items_extend_label_schema_with_review_id(self):
        item = CHUNK_SCHEMA["properties"]["labels"]["items"]
        assert set(item["required"]) == {"review_id", *LABEL_SCHEMA["required"]}
        assert item["additionalProperties"] is False


class TestBuildChunkPrompt:
    def test_contains_every_review_as_json(self):
        prompt = build_chunk_prompt(ROWS)
        payload = json.loads(prompt[prompt.index("[") :])
        assert [r["review_id"] for r in payload] == ["id-1", "id-2"]
        assert payload[1]["content"] == '좋아요 "최고"'
        assert payload[0]["app"] == "FLO" and payload[0]["rating"] == 1


class TestParseCliOutput:
    def test_returns_labels_for_expected_ids(self):
        out = parse_cli_output(_cli_json([_label("id-1"), _label("id-2", "praise")]), {"id-1", "id-2"})
        assert out == [
            ("id-1", ReviewLabel(category="ads", sentiment="negative", urgency="medium", churn_signal=False)),
            ("id-2", ReviewLabel(category="praise", sentiment="negative", urgency="medium", churn_signal=False)),
        ]

    def test_drops_unknown_duplicate_and_invalid_items(self):
        labels = [_label("id-1"), _label("id-1", "praise"), _label("zzz"), _label("id-2", "nope")]
        out = parse_cli_output(_cli_json(labels), {"id-1", "id-2"})
        assert [rid for rid, _ in out] == ["id-1"]
        assert out[0][1].category == "ads"  # first occurrence wins

    def test_falls_back_to_result_text(self):
        stdout = json.dumps({"is_error": False, "result": json.dumps({"labels": [_label("id-1")]})})
        assert [rid for rid, _ in parse_cli_output(stdout, {"id-1"})] == ["id-1"]

    def test_error_response_raises(self):
        stdout = json.dumps({"is_error": True, "result": "Failed to authenticate"})
        with pytest.raises(CliError, match="authenticate"):
            parse_cli_output(stdout, {"id-1"})

    @pytest.mark.parametrize("stdout", ["garbage", "[1, 2]"])
    def test_non_json_or_non_object_raises(self, stdout):
        with pytest.raises(CliError):
            parse_cli_output(stdout, {"id-1"})

    def test_non_string_review_id_is_skipped(self):
        bad = {**_label("id-1"), "review_id": ["id-1"]}
        assert parse_cli_output(_cli_json([bad]), {"id-1"}) == []


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "test.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute(
            "CREATE TABLE reviews AS SELECT * FROM (VALUES "
            "('id-1', 'FLO', 1, '광고 많음'), ('id-2', 'FLO', 5, '좋아요')) "
            "t(review_id, app_name, rating, content)"
        )
    monkeypatch.setattr(cli_classify, "DB_PATH", path)
    return path


class TestClassify:
    def test_saves_labels_and_resumes(self, db, monkeypatch):
        calls = []

        def fake_run(prompt, model):
            calls.append(prompt)
            # First call the "model" skips id-2; on resume it labels it.
            return _cli_json([_label("id-1")] if len(calls) == 1 else [_label("id-2")])

        monkeypatch.setattr(cli_classify, "run_claude", fake_run)
        cli_classify.classify(app=None, limit=None, model="m")
        with duckdb.connect(str(db)) as con:
            assert con.execute("SELECT review_id, model FROM review_labels").fetchall() == [
                ("id-1", "claude-cli:m")
            ]
        cli_classify.classify(app=None, limit=None, model="m")
        assert "id-1" not in calls[1] and "id-2" in calls[1]  # only the missing one is re-sent
        with duckdb.connect(str(db)) as con:
            assert con.execute("SELECT COUNT(*) FROM review_labels").fetchone()[0] == 2

    def test_stops_when_chunk_yields_nothing(self, db, monkeypatch):
        monkeypatch.setattr(cli_classify, "run_claude", lambda p, m: _cli_json([]))
        with pytest.raises(CliError, match="no usable labels"):
            cli_classify.classify(app=None, limit=None, model="m")
