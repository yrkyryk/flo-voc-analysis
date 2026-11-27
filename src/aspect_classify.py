"""Mention-level (aspect-based) labeling: one review can praise one thing and complain about another.

The main labels keep one category and one sentiment per review, so "음질은 좋은데 광고가 많아요"
loses the praise. Here Claude lists every (aspect, praise|complaint) pair in a review, with the
words it relied on, so praise and complaints can be counted across all reviews.

Usage:
  python -m src.aspect_classify --limit 50        # trial run
  python -m src.aspect_classify                   # every unprocessed review since SINCE
Writes review_aspects (one row per mention) and aspect_done (one row per processed review)
into data/flo_voc.duckdb. Resumable: processed reviews, even those with no mention, are skipped,
whatever model processed them (aspect_done.model records which one). Run one job at a time.
"""

from __future__ import annotations

import argparse
import json
import logging
from collections.abc import Sequence
from typing import Any, NamedTuple

import duckdb

from src.cli_classify import CliError, run_claude
from src.load_db import DB_PATH

SINCE = "2026-04-28"  # first day all three apps have reviews: a fair comparison window
MODEL = "sonnet"
CHUNK_SIZE = 50
MAX_QUOTE = 60

ASPECTS: dict[str, tuple[str, str]] = {
    "billing_price": ("결제·가격", "결제 과정, 요금 수준, 프로모션·체험 조건, 자동결제, 환불, 해지"),
    "ads": ("광고", "광고의 빈도·길이·내용"),
    "free_tier": ("무료 이용 범위", "무료로 들을 수 있는 범위: 전곡 재생, 1분 미리듣기, 셔플 제한, 건너뛰기 제한"),
    "stability": ("재생 안정성", "끊김, 앱 실행 불가, 접속 오류, 강제 종료, 버그"),
    "sound": ("음질", "음질, 음량, 음향 효과"),
    "catalog": ("곡·콘텐츠", "곡의 수와 다양성, 해외곡, 신곡 반영 속도, 팟캐스트 등 콘텐츠"),
    "lyrics": ("가사", "가사 제공, 정확도, 싱크, 번역"),
    "discovery": ("추천·발견", "추천 품질, 자동 선곡, 새 음악 발견, 믹스·라디오"),
    "library": ("플레이리스트·보관함", "플레이리스트 만들기·편집, 재생목록, 보관함, 좋아요 목록"),
    "usability": ("UI·사용성", "화면 디자인, 메뉴 구조, 조작 편의, 검색, 위젯"),
    "device": ("기기 연동", "차량, 워치, PC, 콘솔, 스피커, 블루투스 등 다른 기기"),
    "support": ("고객센터·운영", "고객센터 응대, 운영 정책, 공정성, 이벤트 운영"),
}
ASPECT_CODES: tuple[str, ...] = tuple(ASPECTS)
POLARITIES: tuple[str, ...] = ("praise", "complaint")

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "review_id": {"type": "string"},
                    "aspects": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "aspect": {"type": "string", "enum": list(ASPECT_CODES)},
                                "polarity": {"type": "string", "enum": list(POLARITIES)},
                                "quote": {"type": "string"},
                            },
                            "required": ["aspect", "polarity", "quote"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["review_id", "aspects"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}

logger = logging.getLogger(__name__)

Row = tuple[str, str, int, str]  # review_id, app_name, rating, content


class Mention(NamedTuple):
    aspect: str
    polarity: str
    quote: str


def build_system_prompt() -> str:
    lines = "\n".join(f"- {code} ({label}): {desc}" for code, (label, desc) in ASPECTS.items())
    return f"""You extract what Korean music-streaming app reviews praise and complain about, for a CX team.

For each review, list every aspect the user clearly praises or complains about. One review can
have several mentions, including praise and complaint about different aspects, or even both about
the same aspect ("광고가 짧아서 좋지만 너무 자주 나와요" -> ads praise and ads complaint).
Aspects:
{lines}

polarity: praise = the user likes it; complaint = the user dislikes it, reports a problem, or asks
for it to be fixed or added. A feature request counts as a complaint about that aspect.
quote: the shortest exact words from the review that show the mention (at most {MAX_QUOTE} characters).
Do not guess: generic praise or anger with no aspect ("좋아요", "최악") gets an empty list.
The star rating is context only; judge from the text."""


def build_aspect_prompt(rows: Sequence[Row]) -> str:
    payload = [{"review_id": r, "app": a, "rating": s, "content": c} for r, a, s, c in rows]
    return (
        "Extract mentions for every review below. Return exactly one item per review_id, "
        "copying review_id unchanged.\n" + json.dumps(payload, ensure_ascii=False)
    )


def parse_aspect_output(stdout: str, expected_ids: set[str]) -> dict[str, list[Mention]]:
    """Return mentions per expected review id; invalid mentions and unknown ids are dropped."""
    try:
        response = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise CliError(f"CLI did not return JSON: {stdout[:200]!r}") from exc
    if not isinstance(response, dict):
        raise CliError(f"unexpected CLI response: {stdout[:200]!r}")
    if response.get("is_error"):
        raise CliError(f"CLI error: {response.get('result')}")
    structured = response.get("structured_output")
    if structured is None:
        try:
            structured = json.loads(response.get("result") or "")
        except (json.JSONDecodeError, TypeError) as exc:
            raise CliError("no structured output in CLI response") from exc
    items = structured.get("items") if isinstance(structured, dict) else None
    if not isinstance(items, list):
        raise CliError("structured output has no items list")

    out: dict[str, list[Mention]] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        rid = item.get("review_id")
        if not isinstance(rid, str) or rid not in expected_ids or rid in out:
            continue
        seen: set[tuple[str, str]] = set()
        mentions: list[Mention] = []
        for a in item.get("aspects") or []:
            if not isinstance(a, dict):
                continue
            aspect, polarity, quote = a.get("aspect"), a.get("polarity"), a.get("quote")
            if aspect not in ASPECT_CODES or polarity not in POLARITIES or (aspect, polarity) in seen:
                continue
            seen.add((aspect, polarity))
            mentions.append(Mention(aspect, polarity, str(quote or "")[:MAX_QUOTE]))
        out[rid] = mentions
    return out


def _ensure_tables(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        "CREATE TABLE IF NOT EXISTS review_aspects (review_id VARCHAR, aspect VARCHAR, "
        "polarity VARCHAR, quote VARCHAR, model VARCHAR)"
    )
    con.execute("CREATE TABLE IF NOT EXISTS aspect_done (review_id VARCHAR PRIMARY KEY, model VARCHAR)")


def pending_reviews(con: duckdb.DuckDBPyConnection, since: str, app: str | None, limit: int | None) -> list[Row]:
    _ensure_tables(con)
    sql = (
        "SELECT r.review_id, r.app_name, r.rating, r.content FROM reviews r "
        "LEFT JOIN aspect_done d USING (review_id) WHERE d.review_id IS NULL AND r.created_at >= ?"
    )
    params: list[Any] = [since]
    if app:
        sql += " AND r.app_name = ?"
        params.append(app)
    sql += " ORDER BY hash(r.review_id)"
    if limit:
        sql += f" LIMIT {int(limit)}"
    return con.execute(sql, params).fetchall()


def save_mentions(con: duckdb.DuckDBPyConnection, result: dict[str, list[Mention]], model: str) -> None:
    _ensure_tables(con)
    ids = list(result)
    if not ids:
        return
    con.execute("BEGIN")
    try:
        con.executemany("DELETE FROM review_aspects WHERE review_id = ?", [(i,) for i in ids])
        rows = [(rid, m.aspect, m.polarity, m.quote, model) for rid, ms in result.items() for m in ms]
        if rows:
            con.executemany("INSERT INTO review_aspects VALUES (?, ?, ?, ?, ?)", rows)
        con.executemany("INSERT OR REPLACE INTO aspect_done VALUES (?, ?)", [(i, model) for i in ids])
        con.execute("COMMIT")
    except Exception:
        try:
            con.execute("ROLLBACK")
        except duckdb.Error:
            logger.exception("rollback failed after a failed save")
        raise


def looks_truncated(result: dict[str, list[Mention]], min_reviews: int = 20, max_empty: float = 0.9) -> bool:
    """A chunk where almost every review came back empty is more likely a lazy or cut-off
    response than real data (a normal chunk has about a third empty). Don't mark it done."""
    if len(result) < min_reviews:
        return False
    empty = sum(1 for v in result.values() if not v)
    return empty / len(result) > max_empty


def classify(app: str | None, limit: int | None, model: str) -> None:
    tag = f"claude-cli:{model}"
    with duckdb.connect(str(DB_PATH)) as con:
        rows = pending_reviews(con, since=SINCE, app=app, limit=limit)
        logger.info("%d reviews to process since %s, %d per call", len(rows), SINCE, CHUNK_SIZE)
        done = 0
        for start in range(0, len(rows), CHUNK_SIZE):
            chunk = rows[start : start + CHUNK_SIZE]
            stdout = run_claude(build_aspect_prompt(chunk), model, schema=SCHEMA, system_prompt=build_system_prompt())
            result = parse_aspect_output(stdout, {r[0] for r in chunk})
            if not result:
                raise CliError("CLI returned no usable items for a whole chunk")
            if looks_truncated(result):
                raise CliError("almost every review in the chunk came back empty; not saved, re-run to retry")
            save_mentions(con, result, tag)
            done += len(result)
            n_mentions = sum(len(v) for v in result.values())
            logger.info("chunk %d: %d/%d reviews, %d mentions (total %d)",
                        start // CHUNK_SIZE + 1, len(result), len(chunk), n_mentions, done)
    logger.info("done: %d reviews processed this run", done)


def _positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--app", choices=["FLO", "Melon", "Spotify"])
    parser.add_argument("--limit", type=_positive_int)
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()
    try:
        classify(args.app, args.limit, args.model)
    except CliError as exc:
        raise SystemExit(f"stopped: {exc}") from exc


if __name__ == "__main__":
    main()
