import numpy as np
import pandas as pd
import pytest

from src.hypothesis_tests import category_contribution, permutation_pvalue, rating_without


def _df(rows):
    return pd.DataFrame(rows, columns=["category", "rating"])


def test_permutation_detects_clear_drop():
    low = np.array([1, 1, 2, 1, 2, 1, 1, 2] * 5)
    high = np.array([4, 5, 4, 5, 3, 5, 4, 5] * 20)
    diff, p = permutation_pvalue(low, high, n_iter=2000, seed=1)
    assert diff < -2
    assert p < 0.01


def test_permutation_same_distribution_is_not_significant():
    a = np.array([1, 2, 3, 4, 5] * 10)
    diff, p = permutation_pvalue(a, a.copy(), n_iter=2000, seed=1)
    assert diff == 0
    assert p > 0.3


def test_permutation_is_reproducible_with_seed():
    a, b = np.array([1, 2, 2, 3]), np.array([3, 4, 4, 5, 5])
    assert permutation_pvalue(a, b, n_iter=500, seed=7) == permutation_pvalue(a, b, n_iter=500, seed=7)


def test_permutation_rejects_empty_input():
    with pytest.raises(ValueError):
        permutation_pvalue(np.array([]), np.array([1, 2]))


def test_contribution_sums_to_mean_difference():
    base = _df([("billing", 2), ("billing", 1), ("praise", 5), ("praise", 5), ("ui", 3), ("ui", 4)])
    target = _df([("billing", 1), ("billing", 1), ("billing", 1), ("praise", 5), ("ui", 2)])
    out = category_contribution(base, target)
    total = out["mix_effect"].sum() + out["rate_effect"].sum()
    assert total == pytest.approx(target.rating.mean() - base.rating.mean())


def test_contribution_handles_category_missing_on_either_side():
    base = _df([("billing", 2), ("praise", 5), ("account", 1)])
    target = _df([("billing", 1), ("praise", 5), ("ads", 1)])
    out = category_contribution(base, target).set_index("category")
    assert out.loc["account", "rate_effect"] == 0
    total = out["mix_effect"].sum() + out["rate_effect"].sum()
    assert total == pytest.approx(target.rating.mean() - base.rating.mean())


def test_rating_without_drops_category():
    target = _df([("billing", 1), ("billing", 1), ("praise", 5), ("ui", 3)])
    assert rating_without(target, "billing") == pytest.approx(4.0)


def test_inputs_are_not_mutated():
    base = _df([("billing", 2), ("praise", 5)])
    target = _df([("billing", 1), ("praise", 4)])
    before = (base.copy(), target.copy())
    category_contribution(base, target)
    pd.testing.assert_frame_equal(base, before[0])
    pd.testing.assert_frame_equal(target, before[1])


def test_contribution_ignores_missing_category_and_keeps_identity():
    base = pd.DataFrame({"category": ["billing", None, "praise"], "rating": [2, 1, 5]})
    target = pd.DataFrame({"category": ["billing", "praise", None], "rating": [1, 5, 5]})
    out = category_contribution(base, target)
    clean_b, clean_t = base.dropna(), target.dropna()
    total = out["mix_effect"].sum() + out["rate_effect"].sum()
    assert total == pytest.approx(clean_t.rating.mean() - clean_b.rating.mean())


def test_new_category_has_no_fake_base_rating():
    base = _df([("billing", 2), ("praise", 5)])
    target = _df([("billing", 1), ("ads", 1)])
    out = category_contribution(base, target).set_index("category")
    assert out.loc["ads", "rating_base"] is None or pd.isna(out.loc["ads", "rating_base"])


def test_permutation_pvalue_is_never_zero():
    _, p = permutation_pvalue(np.array([1] * 30), np.array([5] * 30), n_iter=500, seed=1)
    assert p > 0
