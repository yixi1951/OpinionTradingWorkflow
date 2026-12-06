"""Robustness, CSI 300 high-low spreads, and panel walk-forward.

These run on the merged sentiment-return panel. They are the research
pipeline, not the signal-history walk-forward in ``walk_forward.py``.
"""

from __future__ import annotations

from typing import Optional, Sequence

import numpy as np
import pandas as pd

from opinion_trading.core.fama_macbeth import _newey_west_se, run_fama_macbeth_grid

DEFAULT_MEASURES: Sequence[str] = (
    "sent_llm",
    "bullishness",
    "bullishness_dict",
    "sent_dict",
)
DEFAULT_HORIZONS: Sequence[int] = (1, 3, 5)
DEFAULT_CONTROLS: Sequence[str] = ("lag_ret_1d", "attention_m")


def winsorize_measures(
    panel: pd.DataFrame,
    measures: Sequence[str],
    *,
    lower: float = 1.0,
    upper: float = 99.0,
) -> pd.DataFrame:
    out = panel.copy()
    for col in measures:
        if col not in out.columns:
            continue
        lo, hi = np.nanpercentile(out[col].astype(float), [lower, upper])
        out[col] = out[col].clip(lo, hi)
    return out


def excess_equal_weight(
    panel: pd.DataFrame,
    horizons: Sequence[int] = DEFAULT_HORIZONS,
) -> pd.DataFrame:
    """Subtract the day's equal-weight mean return. The FM intercept absorbs this."""
    out = panel.copy()
    for h in horizons:
        col = f"ret_{h}d"
        if col not in out.columns:
            continue
        out[col] = out[col] - out.groupby("trade_date")[col].transform("mean")
    return out


def high_attention(panel: pd.DataFrame, col: str = "attention_m") -> pd.DataFrame:
    med = float(panel[col].median())
    return panel.loc[panel[col] >= med].copy()


def robustness_fama_macbeth(
    panel: pd.DataFrame,
    *,
    measures: Sequence[str] = DEFAULT_MEASURES,
    horizons: Sequence[int] = DEFAULT_HORIZONS,
    control_cols: Sequence[str] = DEFAULT_CONTROLS,
) -> pd.DataFrame:
    specs = {
        "baseline": panel,
        "winsor_1_99": winsorize_measures(panel, measures),
        "excess_ew": excess_equal_weight(panel, horizons),
        "high_attention": high_attention(panel),
    }
    frames = []
    controls = [c for c in control_cols if c in panel.columns]
    for name, data in specs.items():
        fm = run_fama_macbeth_grid(
            data,
            measures=measures,
            horizons=horizons,
            control_cols=controls,
        )
        fm.insert(0, "spec", name)
        fm["n_rows"] = len(data)
        frames.append(fm)
    return pd.concat(frames, ignore_index=True)


def _index_forward(index: pd.DataFrame, horizons: Sequence[int]) -> pd.DataFrame:
    idx = index.copy()
    idx["date"] = pd.to_datetime(idx["date"], errors="coerce")
    idx = idx.dropna(subset=["date", "close"]).sort_values("date").drop_duplicates("date")
    for h in horizons:
        idx[f"idx_ret_{h}d"] = idx["close"].shift(-h) / idx["close"] - 1.0
    keep = ["date"] + [f"idx_ret_{h}d" for h in horizons]
    return idx[keep]


def _nw_mean(series: list[float]) -> tuple[float, float, int]:
    arr = np.asarray(series, dtype=float)
    if len(arr) == 0:
        return float("nan"), float("nan"), 0
    mean = float(arr.mean())
    se = _newey_west_se(arr, lags=3)
    t_stat = mean / se if se and np.isfinite(se) and se > 0 else float("nan")
    return mean, float(t_stat), int(len(arr))


