"""Classify reviews through the Claude Code CLI (`claude -p`), billed to the logged-in subscription.

Sends reviews in chunks so ~7,000 reviews take ~140 calls. Labels are saved after every
chunk, so the run can be stopped (Ctrl+C, usage limit) and resumed: only unlabeled reviews
are sent again.

Usage:
  python -m src.cli_classify --app FLO --limit 20     # trial run
  python -m src.cli_classify                          # everything still unlabeled
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import duckdb

from src.classify import (
    LABEL_SCHEMA,
    ReviewLabel,
    _save_labels,
    _unlabeled_reviews,
    build_system_prompt,
    parse_label,
)
from src.load_db import DB_PATH

MODEL = "sonnet"  # CLI alias; uses the subscription, not API credits
CHUNK_SIZE = 50
TIMEOUT_SECONDS = 600

CHUNK_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "labels": {
            "type": "array",
            "items": {
                **LABEL_SCHEMA,
                "properties": {"review_id": {"type": "string"}, **LABEL_SCHEMA["properties"]},
                "required": ["review_id", *LABEL_SCHEMA["required"]],
            },
        }
    },
    "required": ["labels"],
    "additionalProperties": False,
}

logger = logging.getLogger(__name__)

Row = tuple[str, str, int, str]  # review_id, app_name, rating, content


class CliError(RuntimeError):
    """The CLI call failed (auth, usage limit, bad output). Stop and let the user fix it."""


def build_chunk_prompt(rows: Sequence[Row]) -> str:
    payload = [
        {"review_id": rid, "app": app, "rating": rating, "content": content}
        for rid, app, rating, content in rows
    ]
    return (
        "Label every review below. Return exactly one item per review_id, "
        "copying review_id unchanged.\n"
        + json.dumps(payload, ensure_ascii=False)
    )


def _extract_labels(response: dict[str, Any]) -> list[Any]:
    structured = response.get("structured_output")
    if structured is None:
        try:
            structured = json.loads(response.get("result") or "")
        except json.JSONDecodeError as exc:
            raise CliError("no structured output in CLI response") from exc
    labels = structured.get("labels") if isinstance(structured, dict) else None
    if not isinstance(labels, list):
        raise CliError("structured output has no labels list")
    return labels


def parse_cli_output(stdout: str, expected_ids: set[str]) -> list[tuple[str, ReviewLabel]]:
    """Return valid labels for expected ids; first occurrence wins, junk is skipped."""
    try:
        response = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise CliError(f"CLI did not return JSON: {stdout[:200]!r}") from exc
    if not isinstance(response, dict):
        raise CliError(f"unexpected CLI response: {stdout[:200]!r}")
    if response.get("is_error"):
        raise CliError(f"CLI error: {response.get('result')}")

    out: list[tuple[str, ReviewLabel]] = []
    seen: set[str] = set()
    for item in _extract_labels(response):
        if not isinstance(item, dict):
            continue
        rid = item.get("review_id")
        if not isinstance(rid, str) or rid not in expected_ids or rid in seen:
            continue
        fields = {k: v for k, v in item.items() if k != "review_id"}
        try:
            label = parse_label(json.dumps(fields))
        except ValueError:
            logger.warning("invalid label for %s: %s", rid, fields)
            continue
        seen.add(rid)
        out.append((rid, label))
    return out


def run_claude(
    prompt: str,
    model: str,
    schema: dict[str, Any] | None = None,
    system_prompt: str | None = None,
) -> str:
    exe = shutil.which("claude")
    if exe is None:
        raise CliError("claude CLI not found on PATH")
    if os.name == "nt" and Path(exe).suffix.lower() != ".exe":
        # A .cmd shim goes through cmd.exe, which mangles the JSON/Korean argv.
        raise CliError(f"expected claude.exe, found {exe}")
    cmd = [
        exe, "-p",
        "--model", model,
        "--output-format", "json",
        "--json-schema", json.dumps(schema or CHUNK_SCHEMA),
        "--system-prompt", system_prompt or build_system_prompt(),
        "--tools", "",
        "--strict-mcp-config",
        "--disable-slash-commands",
        "--no-session-persistence",
        "--setting-sources", "",  # no user/project settings, hooks or plugins
    ]  # fmt: skip
    try:
        # Empty cwd so the project's CLAUDE.md is not loaded into every call.
        with tempfile.TemporaryDirectory() as empty_dir:
            proc = subprocess.run(
                cmd, input=prompt, capture_output=True, text=True, cwd=empty_dir,
                encoding="utf-8", timeout=TIMEOUT_SECONDS, check=False,
            )  # fmt: skip
    except subprocess.TimeoutExpired as exc:
        raise CliError(f"CLI timed out after {TIMEOUT_SECONDS}s") from exc
    if not proc.stdout.strip():
        raise CliError(f"CLI exited {proc.returncode} with no output: {proc.stderr[:300]}")
    return proc.stdout


def classify(app: str | None, limit: int | None, model: str) -> None:
    with duckdb.connect(str(DB_PATH)) as con:
        rows = _unlabeled_reviews(con, app=app, limit=limit)
        logger.info("%d unlabeled reviews, %d per call", len(rows), CHUNK_SIZE)
        total = 0
        for start in range(0, len(rows), CHUNK_SIZE):
            chunk = rows[start : start + CHUNK_SIZE]
            labels = parse_cli_output(run_claude(build_chunk_prompt(chunk), model), {r[0] for r in chunk})
            if not labels:
                # Something is systematically wrong; don't burn quota on the remaining chunks.
                raise CliError("CLI returned no usable labels for a whole chunk")
            _save_labels(con, [(rid, lb, f"claude-cli:{model}") for rid, lb in labels])
            total += len(labels)
            missing = len(chunk) - len(labels)
            logger.info(
                "chunk %d: %d/%d labeled%s (total %d)",
                start // CHUNK_SIZE + 1, len(labels), len(chunk),
                f", {missing} missing (retried next run)" if missing else "", total,
            )  # fmt: skip
    logger.info("done: %d labeled this run", total)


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
        # Labels saved so far are kept; re-running continues from where it stopped.
        raise SystemExit(f"stopped: {exc}") from exc


if __name__ == "__main__":
    main()
