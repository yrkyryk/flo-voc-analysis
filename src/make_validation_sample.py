"""Export a rating-stratified FLO sample for manual labeling (AI accuracy check).

Usage: python -m src.make_validation_sample
Fill the my_* columns in Excel, save as CSV (UTF-8), keep the file name.
"""

from __future__ import annotations

import logging

import duckdb
import pandas as pd

from src.load_db import DB_PATH
from src.taxonomy import CATEGORIES, SENTIMENTS, URGENCIES

OUT_DIR = DB_PATH.parent / "validation"
OUT_PATH = OUT_DIR / "manual_labels.csv"
GUIDE_PATH = OUT_DIR / "labeling_guide.md"
PER_RATING = 20  # 5 ratings x 20 = 100 reviews

logger = logging.getLogger(__name__)


def build_guide() -> str:
    cats = "\n".join(f"| {code} | {label} | {d} |" for code, (label, d) in CATEGORIES.items())
    return f"""# 수작업 라벨링 가이드

각 리뷰를 읽고 `my_*` 열을 채웁니다. AI에게 준 기준과 같습니다.

## my_category (하나만)
여러 문제가 있으면 가장 크게 불만인 것, 또는 먼저 언급한 것을 고릅니다.

| 코드 | 이름 | 기준 |
|---|---|---|
{cats}

## my_sentiment
{" / ".join(SENTIMENTS)}

## my_urgency
- high: 돈을 잃었거나(원치 않은 결제, 환불 거부) 앱을 아예 못 씀
- medium: 분명한 불편이 있지만 사용은 가능
- low: 제안, 사소한 바람, 칭찬

허용 값: {" / ".join(URGENCIES)}

## my_churn_signal
해지했거나, 해지·이탈·다른 앱으로 갈아탄다고 말하면 TRUE, 아니면 FALSE
"""


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    if OUT_PATH.exists():
        raise SystemExit(f"{OUT_PATH} already exists; not overwriting manual labels")
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        df = con.execute(
            """
            SELECT review_id, rating, content
            FROM (
              SELECT *, ROW_NUMBER() OVER (PARTITION BY rating ORDER BY hash(review_id)) AS rn
              FROM reviews WHERE app_name = 'FLO'
            )
            WHERE rn <= ?
            ORDER BY hash(review_id)
            """,
            [PER_RATING],
        ).df()
    df = df.assign(my_category="", my_sentiment="", my_urgency="", my_churn_signal="")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_PATH, index=False, encoding="utf-8-sig")
    GUIDE_PATH.write_text(build_guide(), encoding="utf-8")
    logger.info("wrote %d reviews to %s", len(df), OUT_PATH)


if __name__ == "__main__":
    main()
