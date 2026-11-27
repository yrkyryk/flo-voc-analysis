"""Copy reviews + labels into a separate analysis DB.

The classifier keeps the main DB locked while it runs, so SQL analysis reads this copy.
Re-run after classification finishes to refresh it.

Usage: python -m src.snapshot
"""

from __future__ import annotations

import logging

import duckdb

from src.load_db import DB_PATH

ANALYSIS_DB_PATH = DB_PATH.parent / "analysis.duckdb"

logger = logging.getLogger(__name__)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    with duckdb.connect(str(ANALYSIS_DB_PATH)) as con:
        con.execute(f"ATTACH '{DB_PATH.as_posix()}' AS src (READ_ONLY)")
        for table in ("reviews", "review_labels"):
            con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM src.{table}")
        # Mention-level labels (src.aspect_classify) exist only after that job has run.
        present = {r[0] for r in con.execute(
            "SELECT table_name FROM duckdb_tables() WHERE database_name = 'src'").fetchall()}
        for table in ("review_aspects", "aspect_done"):
            if table in present:
                con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM src.{table}")
        con.execute("DETACH src")
        counts = con.execute(
            "SELECT r.app_name, COUNT(l.review_id), COUNT(*) FROM reviews r "
            "LEFT JOIN review_labels l USING (review_id) GROUP BY 1 ORDER BY 1"
        ).fetchall()
    for app, labeled, total in counts:
        logger.info("%s: %d/%d labeled", app, labeled, total)


if __name__ == "__main__":
    main()
