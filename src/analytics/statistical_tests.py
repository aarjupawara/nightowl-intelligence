"""Reusable, deterministic statistical inference utilities (customer-level independent units)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy import stats


def standardized_mean_diff(t_arr: np.ndarray, c_arr: np.ndarray) -> float | None:
    """Compute standardized mean difference (Cohen's d / pooled SD) for balance checks."""
    t = np.asarray(t_arr, dtype=np.float64)
    c = np.asarray(c_arr, dtype=np.float64)
    t = t[~np.isnan(t)]
    c = c[~np.isnan(c)]
    if len(t) < 2 or len(c) < 2:
        return None
    pooled_var = 0.5 * (np.var(t, ddof=1) + np.var(c, ddof=1))
    if pooled_var <= 0:
        return 0.0
    return float((np.mean(t) - np.mean(c)) / math.sqrt(pooled_var))


def welch_ttest_diff(t_arr: np.ndarray, c_arr: np.ndarray, alpha: float = 0.05) -> dict[str, Any]:
    """Welch unequal-variance t-test with Welch-Satterthwaite df and CI for (mean_t - mean_c)."""
    t = np.asarray(t_arr, dtype=np.float64)
    c = np.asarray(c_arr, dtype=np.float64)
    n_t, n_c = len(t), len(c)
    m_t, m_c = float(np.mean(t)), float(np.mean(c))
    v_t, v_c = float(np.var(t, ddof=1)), float(np.var(c, ddof=1))
    diff = m_t - m_c
    se_sq = v_t / n_t + v_c / n_c
    se = math.sqrt(se_sq)
    if se == 0:
        return {
            "mean_t": m_t, "mean_c": m_c, "diff": diff, "se": 0.0,
            "df": float(n_t + n_c - 2), "t_stat": 0.0, "p_value": 1.0,
            "ci_low": diff, "ci_high": diff,
            "rel_lift_pct": (100.0 * diff / m_c) if m_c != 0 else None,
        }
    df_num = se_sq ** 2
    df_den = ((v_t / n_t) ** 2) / (n_t - 1) + ((v_c / n_c) ** 2) / (n_c - 1)
    df = df_num / df_den
    res = stats.ttest_ind(t, c, equal_var=False)
    t_crit = float(stats.t.ppf(1.0 - alpha / 2.0, df))
    return {
        "mean_t": m_t,
        "mean_c": m_c,
        "diff": diff,
        "se": se,
        "df": float(df),
        "t_stat": float(res.statistic),
        "p_value": float(res.pvalue),
        "ci_low": diff - t_crit * se,
        "ci_high": diff + t_crit * se,
        "rel_lift_pct": (100.0 * diff / m_c) if m_c != 0 else None,
    }


def two_proportion_ztest_diff(k_t: int, n_t: int, k_c: int, n_c: int, alpha: float = 0.05) -> dict[str, Any]:
    """Two-proportion z-test (pooled SE for p-value, unpooled Wald SE for difference CI)."""
    p_t = k_t / n_t if n_t else 0.0
    p_c = k_c / n_c if n_c else 0.0
    diff = p_t - p_c
    p_pool = (k_t + k_c) / (n_t + n_c) if (n_t + n_c) else 0.0
    se_pool = math.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n_t + 1.0 / n_c)) if (n_t and n_c) else 0.0
    se_unpool = math.sqrt((p_t * (1.0 - p_t) / n_t) + (p_c * (1.0 - p_c) / n_c)) if (n_t and n_c) else 0.0
    z_stat = (diff / se_pool) if se_pool > 0 else 0.0
    p_val = float(2.0 * (1.0 - stats.norm.cdf(abs(z_stat)))) if se_pool > 0 else 1.0
    z_crit = float(stats.norm.ppf(1.0 - alpha / 2.0))
    return {
        "p_t": p_t,
        "p_c": p_c,
        "diff": diff,
        "diff_pp": diff * 100.0,
        "se_unpooled": se_unpool,
        "z_stat": float(z_stat),
        "p_value": p_val,
        "ci_low": diff - z_crit * se_unpool,
        "ci_high": diff + z_crit * se_unpool,
        "ci_low_pp": (diff - z_crit * se_unpool) * 100.0,
        "ci_high_pp": (diff + z_crit * se_unpool) * 100.0,
        "rel_lift_pct": (100.0 * diff / p_c) if p_c > 0 else None,
    }


