"""Rule-based correction of AI urgency labels.

Validation on 100 hand-labeled reviews showed the AI rates urgency one level lower than the
labeling guide intends. The rules below come straight from the guide's definitions, not from
the disagreement list:
- high: money lost (paid but no pass, refund, double charge) or the app is unusable
  (won't start/play/connect, crashes, frozen)
- medium: any clear complaint; "low" is reserved for suggestions, minor wishes and praise

Usage: python -m src.urgency_rules
  Writes table review_urgency_adj into data/analysis.duckdb (rerun after src.snapshot),
  output/validation/urgency_rules_eval.csv and output/flo/04b_reply_speed_adjusted.csv.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

import duckdb
import pandas as pd

from src.evaluate import ANALYSIS_DB_PATH, MANUAL_PATH, OUT_DIR, _read_manual, cohen_kappa, normalize_manual

HIGH_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p)
    for p in (
        # money lost
        r"결제\s*(는|가|를)?\s*(됐|되었|했)[^.\n]{0,25}(이용권|못\s*듣|안\s*(와|돼|되|됨|됩)|없(어|네|다|음|습|대))",
        r"이용권(이|은)?\s*(안\s*(와|들어)|없|사라)",
        r"환불",
        r"(이중|중복|두\s*번)\s*결제",
        r"(모르게|몰래|원치\s*않)[^.\n]{0,10}결제",
        # app unusable: "안" must be followed by a verb, so "연결 안정적" or "안 끊겨" do not match
        r"(실행|재생|접속|로그인|연결)(이|은|도|가)?\s*((자꾸|계속|아예|전혀)\s*)?"
        r"(안\s*(돼|되|됨|됩|열|나|켜|들어|와)|불가|못\s*(해|하)|되지\s*않)",
        r"꺼져|꺼짐|꺼지고|꺼집니다",
        r"튕기|튕겨|튕김",
        r"강제\s*종료",
        r"먹통",
        r"못\s*(듣|들어|들었|써|쓰)(?!\s*봤)",
    )
)

SQL_REPLY_ADJUSTED = Path(__file__).resolve().parents[1] / "sql" / "flo" / "04b_reply_speed_adjusted.sql"
REPLY_OUT = Path(__file__).resolve().parents[1] / "output" / "flo" / "04b_reply_speed_adjusted.csv"

logger = logging.getLogger(__name__)


def adjust_urgency(content: str | None, sentiment: str, urgency: str) -> tuple[str, str]:
    """Return (adjusted urgency, rule name or '' when unchanged)."""
    if urgency == "high" or sentiment != "negative":
        return urgency, ""
    text = content if isinstance(content, str) else ""
    if any(p.search(text) for p in HIGH_PATTERNS):
        return "high", "high_keyword"
    if urgency == "low":
        return "medium", "negative_not_low"
    return urgency, ""


def apply_rules(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of df with urgency_adj and urgency_rule columns."""
    results = [adjust_urgency(c, s, u) for c, s, u in zip(df["content"], df["sentiment"], df["urgency"])]
    return df.assign(urgency_adj=[r[0] for r in results], urgency_rule=[r[1] for r in results])


def evaluate_on_manual(manual: pd.DataFrame, adjusted: pd.DataFrame) -> pd.DataFrame:
    """Accuracy, kappa and high recall of AI urgency before and after the rules."""
    merged = manual.merge(adjusted[["review_id", "urgency", "urgency_adj"]], on="review_id", how="inner")
    if len(merged) != len(manual):
        raise ValueError(f"{len(manual) - len(merged)} manual reviews have no AI label")
    truth = merged["my_urgency"]
    is_high = truth == "high"
    return pd.DataFrame([
        {
            "version": name,
            "n": len(merged),
            "accuracy_pct": round((merged[col] == truth).mean() * 100, 1),
            "kappa": round(cohen_kappa(truth, merged[col]), 2),
            "high_recall_pct": round((merged.loc[is_high, col] == "high").mean() * 100, 1),
            "high_precision_pct": round((truth[merged[col] == "high"] == "high").mean() * 100, 1),
        }
        for name, col in (("before", "urgency"), ("after", "urgency_adj"))
    ])


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with duckdb.connect(str(ANALYSIS_DB_PATH)) as con:
        labels = con.execute(
            """SELECT l.review_id, r.app_name, r.content, l.sentiment, l.urgency
               FROM review_labels l JOIN reviews r USING (review_id)"""
        ).df()
        adjusted = apply_rules(labels)
        table = adjusted[["review_id", "urgency", "urgency_adj", "urgency_rule"]]
        con.register("adjusted_df", table)
        con.execute("CREATE OR REPLACE TABLE review_urgency_adj AS SELECT * FROM adjusted_df")
        reply = con.execute(SQL_REPLY_ADJUSTED.read_text(encoding="utf-8")).df()

    manual = normalize_manual(_read_manual(MANUAL_PATH))
    if manual.empty:
        raise SystemExit(f"no manual labels filled in yet: {MANUAL_PATH}")
    evaluation = evaluate_on_manual(manual, adjusted)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    evaluation.to_csv(OUT_DIR / "urgency_rules_eval.csv", index=False, encoding="utf-8-sig")
    REPLY_OUT.parent.mkdir(parents=True, exist_ok=True)
    reply.to_csv(REPLY_OUT, index=False, encoding="utf-8-sig")

    flo = adjusted[adjusted["app_name"] == "FLO"]
    logger.info("rules changed %d of %d FLO labels: %s", (flo["urgency_rule"] != "").sum(), len(flo),
                flo["urgency_rule"].value_counts().to_dict())
    logger.info("\nmanual 100 before/after\n%s", evaluation.to_string(index=False))
    logger.info("\nFLO reply speed by adjusted urgency\n%s", reply.to_string(index=False))


if __name__ == "__main__":
    main()
