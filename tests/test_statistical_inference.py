"""Unit tests for statistical inference utilities (verified vs SciPy & synthetic cases)."""

from __future__ import annotations

import numpy as np
from scipy import stats

from src.analytics.statistical_tests import (
    batched_bootstrap_mean_diff,
    batched_user_clustered_ratio_bootstrap,
    fee_waiver_break_even_lift,
    holm_adjust,
    standardized_mean_diff,
    two_proportion_ztest_diff,
    welch_ttest_diff,
)


def test_welch_matches_scipy() -> None:
    t = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    c = np.array([0.0, 1.0, 1.0, 2.0, 2.0, 3.0])
    w = welch_ttest_diff(t, c)
    sp = stats.ttest_ind(t, c, equal_var=False)
    assert abs(w["t_stat"] - float(sp.statistic)) < 1e-10
    assert abs(w["p_value"] - float(sp.pvalue)) < 1e-10
    assert w["ci_low"] < w["diff"] < w["ci_high"]


def test_two_proportion_and_zero_control() -> None:
    z = two_proportion_ztest_diff(200, 1000, 150, 1000)
    assert round(z["diff_pp"], 2) == 5.0
    assert z["ci_low_pp"] < 5.0 < z["ci_high_pp"]
    z0 = two_proportion_ztest_diff(10, 100, 0, 100)
    assert z0["rel_lift_pct"] is None


def test_bootstrap_reproducibility_and_ratio_clustering() -> None:
    t = np.array([0, 1, 2, 0, 3, 1, 0, 4], dtype=float)
    c = np.array([0, 0, 1, 0, 1, 0, 0, 2], dtype=float)
    b1 = batched_bootstrap_mean_diff(t, c, n_boot=400, batch_size=100, seed=123)
    b2 = batched_bootstrap_mean_diff(t, c, n_boot=400, batch_size=100, seed=123)
    assert b1["boot_ci_low"] == b2["boot_ci_low"]
    assert b1["boot_ci_high"] == b2["boot_ci_high"]

    rb = batched_user_clustered_ratio_bootstrap(
        num_t=t * 100, den_t=t, num_c=c * 80, den_c=c, n_boot=300, batch_size=100, seed=42
    )
    assert round(rb["diff"], 2) == 20.0


def test_holm_and_smd_and_break_even_lift() -> None:
    adj = holm_adjust([0.01, 0.04, 0.03, 0.20])
    assert abs(adj[0] - 0.04) < 1e-10
    assert abs(adj[2] - 0.09) < 1e-10
    assert abs(adj[1] - 0.09) < 1e-10
    assert abs(adj[3] - 0.20) < 1e-10
    assert standardized_mean_diff(np.array([1.0, 2.0, 3.0]), np.array([1.0, 2.0, 3.0])) == 0.0
    assert round(fee_waiver_break_even_lift(60.0, 35.0), 2) == 71.43
    assert fee_waiver_break_even_lift(60.0, 0.0) is None
    assert fee_waiver_break_even_lift(60.0, -5.0) is None
