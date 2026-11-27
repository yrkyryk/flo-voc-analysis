"""Run every .sql file in a folder against the analysis DB; print results and save CSVs.

Usage: python -m src.run_sql sql/flo
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import duckdb

from src.snapshot import ANALYSIS_DB_PATH

OUTPUT_ROOT = ANALYSIS_DB_PATH.parent.parent / "output"

logger = logging.getLogger(__name__)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()

    files = sorted(args.folder.glob("*.sql"))
    if not files:
        raise SystemExit(f"no .sql files in {args.folder}")
    out_dir = OUTPUT_ROOT / args.folder.name
    out_dir.mkdir(parents=True, exist_ok=True)

    with duckdb.connect(str(ANALYSIS_DB_PATH), read_only=True) as con:
        for path in files:
            df = con.execute(path.read_text(encoding="utf-8")).df()
            df.to_csv(out_dir / f"{path.stem}.csv", index=False, encoding="utf-8-sig")
            logger.info("\n=== %s (%d rows)\n%s", path.stem, len(df), df.to_string(index=False))


if __name__ == "__main__":
    main()
