"""Collect recent Google Play reviews for FLO and competitor apps.

Usage: python -m src.collect_reviews
"""

from __future__ import annotations

import logging
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
from google_play_scraper import Sort, reviews

APPS: dict[str, str] = {
    "FLO": "skplanet.musicmate",
    "Melon": "com.iloen.melon",
    "Spotify": "com.spotify.music",
}
# FLO has ~300 reviews/year, so the window starts in 2024 to get enough volume.
SINCE = datetime(2024, 1, 1)
# Competitors have far more reviews; cap them to keep LLM classification cheap.
MAX_REVIEWS: dict[str, int] = {"FLO": 5000, "Melon": 3000, "Spotify": 3000}
BATCH_SIZE = 200
PII_COLUMNS = ("userName", "userImage")
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

logger = logging.getLogger(__name__)


def fetch_reviews(package_id: str, since: datetime, max_reviews: int) -> pd.DataFrame:
    """Page through newest reviews until older than `since` or `max_reviews` reached."""
    collected: list[dict] = []
    token = None
    while len(collected) < max_reviews:
        batch, token = reviews(
            package_id,
            lang="ko",
            country="kr",
            sort=Sort.NEWEST,
            count=BATCH_SIZE,
            continuation_token=token,
        )
        if not batch:
            break
        collected = [*collected, *batch]
        oldest = min(r["at"] for r in batch)
        logger.info("%s: %d reviews (oldest %s)", package_id, len(collected), oldest.date())
        if oldest < since or token is None:
            break
        time.sleep(0.5)
    df = pd.DataFrame(collected[:max_reviews])
    # Privacy: never persist reviewer identity, even in raw files.
    return df.drop(columns=[c for c in PII_COLUMNS if c in df.columns])


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for app_name, package_id in APPS.items():
        try:
            df = fetch_reviews(package_id, SINCE, MAX_REVIEWS[app_name])
        except Exception:
            logger.exception("failed to collect %s", app_name)
            continue
        if df.empty:
            logger.error("no reviews fetched for %s; keeping existing raw file", app_name)
            continue
        out = RAW_DIR / f"{app_name}.csv"
        df.to_csv(out, index=False, encoding="utf-8-sig")
        logger.info("saved %d rows to %s", len(df), out)


if __name__ == "__main__":
    main()
