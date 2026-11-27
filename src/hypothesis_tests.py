"""Test the 2026 Q3 rating-drop hypothesis with plain statistics.

Periods: base = before 2026-07-01, q3 = 2026-07-01 ~ 2026-09-30, q4 = from 2026-10-01.
- permutation_pvalue: is a group's mean rating lower than another's by more than chance?
- category_contribution: split the mean-rating change into "more reviews of a low-rated type"
  (mix) and "the same type got rated lower" (rate). The two columns sum to the mean change.
Usage: python -m src.hypothesis_tests
Writes output/flo/hypothesis_tests.csv and output/flo/hypothesis_contribution.csv.
"""

from __future__ import annotations

import logging

import duckdb
import numpy as np
import pandas as pd

from src.run_sql import OUTPUT_ROOT
from src.snapshot import ANALYSIS_DB_PATH

N_ITER = 20_000
SEED = 0
Q3_START, Q4_START = "2026-07-01", "2026-10-01"

logger = logging.getLogger(__name__)


def permutation_pvalue(
    a: np.ndarray, b: np.ndarray, n_iter: int = N_ITER, seed: int = SEED
) -> tuple[float, float]:
    """One-sided test: share of random relabelings whose mean(a) - mean(b) is as low as observed."""
    if len(a) == 0 or len(b) == 0:
        raise ValueError("both groups need at least one rating")
    rng = np.random.default_rng(seed)
    observed = float(a.mean() - b.mean())
    pool = np.concatenate([a, b]).astype(float)
    k = len(a)
    hits = 0
    for _ in range(n_iter):
        shuffled = rng.permutation(pool)
        if shuffled[:k].mean() - shuffled[k:].mean() <= observed + 1e-12:
            hits += 1
    # +1 on both sides: the observed labeling counts as one permutation, so p is never exactly 0.
    return round(observed, 3), round((hits + 1) / (n_iter + 1), 5)


def category_contribution(base: pd.DataFrame, target: pd.DataFrame) -> pd.DataFrame:
    """Per category: shares, mean ratings, mix_effect and rate_effect (sum = mean change)."""
    base = base.dropna(subset=["category"])
    target = target.dropna(subset=["category"])
    s_b = base["category"].value_counts(normalize=True)
    s_t = target["category"].value_counts(normalize=True)
    r_b = base.groupby("category")["rating"].mean()
    r_t = target.groupby("category")["rating"].mean()
    r_bar = base["rating"].mean()
    rows = []
    for cat in sorted(set(s_b.index) | set(s_t.index)):
        share_b, share_t = float(s_b.get(cat, 0.0)), float(s_t.get(cat, 0.0))
        rating_t = r_t.get(cat)
        # A type absent in base has no base rating; use its target rating so its effect is all mix.
        rating_b = r_b.get(cat, rating_t)
        rows.append({
            "category": cat,
            "share_base_pct": round(share_b * 100, 1),
            "share_target_pct": round(share_t * 100, 1),
            "rating_base": round(float(r_b[cat]), 2) if cat in r_b.index else None,
            "rating_target": None if rating_t is None else round(float(rating_t), 2),
            "mix_effect": (share_t - share_b) * (rating_b - r_bar),
            "rate_effect": 0.0 if rating_t is None else share_t * (rating_t - rating_b),
        })
    out = pd.DataFrame(rows)
    delta = target["rating"].mean() - r_bar
    assert abs(out["mix_effect"].sum() + out["rate_effect"].sum() - delta) < 1e-9
    return out


def rating_without(target: pd.DataFrame, category: str) -> float:
    """Mean rating of the target period after removing one review type."""
    return float(target.loc[target["category"] != category, "rating"].mean())


def _load() -> pd.DataFrame:
    with duckdb.connect(str(ANALYSIS_DB_PATH), read_only=True) as con:
        return con.execute(
            f"""
            SELECT r.rating, l.category,
                   CASE WHEN r.created_at >= DATE '{Q4_START}' THEN 'q4'
                        WHEN r.created_at >= DATE '{Q3_START}' THEN 'q3'
                        ELSE 'base' END AS period
            FROM reviews r JOIN review_labels l USING (review_id)
            WHERE r.app_name = 'FLO'
            """
        ).df()


def _tests(df: pd.DataFrame) -> pd.DataFrame:
    base, q3, q4 = (df[df.period == p] for p in ("base", "q3", "q4"))
    def no_billing(frame: pd.DataFrame) -> pd.DataFrame:
        return frame[frame["category"] != "billing"]

    cases = [
        ("q3_vs_base", "3분기 별점이 이전보다 낮은가", q3, base),
        ("q3_vs_base_without_billing", "결제 리뷰를 양쪽에서 빼도 낮은가", no_billing(q3), no_billing(base)),
        ("q3_vs_q4", "4분기에 반등했는가 (3분기가 4분기보다 낮은가)", q3, q4),
    ]
    rows = []
    for key, question, a, b in cases:
        diff, p = permutation_pvalue(a["rating"].to_numpy(), b["rating"].to_numpy())
        rows.append({"key": key, "question": question, "n_a": len(a), "n_b": len(b),
                     "mean_a": round(a.rating.mean(), 2), "mean_b": round(b.rating.mean(), 2),
                     "diff": diff, "p_value": p})
    share_base = (base["category"] == "billing").mean()
    q3_billing, q3_rest = q3[q3.category == "billing"], q3[q3.category != "billing"]
    if q3_billing.empty or q3_rest.empty:
        raise ValueError("Q3 needs both billing and non-billing reviews for the counterfactual")
    counterfactual = share_base * q3_billing.rating.mean() + (1 - share_base) * q3_rest.rating.mean()
    rows.append({"key": "q3_if_billing_share_normal", "question": "결제 비중이 평소(이전 기간) 수준이었다면",
                 "mean_a": round(counterfactual, 2), "mean_b": round(base.rating.mean(), 2)})
    # Covered by q3_vs_base_without_billing (billing removed on both sides); kept as a plain number.
    rows.append({"key": "q3_without_billing", "question": "3분기에서 결제 리뷰를 모두 빼면 (비교: 이전 기간도 결제 제외)",
                 "mean_a": round(rating_without(q3, "billing"), 2),
                 "mean_b": round(no_billing(base).rating.mean(), 2)})
    return pd.DataFrame(rows)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    df = _load()
    out_dir = OUTPUT_ROOT / "flo"
    out_dir.mkdir(parents=True, exist_ok=True)
    tests = _tests(df)
    contrib = category_contribution(df[df.period == "base"], df[df.period == "q3"])
    contrib["total_effect"] = contrib["mix_effect"] + contrib["rate_effect"]
    contrib = contrib.round({"mix_effect": 3, "rate_effect": 3, "total_effect": 3})
    contrib = contrib.sort_values("total_effect")
    tests.to_csv(out_dir / "hypothesis_tests.csv", index=False, encoding="utf-8-sig")
    contrib.to_csv(out_dir / "hypothesis_contribution.csv", index=False, encoding="utf-8-sig")
    logger.info("%s\n\n%s", tests.to_string(index=False), contrib.to_string(index=False))


if __name__ == "__main__":
    main()