def batched_bootstrap_mean_diff(
    t_arr: np.ndarray,
    c_arr: np.ndarray,
    n_boot: int = 3000,
    batch_size: int = 500,
    seed: int = 42,
    alpha: float = 0.05,
) -> dict[str, float | None]:
    """Memory-bounded user-level nonparametric bootstrap for mean difference & relative lift."""
    rng = np.random.default_rng(seed)
    t = np.asarray(t_arr, dtype=np.float64)
    c = np.asarray(c_arr, dtype=np.float64)
    n_t, n_c = len(t), len(c)

    diffs = np.empty(n_boot, dtype=np.float64)
    rels = np.empty(n_boot, dtype=np.float64)
    pos = 0
    while pos < n_boot:
        b = min(batch_size, n_boot - pos)
        idx_t = rng.integers(0, n_t, size=(b, n_t))
        idx_c = rng.integers(0, n_c, size=(b, n_c))
        mt = t[idx_t].mean(axis=1)
        mc = c[idx_c].mean(axis=1)
        d = mt - mc
        diffs[pos : pos + b] = d
        rel_b = np.full(b, np.nan, dtype=np.float64)
        np.divide(100.0 * d, mc, out=rel_b, where=(mc != 0.0))
        rels[pos : pos + b] = rel_b
        pos += b

    lo_q, hi_q = 100.0 * alpha / 2.0, 100.0 * (1.0 - alpha / 2.0)
    return {
        "boot_ci_low": float(np.percentile(diffs, lo_q)),
        "boot_ci_high": float(np.percentile(diffs, hi_q)),
        "boot_se": float(np.std(diffs, ddof=1)),
        "rel_lift_ci_low_pct": float(np.nanpercentile(rels, lo_q)) if np.any(~np.isnan(rels)) else None,
        "rel_lift_ci_high_pct": float(np.nanpercentile(rels, hi_q)) if np.any(~np.isnan(rels)) else None,
    }


def batched_user_clustered_ratio_bootstrap(
    num_t: np.ndarray,
    den_t: np.ndarray,
    num_c: np.ndarray,
    den_c: np.ndarray,
    n_boot: int = 3000,
    batch_size: int = 500,
    seed: int = 42,
    alpha: float = 0.05,
) -> dict[str, float | None]:
    """User-clustered bootstrap for ratio differences: (SUM(num_t)/SUM(den_t)) - (SUM(num_c)/SUM(den_c))."""
    rng = np.random.default_rng(seed)
    nt_num = np.asarray(num_t, dtype=np.float64)
    nt_den = np.asarray(den_t, dtype=np.float64)
    nc_num = np.asarray(num_c, dtype=np.float64)
    nc_den = np.asarray(den_c, dtype=np.float64)
    n_t, n_c = len(nt_num), len(nc_num)

    obs_t = float(nt_num.sum() / nt_den.sum()) if nt_den.sum() > 0 else float("nan")
    obs_c = float(nc_num.sum() / nc_den.sum()) if nc_den.sum() > 0 else float("nan")
    obs_diff = obs_t - obs_c

    diffs = np.empty(n_boot, dtype=np.float64)
    pos = 0
    while pos < n_boot:
        b = min(batch_size, n_boot - pos)
        it = rng.integers(0, n_t, size=(b, n_t))
        ic = rng.integers(0, n_c, size=(b, n_c))
        rt = nt_num[it].sum(axis=1) / np.where(nt_den[it].sum(axis=1) > 0, nt_den[it].sum(axis=1), np.nan)
        rc = nc_num[ic].sum(axis=1) / np.where(nc_den[ic].sum(axis=1) > 0, nc_den[ic].sum(axis=1), np.nan)
        diffs[pos : pos + b] = rt - rc
        pos += b

    valid = diffs[~np.isnan(diffs)]
    se = float(np.std(valid, ddof=1)) if len(valid) > 1 else 0.0
    z_stat = obs_diff / se if se > 0 else 0.0
    p_val = float(2.0 * (1.0 - stats.norm.cdf(abs(z_stat)))) if se > 0 else 1.0
    lo_q, hi_q = 100.0 * alpha / 2.0, 100.0 * (1.0 - alpha / 2.0)
    return {
        "ratio_t": obs_t,
        "ratio_c": obs_c,
        "diff": obs_diff,
        "boot_se": se,
        "p_value": p_val,
        "ci_low": float(np.percentile(valid, lo_q)),
        "ci_high": float(np.percentile(valid, hi_q)),
        "rel_lift_pct": (100.0 * obs_diff / obs_c) if obs_c and obs_c != 0 else None,
    }


def holm_adjust(p_values: list[float]) -> list[float]:
    """Step-down Holm-Bonferroni adjusted p-values (exact, monotone, capped at 1.0)."""
    m = len(p_values)
    if m == 0:
        return []
    order = np.argsort(p_values)
    adjusted = np.empty(m, dtype=np.float64)
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * float(p_values[idx])
        running_max = max(running_max, val)
        adjusted[idx] = min(1.0, running_max)
    return [float(x) for x in adjusted]


def fee_waiver_break_even_lift(
    ctrl_var_contrib_per_order: float,
    trt_var_contrib_per_order: float,
) -> float | None:
    """Simplified constant-economics required lift (%) = (ctrl_vc / trt_vc - 1) * 100.

    Returns None if either variable contribution is <= 0.
    """
    if ctrl_var_contrib_per_order <= 0 or trt_var_contrib_per_order <= 0:
        return None
    return float((ctrl_var_contrib_per_order / trt_var_contrib_per_order - 1.0) * 100.0)
