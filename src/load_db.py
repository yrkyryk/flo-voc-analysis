"""Clean raw review CSVs and load them into DuckDB table `reviews`.

Usage: python -m src.load_db
"""

from __future__ import annotations

import logging
from pathlib import Path

import duckdb
import pandas as pd

from src.clean import clean_reviews
from src.collect_reviews import APPS, RAW_DIR, SINCE

DB_PATH = RAW_DIR.parent / "flo_voc.duckdb"
CLEAN_PATH = RAW_DIR.parent / "reviews_clean.csv"

logger = logging.getLogger(__name__)


TEXT_DTYPES = {"reviewId": str, "content": str, "appVersion": str, "replyContent": str}


def read_raw(path: Path) -> pd.DataFrame:
    """Read a raw CSV keeping text as-is (e.g. a review saying "None" or version "7.10")."""
    return pd.read_csv(
        path,
        encoding="utf-8-sig",
        dtype=TEXT_DTYPES,
        keep_default_na=False,
        na_values=[""],
    )


def build_reviews(raw_dir: Path) -> pd.DataFrame:
    missing = [name for name in APPS if not (raw_dir / f"{name}.csv").exists()]
    if missing:
        # Fail loudly instead of silently replacing the table without these apps.
        raise FileNotFoundError(f"missing raw files for: {', '.join(missing)}")
    frames = [
        clean_reviews(read_raw(raw_dir / f"{name}.csv"), name, since=SINCE) for name in APPS
    ]
    return pd.concat(frames, ignore_index=True)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    df = build_reviews(RAW_DIR)
    df.to_csv(CLEAN_PATH, index=False, encoding="utf-8-sig")
    with duckdb.connect(str(DB_PATH)) as con:
        con.execute("CREATE OR REPLACE TABLE reviews AS SELECT * FROM df")
        count = con.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
    logger.info("loaded %d rows into %s", count, DB_PATH)


if __name__ == "__main__":
    main()
