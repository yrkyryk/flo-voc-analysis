"""Draw the blind validation sample for mention-level labels and build the labeling page.

50 reviews from the comparison window (FLO 17, Melon 17, Spotify 16), at least 10 characters.
Writes data/validation/aspect_sample.csv and labeler/aspect.html (no AI output on the page).
Usage: python -m src.make_aspect_sample
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import duckdb
import pandas as pd

from src.aspect_classify import ASPECTS, SINCE
from src.snapshot import ANALYSIS_DB_PATH

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PATH = ROOT / "data" / "validation" / "aspect_sample.csv"
TEMPLATE = ROOT / "labeler" / "aspect_template.html"
PAGE = ROOT / "labeler" / "aspect.html"
PER_APP = {"FLO": 17, "Melon": 17, "Spotify": 16}

logger = logging.getLogger(__name__)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with duckdb.connect(str(ANALYSIS_DB_PATH), read_only=True) as con:
        parts = [
            con.execute(
                "SELECT review_id, app_name, rating, content FROM reviews "
                "WHERE app_name = ? AND created_at >= ? AND length(content) >= 10 "
                "ORDER BY hash(review_id || 'aspect-v1') LIMIT ?",
                [app, SINCE, n],
            ).df()
            for app, n in PER_APP.items()
        ]
    sample = pd.concat(parts, ignore_index=True).sample(frac=1, random_state=7).reset_index(drop=True)
    SAMPLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    sample.to_csv(SAMPLE_PATH, index=False, encoding="utf-8-sig")
    payload = json.dumps(
        {"reviews": sample.drop(columns=["app_name"]).to_dict("records"),
         "aspects": [[code, label, desc] for code, (label, desc) in ASPECTS.items()]},
        ensure_ascii=False,
    ).replace("<", "\\u003c")
    PAGE.write_text(TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", payload), encoding="utf-8")
    logger.info("sample %d reviews -> %s, page -> %s", len(sample), SAMPLE_PATH.name, PAGE)


if __name__ == "__main__":
    main()
