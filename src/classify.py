"""Classify reviews into VOC categories with Claude.

Usage:
  python -m src.classify sample --n 20     # quick sync run on FLO reviews, prints results
  python -m src.classify submit            # submit all unlabeled reviews as one Message Batch
  python -m src.classify collect           # wait for the batch, store labels in DuckDB
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Any, Literal

import anthropic
import duckdb
from pydantic import BaseModel, ValidationError

from src.load_db import DB_PATH
from src.taxonomy import CATEGORIES, CATEGORY_CODES, SENTIMENTS, URGENCIES

MODEL = os.environ.get("CLASSIFY_MODEL", "claude-opus-5-5")
EFFORT = "low"  # simple classification; low effort keeps thinking tokens small
MAX_TOKENS = 4096
BATCH_ID_PATH = DB_PATH.parent / "batch_id.txt"
_CUSTOM_ID = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")

logger = logging.getLogger(__name__)

LABEL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "category": {"type": "string", "enum": list(CATEGORY_CODES)},
        "sentiment": {"type": "string", "enum": list(SENTIMENTS)},
        "urgency": {"type": "string", "enum": list(URGENCIES)},
        "churn_signal": {"type": "boolean"},
    },
    "required": ["category", "sentiment", "urgency", "churn_signal"],
    "additionalProperties": False,
}


class ReviewLabel(BaseModel, frozen=True):
    category: Literal[CATEGORY_CODES]  # type: ignore[valid-type]
    sentiment: Literal[SENTIMENTS]  # type: ignore[valid-type]
    urgency: Literal[URGENCIES]  # type: ignore[valid-type]
    churn_signal: bool


def build_system_prompt() -> str:
    category_lines = "\n".join(
        f"- {code} ({label}): {definition}" for code, (label, definition) in CATEGORIES.items()
    )
    return f"""You label Korean Google Play reviews of music streaming apps for a customer-experience (CX) team.
The labels feed a VOC dashboard, so be consistent across reviews.

category: pick the ONE category that best explains why the user wrote the review.
If several issues appear, pick the one the user complains about most or mentions first.
{category_lines}

sentiment: overall tone of the review (positive / neutral / negative).
urgency:
- high: the user lost money (unwanted charge, refund refused) or cannot use the app at all
- medium: a clear problem or friction, but the app is still usable
- low: suggestions, minor wishes, praise
churn_signal: true only if the user says they cancelled, will cancel, will stop using,
or will switch to another app (e.g. "갈아탄다", "해지", "다른 앱 쓸게요"). Otherwise false.

