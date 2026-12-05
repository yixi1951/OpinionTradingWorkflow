"""Panel robustness, CSI 300 spreads, and in-window walk-forward."""

from __future__ import annotations

import numpy as np
import pandas as pd

from opinion_trading.core.factor_backtest import fetch_hs300_benchmark
from opinion_trading.core.fama_macbeth import run_fama_macbeth
from opinion_trading.core.panel_validation import (
    high_low_benchmark_spread,
    walk_forward_panel,
)


def _panel(n_days: int = 40, n_names: int = 8) -> pd.DataFrame:
    rows = []
    dates = pd.bdate_range("2026-03-02", periods=n_days)
    for d in dates:
        for i in range(n_names):
            sent = (i - (n_names / 2)) / n_names
            rows.append(
                {
                    "trade_date": d,
                    "symbol": f"S{i}",
                    "sent_llm": sent,
                    "bullishness": sent,
                    "sent_dict": sent / 2,
                    "attention_m": 1.0,
                    "lag_ret_1d": 0.0,
                    "ret_1d": 0.01 * sent,
                    "ret_3d": 0.02 * sent,
                    "ret_5d": 0.03 * sent,
                }
            )
    return pd.DataFrame(rows)


def test_high_group_beats_low_group_when_sentiment_predicts():
    panel = _panel()
    index = pd.DataFrame(
        {
            "date": pd.bdate_range("2026-03-02", periods=50),
            "close": np.linspace(4000, 4100, 50),
        }
    )
    spread = high_low_benchmark_spread(panel, index, measures=("sent_llm",), horizons=(1,))
    row = spread.iloc[0]
    assert row["n_days"] >= 30
    assert row["spread_mean"] > 0


def test_date_level_market_does_not_change_fm_slope():
    panel = _panel()
    shifted = panel.copy()
    market = {d: 0.01 * k for k, d in enumerate(sorted(panel["trade_date"].unique()))}
    shifted["ret_1d"] = shifted.apply(lambda r: r["ret_1d"] - market[r["trade_date"]], axis=1)
    base = run_fama_macbeth(
        panel, measure_col="sent_llm", horizon=1, control_cols=("lag_ret_1d", "attention_m")
    )
    alt = run_fama_macbeth(
        shifted, measure_col="sent_llm", horizon=1, control_cols=("lag_ret_1d", "attention_m")
    )
    assert abs(base.coef_mean - alt.coef_mean) < 1e-8


def test_walk_forward_stays_inside_panel_dates():
    panel = _panel(n_days=40)
    wf = walk_forward_panel(panel, n_folds=2, train_days=16, test_days=6, measures=("sent_llm",))
    assert not wf.empty
    first = panel["trade_date"].min().date().isoformat()
    last = panel["trade_date"].max().date().isoformat()
    assert wf["train_start"].min() >= first
    assert wf["test_end"].max() <= last
    assert set(wf["fold"]) == {1, 2}


def test_fetch_hs300_uses_cache_without_network(tmp_path):
    cache = tmp_path / "hs300.csv"
    dates = pd.bdate_range("2026-01-01", periods=30)
    pd.DataFrame({"date": dates, "close": np.linspace(3000, 3100, len(dates))}).to_csv(
        cache, index=False
    )
    out = fetch_hs300_benchmark("2026-01-05", "2026-01-20", cache_csv=str(cache))
    assert not out.empty
    assert out["date"].min() >= pd.Timestamp("2026-01-05")
    assert out["date"].max() <= pd.Timestamp("2026-01-20")
    assert abs(float(out["close"].iloc[0]) - 3000) > 1
