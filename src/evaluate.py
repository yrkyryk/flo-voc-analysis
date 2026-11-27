"""Compare manual labels with AI labels: accuracy, Cohen's kappa, confusion, disagreements.

Usage: python -m src.evaluate
Reads data/validation/manual_labels.csv (UTF-8 or Excel's default CP949) and AI labels from
data/analysis.duckdb. Writes results to output/validation/.
"""

from __future__ import annotations

import logging
from pathlib import Path

import duckdb
import pandas as pd

from src.make_validation_sample import OUT_PATH as MANUAL_PATH
from src.snapshot import ANALYSIS_DB_PATH
from src.taxonomy import CATEGORY_CODES, SENTIMENTS, URGENCIES

FIELDS = ("category", "sentiment", "urgency", "churn_signal")
OUT_DIR = ANALYSIS_DB_PATH.parent.parent / "output" / "validation"

_ALLOWED = {
    "my_category": set(CATEGORY_CODES),
    "my_sentiment": set(SENTIMENTS),
    "my_urgency": set(URGENCIES),
}
_TRUE = {"true", "t", "1", "y", "yes", "o", "예", "네", "있음"}
_FALSE = {"false", "f", "0", "n", "no", "x", "아니오", "아니요", "없음"}
_MANUAL_COLS = [f"my_{f}" for f in FIELDS]

logger = logging.getLogger(__name__)


def _parse_bool(value: str, review_id: str) -> bool:
    v = value.strip().lower()
    if v in _TRUE:
        return True
    if v in _FALSE:
        return False
    raise ValueError(f"review {review_id}: my_churn_signal must be TRUE/FALSE, got {value!r}")


def normalize_manual(df: pd.DataFrame) -> pd.DataFrame:
    """Clean manual labels; drop rows left blank; raise on typos or half-filled rows."""
    text = df.assign(**{c: df[c].fillna("").astype(str).str.strip().str.lower() for c in _MANUAL_COLS})
    filled = text[_MANUAL_COLS].ne("")
    text = text[filled.any(axis=1)]

    rows = []
    for rec in text.to_dict("records"):
        rid = str(rec["review_id"])
        empty = [c for c in _MANUAL_COLS if rec[c] == ""]
        if empty:
            raise ValueError(f"review {rid}: missing {', '.join(empty)}")
        for col, allowed in _ALLOWED.items():
            if rec[col] not in allowed:
                raise ValueError(f"review {rid}: {col} {rec[col]!r} not in {sorted(allowed)}")
        rows.append({**rec, "review_id": rid, "my_churn_signal": _parse_bool(rec["my_churn_signal"], rid)})
    return pd.DataFrame(rows, columns=list(df.columns))


def compare(manual: pd.DataFrame, ai: pd.DataFrame) -> pd.DataFrame:
    merged = manual.merge(ai, on="review_id", how="left", indicator=True)
    missing = merged.loc[merged["_merge"] == "left_only", "review_id"].tolist()
    if missing:
        raise ValueError(f"no AI label for {len(missing)} reviews, e.g. {missing[:3]}")
    merged = merged.drop(columns="_merge")
    return merged.assign(
        **{f"{f}_match": merged[f"my_{f}"].astype(str) == merged[f].astype(str) for f in FIELDS}
    )


def cohen_kappa(a: pd.Series, b: pd.Series) -> float:
    """Agreement beyond chance: 1 = perfect, 0 = chance level."""
    a, b = a.astype(str), b.astype(str)
    observed = (a == b).mean()
    labels = set(a) | set(b)
    expected = sum((a == lb).mean() * (b == lb).mean() for lb in labels)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def summarize(compared: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "field": f,
            "n": len(compared),
            "matches": int(compared[f"{f}_match"].sum()),
            "accuracy_pct": round(compared[f"{f}_match"].mean() * 100, 1),
            "kappa": round(cohen_kappa(compared[f"my_{f}"], compared[f]), 2),
        }
        for f in FIELDS
    ])


def _read_manual(path: Path) -> pd.DataFrame:
    for encoding in ("utf-8-sig", "cp949"):
        try:
            return pd.read_csv(path, encoding=encoding, dtype=str, keep_default_na=False)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"cannot decode {path}; save it as CSV UTF-8")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    manual = normalize_manual(_read_manual(MANUAL_PATH))
    if manual.empty:
        raise SystemExit(f"no manual labels filled in yet: {MANUAL_PATH}")
    with duckdb.connect(str(ANALYSIS_DB_PATH), read_only=True) as con:
        ai = con.execute(
            "SELECT review_id, category, sentiment, urgency, churn_signal FROM review_labels"
        ).df()
    compared = compare(manual, ai)
    summary = summarize(compared)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    summary.to_csv(OUT_DIR / "accuracy_summary.csv", index=False, encoding="utf-8-sig")
    confusion = pd.crosstab(compared["my_category"], compared["category"], rownames=["manual"], colnames=["ai"])
    confusion.to_csv(OUT_DIR / "category_confusion.csv", encoding="utf-8-sig")
    per_cat = (
        compared.groupby("my_category")["category_match"].agg(["size", "mean"])
        .rename(columns={"size": "n", "mean": "recall"}).assign(recall=lambda d: (d["recall"] * 100).round(1))
        .sort_values("n", ascending=False)
    )
    per_cat.to_csv(OUT_DIR / "category_recall.csv", encoding="utf-8-sig")
    wrong = compared[~compared[[f"{f}_match" for f in FIELDS]].all(axis=1)]
    wrong[["review_id", "rating", "content", *[c for f in FIELDS for c in (f"my_{f}", f)]]].to_csv(
        OUT_DIR / "disagreements.csv", index=False, encoding="utf-8-sig"
    )

    logger.info("labeled reviews: %d\n%s", len(manual), summary.to_string(index=False))
    logger.info("\nper-category recall (manual label = truth)\n%s", per_cat.to_string())
    logger.info("\n%d reviews with any disagreement -> %s", len(wrong), OUT_DIR / "disagreements.csv")


if __name__ == "__main__":
    main()
