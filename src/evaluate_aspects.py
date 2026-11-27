"""Compare hand-labeled mentions (50 blind reviews) with the AI's mention-level labels.

A mention is (aspect, praise|complaint) within one review. Precision = share of AI mentions that
the hand labels also have; recall = share of hand-labeled mentions the AI found.
Usage: python -m src.evaluate_aspects <folder of exported aspect_labels/*.json>
Writes data/validation/aspect_manual.csv and output/validation/aspect_accuracy*.csv.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import duckdb
import pandas as pd

from src.aspect_classify import ASPECT_CODES
from src.make_aspect_sample import SAMPLE_PATH
from src.snapshot import ANALYSIS_DB_PATH

ROOT = Path(__file__).resolve().parents[1]
MANUAL_CSV = ROOT / "data" / "validation" / "aspect_manual.csv"
OUT_DIR = ROOT / "output" / "validation"

Mentions = dict[str, set[tuple[str, str]]]
logger = logging.getLogger(__name__)


def load_manual(folder: Path) -> Mentions:
    """Read exported label docs ({id, data} wrapper or plain body); keep confirmed ones only."""
    out: Mentions = {}
    for path in sorted(folder.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        body = raw.get("data", raw) if isinstance(raw, dict) else {}
        if not body.get("done"):
            continue
        out[path.stem] = {(a, "praise") for a in body.get("praise", []) if a in ASPECT_CODES} | {
            (a, "complaint") for a in body.get("complaint", []) if a in ASPECT_CODES
        }
    return out


def _pct(num: int, den: int) -> float | None:
    return round(num / den * 100, 1) if den else None


def score(manual: Mentions, ai: Mentions) -> dict:
    ids = list(manual)
    tp = sum(len(manual[i] & ai.get(i, set())) for i in ids)
    fp = sum(len(ai.get(i, set()) - manual[i]) for i in ids)
    fn = sum(len(manual[i] - ai.get(i, set())) for i in ids)
    p, r = _pct(tp, tp + fp), _pct(tp, tp + fn)
    f1 = round(2 * p * r / (p + r), 1) if p and r else None
    return {
        "reviews": len(ids), "manual_mentions": tp + fn, "ai_mentions": tp + fp,
        "tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r, "f1": f1,
        "exact_reviews": sum(manual[i] == ai.get(i, set()) for i in ids),
    }


def _ai_mentions(ids: list[str]) -> tuple[Mentions, set[str]]:
    with duckdb.connect(str(ANALYSIS_DB_PATH), read_only=True) as con:
        done = {r[0] for r in con.execute("SELECT review_id FROM aspect_done").fetchall()}
        rows = con.execute("SELECT review_id, aspect, polarity FROM review_aspects").fetchall()
    ai: Mentions = {i: set() for i in ids if i in done}
    for rid, aspect, polarity in rows:
        if rid in ai:
            ai[rid].add((aspect, polarity))
    return ai, done


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m src.evaluate_aspects <folder of label json files>")
    manual = load_manual(Path(sys.argv[1]))
    sample = pd.read_csv(SAMPLE_PATH, encoding="utf-8-sig", dtype=str)
    manual = {i: manual[i] for i in sample["review_id"] if i in manual}
    ai, done = _ai_mentions(list(manual))
    missing = [i for i in manual if i not in done]
    if missing:
        raise SystemExit(f"{len(missing)} sample reviews have no AI labels yet; finish classification first")

    app_of = dict(zip(sample["review_id"], sample["app_name"]))
    fmt = lambda s: ",".join(sorted(f"{a}:{p}" for a, p in s))  # noqa: E731
    pd.DataFrame([{"review_id": i, "app_name": app_of[i], "manual": fmt(manual[i]), "ai": fmt(ai[i])} for i in manual]) \
        .to_csv(MANUAL_CSV, index=False, encoding="utf-8-sig")

    rows = [{"group": "all", **score(manual, ai)}]
    for pol in ("praise", "complaint"):
        m = {i: {x for x in v if x[1] == pol} for i, v in manual.items()}
        a = {i: {x for x in v if x[1] == pol} for i, v in ai.items()}
        rows.append({"group": pol, **score(m, a)})
    for app in ("FLO", "Melon", "Spotify"):
        ids = [i for i in manual if app_of[i] == app]
        rows.append({"group": app, **score({i: manual[i] for i in ids}, {i: ai[i] for i in ids})})
    summary = pd.DataFrame(rows)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    summary.to_csv(OUT_DIR / "aspect_accuracy.csv", index=False, encoding="utf-8-sig")

    diff = [{"review_id": i, "app_name": app_of[i], "missed": fmt(manual[i] - ai[i]), "extra": fmt(ai[i] - manual[i])}
            for i in manual if manual[i] != ai[i]]
    pd.DataFrame(diff).to_csv(OUT_DIR / "aspect_disagreements.csv", index=False, encoding="utf-8-sig")
    logger.info("%s\n%d reviews differ -> aspect_disagreements.csv", summary.to_string(index=False), len(diff))


if __name__ == "__main__":
    main()
