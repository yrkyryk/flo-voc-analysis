"""Pure cleaning functions for raw Google Play reviews."""

from __future__ import annotations

import re
from datetime import datetime

import pandas as pd

REQUIRED_COLUMNS = (
    "reviewId",
    "content",
    "score",
    "thumbsUpCount",
    "appVersion",
    "at",
    "replyContent",
    "repliedAt",
)

COLUMN_MAP = {
    "reviewId": "review_id",
    "score": "rating",
    "thumbsUpCount": "thumbs_up",
    "appVersion": "app_version",
    "at": "created_at",
    "replyContent": "reply_content",
    "repliedAt": "replied_at",
}

OUTPUT_COLUMNS = [
    "review_id",
    "app_name",
    "rating",
    "content",
    "content_length",
    "thumbs_up",
    "app_version",
    "created_at",
    "reply_content",
    "replied_at",
]

_WHITESPACE = re.compile(r"\s+")


def normalize_text(value: object) -> str:
    """Collapse whitespace and turn missing values into an empty string."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return _WHITESPACE.sub(" ", str(value)).strip()


def clean_reviews(raw: pd.DataFrame, app_name: str, since: datetime) -> pd.DataFrame:
    """Return a cleaned copy of raw reviews. User names are dropped for privacy."""
    missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing:
        raise ValueError(f"missing required columns: {', '.join(missing)}")

    df = raw.loc[:, list(REQUIRED_COLUMNS)].rename(columns=COLUMN_MAP)
    df = df.assign(
        content=df["content"].map(normalize_text),
        created_at=pd.to_datetime(df["created_at"]),
        replied_at=pd.to_datetime(df["replied_at"]),
        app_name=app_name,
    )
    df = df[(df["content"] != "") & (df["created_at"] >= pd.Timestamp(since))]
    df = df.drop_duplicates(subset="review_id", keep="first")
    df = df.assign(content_length=df["content"].str.len())
    return df.loc[:, OUTPUT_COLUMNS].reset_index(drop=True)