def high_low_benchmark_spread(
    panel: pd.DataFrame,
    index: pd.DataFrame,
    *,
    measures: Sequence[str] = DEFAULT_MEASURES,
    horizons: Sequence[int] = DEFAULT_HORIZONS,
    min_names: int = 6,
) -> pd.DataFrame:
    """High-minus-low sentiment spread, and each leg minus the index return.

    A market return that is the same for every stock on a day is absorbed by
    the Fama–MacBeth intercept. This spread is a portfolio, so the index does
    not cancel out of the high-group excess.
    """
    work = panel.copy()
    work["trade_date"] = pd.to_datetime(work["trade_date"], errors="coerce")
    idx = _index_forward(index, horizons)
    merged = work.merge(
        idx, left_on="trade_date", right_on="date", how="inner", suffixes=("", "_idx")
    )
    rows = []
    for measure in measures:
        if measure not in merged.columns:
            continue
        for h in horizons:
            ret_col = f"ret_{h}d"
            idx_col = f"idx_ret_{h}d"
            if ret_col not in merged.columns:
                continue
            spreads: list[float] = []
            hi_ex: list[float] = []
            lo_ex: list[float] = []
            for _, group in merged.groupby("trade_date"):
                sub = group[[measure, ret_col, idx_col]].apply(pd.to_numeric, errors="coerce").dropna()
                if len(sub) < min_names or float(sub[measure].std(ddof=0)) < 1e-12:
                    continue
                med = float(sub[measure].median())
                hi = sub.loc[sub[measure] > med, ret_col]
                lo = sub.loc[sub[measure] < med, ret_col]
                if len(hi) < 2 or len(lo) < 2:
                    continue
                market = float(sub[idx_col].iloc[0])
                spreads.append(float(hi.mean() - lo.mean()))
                hi_ex.append(float(hi.mean() - market))
                lo_ex.append(float(lo.mean() - market))
            spread_mean, spread_t, n_days = _nw_mean(spreads)
            high_mean, high_t, _ = _nw_mean(hi_ex)
            low_mean, low_t, _ = _nw_mean(lo_ex)
            rows.append(
                {
                    "measure": measure,
                    "horizon": int(h),
                    "n_days": n_days,
                    "spread_mean": spread_mean,
                    "spread_t": spread_t,
                    "high_excess_mean": high_mean,
                    "high_excess_t": high_t,
                    "low_excess_mean": low_mean,
                    "low_excess_t": low_t,
                }
            )
    return pd.DataFrame(rows)


def _sign_hit(pred: pd.Series, realized: pd.Series) -> float:
    mask = pred.notna() & realized.notna() & (realized != 0) & (pred != 0)
    if int(mask.sum()) < 5:
        return float("nan")
    return float((np.sign(pred[mask]) == np.sign(realized[mask])).mean())


def walk_forward_panel(
    panel: pd.DataFrame,
    *,
    n_folds: int = 3,
    train_days: int = 24,
    test_days: int = 8,
    measures: Sequence[str] = DEFAULT_MEASURES,
    horizons: Sequence[int] = (1, 3),
    control_cols: Sequence[str] = DEFAULT_CONTROLS,
) -> pd.DataFrame:
    """Rolling Fama–MacBeth on the panel's own trading dates.

    Train coefficients are applied to the next block of dates. A hit means
    ``sign(b_train * S)`` matches ``sign(return)``.
    """
    work = panel.copy()
    work["trade_date"] = pd.to_datetime(work["trade_date"], errors="coerce")
    dates = list(pd.Series(work["trade_date"].dropna().unique()).sort_values())
    controls = [c for c in control_cols if c in work.columns]
    rows = []
    end = len(dates)
    for fold in range(1, n_folds + 1):
        test_dates = dates[end - test_days : end]
        train_dates = dates[end - test_days - train_days : end - test_days]
        if len(test_dates) < test_days or len(train_dates) < train_days:
            break
        train = work[work["trade_date"].isin(train_dates)]
        test = work[work["trade_date"].isin(test_dates)]
        fitted = run_fama_macbeth_grid(
            train,
            measures=measures,
            horizons=horizons,
            control_cols=controls,
        )
        for rec in fitted.itertuples(index=False):
            col = f"ret_{int(rec.horizon)}d"
            pred = float(rec.coef_mean) * test[rec.measure].astype(float)
            realized = test[col].astype(float)
            pair = pd.DataFrame({"s": test[rec.measure], "r": realized}).dropna()
            ic = float(pair["s"].corr(pair["r"])) if len(pair) >= 5 else float("nan")
            rows.append(
                {
                    "fold": fold,
                    "train_start": pd.Timestamp(train_dates[0]).date().isoformat(),
                    "train_end": pd.Timestamp(train_dates[-1]).date().isoformat(),
                    "test_start": pd.Timestamp(test_dates[0]).date().isoformat(),
                    "test_end": pd.Timestamp(test_dates[-1]).date().isoformat(),
                    "measure": rec.measure,
                    "horizon": int(rec.horizon),
                    "train_coef": float(rec.coef_mean),
                    "train_t": float(rec.t_stat),
                    "test_ic": ic,
                    "test_sign_hit": _sign_hit(pred, realized),
                    "test_n": int(realized.notna().sum()),
                }
            )
        end -= test_days
    return pd.DataFrame(rows)


def run_panel_validation(
    panel: pd.DataFrame,
    benchmark: Optional[pd.DataFrame] = None,
    *,
    measures: Sequence[str] = DEFAULT_MEASURES,
    horizons: Sequence[int] = DEFAULT_HORIZONS,
) -> dict[str, pd.DataFrame]:
    out: dict[str, pd.DataFrame] = {
        "robustness": robustness_fama_macbeth(panel, measures=measures, horizons=horizons),
        "walkforward": walk_forward_panel(panel, measures=measures),
    }
    if benchmark is not None and not benchmark.empty:
        out["hs300_spread"] = high_low_benchmark_spread(
            panel, benchmark, measures=measures, horizons=horizons
        )
    return out
