import json

import duckdb
import pytest

from src.aspect_classify import (
    ASPECT_CODES,
    Mention,
    build_aspect_prompt,
    parse_aspect_output,
    pending_reviews,
    save_mentions,
)
from src.cli_classify import CliError


def _cli(items):
    return json.dumps({"is_error": False, "structured_output": {"items": items}})


def test_parse_keeps_praise_and_complaint_from_one_review():
    out = _cli([{"review_id": "a", "aspects": [
        {"aspect": "sound", "polarity": "praise", "quote": "음질은 좋은데"},
        {"aspect": "ads", "polarity": "complaint", "quote": "광고가 너무 많아요"},
    ]}])
    got = parse_aspect_output(out, {"a"})
    assert got == {"a": [Mention("sound", "praise", "음질은 좋은데"), Mention("ads", "complaint", "광고가 너무 많아요")]}


def test_parse_records_review_with_no_aspects_as_empty():
    assert parse_aspect_output(_cli([{"review_id": "a", "aspects": []}]), {"a"}) == {"a": []}


def test_parse_drops_unknown_aspect_polarity_and_ids():
    out = _cli([
        {"review_id": "a", "aspects": [
            {"aspect": "weather", "polarity": "praise", "quote": "x"},
            {"aspect": "sound", "polarity": "neutral", "quote": "x"},
            {"aspect": "sound", "polarity": "praise", "quote": "좋아요"},
        ]},
        {"review_id": "zzz", "aspects": [{"aspect": "ads", "polarity": "complaint", "quote": "x"}]},
    ])
    assert parse_aspect_output(out, {"a"}) == {"a": [Mention("sound", "praise", "좋아요")]}


def test_parse_dedupes_same_aspect_and_polarity_but_keeps_both_polarities():
    out = _cli([{"review_id": "a", "aspects": [
        {"aspect": "ads", "polarity": "complaint", "quote": "광고 많음"},
        {"aspect": "ads", "polarity": "complaint", "quote": "광고 또"},
        {"aspect": "ads", "polarity": "praise", "quote": "광고 짧음"},
    ]}])
    got = parse_aspect_output(out, {"a"})["a"]
    assert [(m.aspect, m.polarity) for m in got] == [("ads", "complaint"), ("ads", "praise")]


def test_parse_raises_on_cli_error():
    with pytest.raises(CliError):
        parse_aspect_output(json.dumps({"is_error": True, "result": "limit"}), {"a"})


def test_prompt_contains_every_review_id():
    prompt = build_aspect_prompt([("a", "FLO", 5, "좋아요"), ("b", "Melon", 1, "별로")])
    assert '"a"' in prompt and '"b"' in prompt


def test_save_and_resume_skip_processed_reviews_even_with_no_mentions():
    con = duckdb.connect(":memory:")
    con.execute("CREATE TABLE reviews (review_id VARCHAR, app_name VARCHAR, rating INT, content VARCHAR, created_at TIMESTAMP)")
    con.execute("""INSERT INTO reviews VALUES
        ('a','FLO',5,'음질 좋아요','2026-05-01'), ('b','Melon',1,'최악','2026-05-02'),
        ('c','Spotify',3,'old','2025-01-01')""")
    assert {r[0] for r in pending_reviews(con, since="2026-04-28", app=None, limit=None)} == {"a", "b"}
    save_mentions(con, {"a": [Mention("sound", "praise", "음질 좋아요")], "b": []}, model="m")
    assert pending_reviews(con, since="2026-04-28", app=None, limit=None) == []
    assert con.execute("SELECT review_id, aspect, polarity FROM review_aspects").fetchall() == [("a", "sound", "praise")]


def test_looks_truncated_flags_nearly_all_empty_chunks_only():
    from src.aspect_classify import looks_truncated
    one = [Mention("ads", "complaint", "x")]
    assert looks_truncated({str(i): [] for i in range(50)})
    assert not looks_truncated({**{str(i): [] for i in range(17)}, **{f"m{i}": one for i in range(33)}})
    assert not looks_truncated({str(i): [] for i in range(5)})  # tiny chunks are not judged


def test_aspect_codes_cover_praise_topics_used_in_analysis():
    assert {"free_tier", "discovery", "ads", "billing_price", "sound"} <= set(ASPECT_CODES)
