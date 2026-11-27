"""Copy labels clicked in the labeling page into data/validation/manual_labels.csv.

The page saves one document per review in its `labels` collection. Claude exports that collection
to a folder of JSON files (one per review id), then:
Usage: python -m src.import_labels <folder with labels/*.json>
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import pandas as pd

from src.make_validation_sample import OUT_PATH as MANUAL_PATH

FIELDS = ("category", "sentiment", "urgency", "churn_signal")

logger = logging.getLogger(__name__)


def load_label_files(folder: Path) -> dict[str, dict]:
    """Read every <review_id>.json; accepts a {id, data} wrapper or a plain body."""
    out: dict[str, dict] = {}
    for path in sorted(folder.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        body = raw.get("data", raw) if isinstance(raw, dict) else {}
        out[path.stem] = body
    return out


def merge_labels(manual: pd.DataFrame, labels: dict[str, dict]) -> pd.DataFrame:
    """Return a copy of manual with my_* filled for reviews whose four labels are all present."""
    def cell(review_id: str, field: str, current: str) -> str:
        body = labels.get(review_id) or {}
        if any(body.get(f) is None for f in FIELDS):
            return current
        value = body[field]
        if field == "churn_signal":
            return "TRUE" if value is True else "FALSE"
        return str(value)

    return manual.assign(**{
        f"my_{f}": [cell(rid, f, cur) for rid, cur in zip(manual["review_id"], manual[f"my_{f}"])]
        for f in FIELDS
    })


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m src.import_labels <folder of label json files>")
    labels = load_label_files(Path(sys.argv[1]))
    manual = pd.read_csv(MANUAL_PATH, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    merged = merge_labels(manual, labels)
    merged.to_csv(MANUAL_PATH, index=False, encoding="utf-8-sig")
    filled = (merged["my_category"] != "").sum()
    logger.info("label files: %d, rows filled in %s: %d/%d", len(labels), MANUAL_PATH.name, filled, len(merged))


if __name__ == "__main__":
    main()