The star rating is context only; judge from the text."""


def build_user_message(app_name: str, rating: int, content: str) -> str:
    return f"앱: {app_name}\n별점: {rating}\n리뷰: {content}"


def parse_label(text: str) -> ReviewLabel:
    """Validate model output. Raises ValueError for anything off-schema."""
    try:
        return ReviewLabel.model_validate_json(text)
    except ValidationError as exc:
        raise ValueError(f"invalid label: {text[:200]}") from exc


def _request_params(app_name: str, rating: int, content: str, model: str) -> dict[str, Any]:
    return {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "system": [
            {"type": "text", "text": build_system_prompt(), "cache_control": {"type": "ephemeral"}}
        ],
        "messages": [{"role": "user", "content": build_user_message(app_name, rating, content)}],
        "output_config": {
            "effort": EFFORT,
            "format": {"type": "json_schema", "schema": LABEL_SCHEMA},
        },
    }


def build_batch_request(
    review_id: str, app_name: str, rating: int, content: str, model: str
) -> dict[str, Any]:
    if not _CUSTOM_ID.match(review_id):
        raise ValueError(f"review_id not usable as batch custom_id: {review_id!r}")
    return {"custom_id": review_id, "params": _request_params(app_name, rating, content, model)}


def _text_of(message: Any) -> str:
    return next((b.text for b in message.content if b.type == "text"), "")


# ---------------------------------------------------------------- DB helpers


def _unlabeled_reviews(con: duckdb.DuckDBPyConnection, app: str | None, limit: int | None):
    con.execute(
        "CREATE TABLE IF NOT EXISTS review_labels (review_id VARCHAR PRIMARY KEY, "
        "category VARCHAR, sentiment VARCHAR, urgency VARCHAR, churn_signal BOOLEAN, model VARCHAR)"
    )
    sql = (
        "SELECT r.review_id, r.app_name, r.rating, r.content FROM reviews r "
        "LEFT JOIN review_labels l USING (review_id) WHERE l.review_id IS NULL"
    )
    params: list[Any] = []
    if app:
        sql += " AND r.app_name = ?"
        params.append(app)
    sql += " ORDER BY hash(r.review_id)"
    if limit:
        sql += f" LIMIT {int(limit)}"
    return con.execute(sql, params).fetchall()


def _save_labels(con: duckdb.DuckDBPyConnection, rows: list[tuple[str, ReviewLabel, str]]) -> None:
    """rows: (review_id, label, model that actually produced the label)."""
    con.executemany(
        "INSERT OR REPLACE INTO review_labels VALUES (?, ?, ?, ?, ?, ?)",
        [(rid, lb.category, lb.sentiment, lb.urgency, lb.churn_signal, m) for rid, lb, m in rows],
    )


def _refuse_if_batch_in_flight() -> None:
    if BATCH_ID_PATH.exists():
        state = BATCH_ID_PATH.read_text().strip()
        raise SystemExit(
            f"batch in flight ({state}); run `collect` first. If it says PENDING, the submit "
            "crashed mid-call: check the Console batch list before deleting data/batch_id.txt."
        )


# ---------------------------------------------------------------- commands


def cmd_sample(n: int, model: str) -> None:
    _refuse_if_batch_in_flight()  # these reviews may already be paid for in the batch
    client = anthropic.Anthropic(max_retries=5)  # SDK retries 429/5xx with backoff
    with duckdb.connect(str(DB_PATH)) as con:
        reviews = _unlabeled_reviews(con, app="FLO", limit=n)
        saved = []
        for review_id, app_name, rating, content in reviews:
            params = _request_params(app_name, rating, content, model)
            try:
                msg = client.messages.create(**params)
            except anthropic.APIStatusError as exc:
                logger.error("API error %s on %s: %s", exc.status_code, review_id, exc.message)
                continue
            if msg.stop_reason == "refusal":
                logger.warning("refused: %s", review_id)
                continue
            try:
                label = parse_label(_text_of(msg))
            except ValueError:
                logger.exception("bad output for %s", review_id)
                continue
            saved.append((review_id, label, msg.model))
            logger.info("%s | %s | %s", rating, label.model_dump(), content[:50])
        _save_labels(con, saved)
    logger.info("labeled %d/%d", len(saved), len(reviews))


def cmd_submit(model: str) -> None:
    _refuse_if_batch_in_flight()
    with duckdb.connect(str(DB_PATH)) as con:
        reviews = _unlabeled_reviews(con, app=None, limit=None)
    ids = [r[0] for r in reviews]
    if len(ids) != len(set(ids)):
        raise SystemExit("duplicate review_id in reviews table; re-run load_db")
    requests = [build_batch_request(rid, app, rating, text, model) for rid, app, rating, text in reviews]
    if not requests:
        logger.info("nothing to label")
        return
    # Marker first: a crash after create() must not allow a second paid submission.
    BATCH_ID_PATH.write_text("PENDING")
    try:
        batch = anthropic.Anthropic().messages.batches.create(requests=requests)
    except anthropic.APIError:
        BATCH_ID_PATH.unlink()  # create() failed, nothing was billed
        raise
    logger.info("submitted batch %s with %d requests", batch.id, len(requests))
    BATCH_ID_PATH.write_text(batch.id)


def cmd_collect(poll_seconds: int = 60) -> None:
    if not BATCH_ID_PATH.exists():
        raise SystemExit("no batch submitted; run `submit` first")
    batch_id = BATCH_ID_PATH.read_text().strip()
    if batch_id == "PENDING":
        _refuse_if_batch_in_flight()
    client = anthropic.Anthropic()
    while (batch := client.messages.batches.retrieve(batch_id)).processing_status != "ended":
        logger.info("batch %s: %s", batch.processing_status, batch.request_counts)
        time.sleep(poll_seconds)

    saved, failed = [], []
    for result in client.messages.batches.results(batch_id):
        if result.result.type != "succeeded":
            failed.append((result.custom_id, result.result.type))
            continue
        msg = result.result.message
        try:
            if msg.stop_reason == "refusal":
                raise ValueError("refusal")
            saved.append((result.custom_id, parse_label(_text_of(msg)), msg.model))
        except ValueError as exc:
            failed.append((result.custom_id, str(exc)[:80]))

    with duckdb.connect(str(DB_PATH)) as con:
        _save_labels(con, saved)
    BATCH_ID_PATH.unlink()
    logger.info("saved %d labels, %d failed (re-run submit to retry them)", len(saved), len(failed))
    for custom_id, reason in failed[:20]:
        logger.warning("failed %s: %s", custom_id, reason)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["sample", "submit", "collect"])
    parser.add_argument("--n", type=int, default=20)
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()
    if args.command == "sample":
        cmd_sample(args.n, args.model)
    elif args.command == "submit":
        cmd_submit(args.model)
    else:
        cmd_collect()


if __name__ == "__main__":
    main()
