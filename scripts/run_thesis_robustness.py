"""Robustness tables and a text-window walk-forward for the thesis FM spec.

Reads data/reports/thesis_panel_merged.csv and writes:
  data/reports/hs300_benchmark.csv
  data/reports/thesis_robustness_fm.csv
  data/reports/thesis_robustness.md
  data/reports/thesis_walkforward.csv
  data/reports/thesis_walkforward.md

Specs:
  baseline       — same panel as the main table
  winsor_1_99    — clip S at the 1st/99th percentile
  excess_ew      — return minus that day's equal-weight mean (absorbed by a_t)
  high_attention — attention_m at or above the sample median

CSI 300 enters as a high-minus-low portfolio excess, not as a change
to the Fama–MacBeth slope. A date-level index return is absorbed by a_t.

Walk-forward uses only dates inside the merged panel (the guba window).
It does not read signal_history.jsonl.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from opinion_trading.core.fama_macbeth import (  # noqa: E402
    _newey_west_se,
    run_fama_macbeth_grid,
)

PANEL = ROOT / "data" / "reports" / "thesis_panel_merged.csv"
HS300_CSV = ROOT / "data" / "reports" / "hs300_benchmark.csv"
OUT_CSV = ROOT / "data" / "reports" / "thesis_robustness_fm.csv"
OUT_MD = ROOT / "data" / "reports" / "thesis_robustness.md"
WF_CSV = ROOT / "data" / "reports" / "thesis_walkforward.csv"
WF_MD = ROOT / "data" / "reports" / "thesis_walkforward.md"
SPREAD_CSV = ROOT / "data" / "reports" / "thesis_hs300_spread.csv"
MEASURES = ("sent_llm", "bullishness", "sent_dict")
HORIZONS = (1, 3, 5)
CONTROLS = ("lag_ret_1d", "attention_m")
_HS300_URL = (
    "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
    "?param=sh000300,day,,,800,qfq"
)


def _winsor(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in MEASURES:
        lo, hi = np.nanpercentile(out[col].astype(float), [1, 99])
        out[col] = out[col].clip(lo, hi)
    return out


def _excess_ew(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for h in HORIZONS:
        col = f"ret_{h}d"
        out[col] = out[col] - out.groupby("trade_date")[col].transform("mean")
    return out


def load_hs300(path: Path = HS300_CSV) -> pd.DataFrame:
    """Daily CSI 300 close. Download once, then reuse the cache."""
    if path.exists():
        cached = pd.read_csv(path)
        if {"date", "close"}.issubset(cached.columns) and len(cached) > 200:
            cached["date"] = pd.to_datetime(cached["date"])
            return cached.sort_values("date")
    req = urllib.request.Request(_HS300_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    block = payload["data"]["sh000300"]
    bars = block.get("qfqday") or block["day"]
    rows = [{"date": bar[0], "close": float(bar[2])} for bar in bars]
    out = pd.DataFrame(rows)
    out["date"] = pd.to_datetime(out["date"])
    path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(path, index=False)
    return out.sort_values("date")


def _index_forward(index: pd.DataFrame) -> pd.DataFrame:
    idx = index.sort_values("date").drop_duplicates("date").copy()
    for h in HORIZONS:
        idx[f"idx_ret_{h}d"] = idx["close"].shift(-h) / idx["close"] - 1.0
    keep = ["date"] + [f"idx_ret_{h}d" for h in HORIZONS]
    return idx[keep]


def hs300_spreads(panel: pd.DataFrame, index: pd.DataFrame) -> pd.DataFrame:
    """High-minus-low sentiment spread, and each leg minus the CSI 300 return.

    The daily FM intercept already absorbs a market return that is the same
    for every stock, so subtracting the index inside FM does not test anything
    new. A portfolio that is long the high group is not absorbed that way.
    A day is used only when both sides have at least two names.
    """
    idx = _index_forward(index)
    merged = panel.merge(idx, left_on="trade_date", right_on="date", how="inner", suffixes=("", "_idx"))
    rows = []
    for measure in MEASURES:
        for h in HORIZONS:
            ret_col = f"ret_{h}d"
            idx_col = f"idx_ret_{h}d"
            spreads, hi_ex, lo_ex = [], [], []
            for _, g in merged.groupby("trade_date"):
                sub = g[[measure, ret_col, idx_col]].apply(pd.to_numeric, errors="coerce").dropna()
                if len(sub) < 6 or float(sub[measure].std(ddof=0)) < 1e-12:
                    continue
                med = float(sub[measure].median())
                hi = sub.loc[sub[measure] > med, ret_col]
                lo = sub.loc[sub[measure] < med, ret_col]
                if len(hi) < 2 or len(lo) < 2:
                    continue
                mkt = float(sub[idx_col].iloc[0])
                spreads.append(float(hi.mean() - lo.mean()))
                hi_ex.append(float(hi.mean() - mkt))
                lo_ex.append(float(lo.mean() - mkt))

            def _summ(series: list[float]) -> tuple[float, float, int]:
                arr = np.asarray(series, dtype=float)
                if len(arr) == 0:
                    return float("nan"), float("nan"), 0
                mean = float(arr.mean())
                se = _newey_west_se(arr, lags=3)
                t = mean / se if se and np.isfinite(se) and se > 0 else float("nan")
                return mean, float(t), int(len(arr))

            sp_m, sp_t, n_days = _summ(spreads)
            hi_m, hi_t, _ = _summ(hi_ex)
            lo_m, lo_t, _ = _summ(lo_ex)
            rows.append(
                {
                    "measure": measure,
                    "horizon": h,
                    "n_days": n_days,
                    "spread_mean": sp_m,
                    "spread_t": sp_t,
                    "high_excess_mean": hi_m,
                    "high_excess_t": hi_t,
                    "low_excess_mean": lo_m,
                    "low_excess_t": lo_t,
                }
            )
    return pd.DataFrame(rows)


def _high_attention(df: pd.DataFrame) -> pd.DataFrame:
    med = float(df["attention_m"].median())
    return df.loc[df["attention_m"] >= med].copy()


def _fm_table(specs: dict[str, pd.DataFrame]) -> pd.DataFrame:
    frames = []
    for name, data in specs.items():
        fm = run_fama_macbeth_grid(
            data,
            measures=MEASURES,
            horizons=HORIZONS,
            control_cols=CONTROLS,
        )
        fm.insert(0, "spec", name)
        fm["n_rows"] = len(data)
        frames.append(fm)
    return pd.concat(frames, ignore_index=True)


def _sign_hit(pred: pd.Series, realized: pd.Series) -> float:
    mask = pred.notna() & realized.notna() & (realized != 0) & (pred != 0)
    if int(mask.sum()) < 5:
        return float("nan")
    return float((np.sign(pred[mask]) == np.sign(realized[mask])).mean())


def walk_forward(panel: pd.DataFrame, n_folds: int = 3, train_days: int = 24, test_days: int = 8) -> pd.DataFrame:
    """Rolling FM inside the panel calendar.

    Coefficients are estimated on the training dates only, then applied to the
    next block of trading days. A hit is sign(b_train * S) matching sign(return).
    """
    dates = list(pd.Series(panel["trade_date"].dropna().unique()).sort_values())
    rows = []
    end = len(dates)
    for fold in range(1, n_folds + 1):
        test_dates = dates[end - test_days : end]
        train_dates = dates[end - test_days - train_days : end - test_days]
        if len(test_dates) < test_days or len(train_dates) < train_days:
            break
        train = panel[panel["trade_date"].isin(train_dates)]
        test = panel[panel["trade_date"].isin(test_dates)]
        fitted = run_fama_macbeth_grid(
            train,
            measures=MEASURES,
            horizons=(1, 3),
            control_cols=CONTROLS,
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


def _fmt(value: float) -> str:
    return "—" if pd.isna(value) else f"{value:.4f}"


def _write_fm_md(result: pd.DataFrame, spreads: pd.DataFrame) -> None:
    lines = [
        "# 稳健性：Fama–MacBeth",
        "",
        "主因子为 sent_llm、bullishness，词典 sent_dict 为基线。控制变量为滞后收益与关注度。",
        "excess_ew 减去当日样本等权平均收益。日截距会把它吸收掉，所以它不是独立检验。",
        "沪深 300 也是同一个交易日的常数，减进 Fama–MacBeth 的被解释变量不会改变斜率。",
        "相对指数的检验放在高低组组合里，见 thesis_hs300_spread.csv。",
        "high_attention 保留关注度不低于样本中位数的观测。",
        "",
        "| 设定 | 因子 | h | 系数 | t | 观测 | 交易日 |",
        "|------|------|---|------|---|------|--------|",
    ]
    for row in result.itertuples(index=False):
        lines.append(
            f"| {row.spec} | {row.measure} | {int(row.horizon)} | "
            f"{row.coef_mean:.4f} | {row.t_stat:.2f} | {int(row.n_obs)} | {int(row.n_days)} |"
        )
    lines.append("")
    lines.extend(
        [
            "## 相对沪深 300 的高低组",
            "",
            "每个交易日把情绪高于截面中位数的股票当作高组，低于中位数的当作低组。",
            "两边都至少两只股票才保留这一天。高组超额是高组平均收益减去沪深 300 同一 horizon 的收益。",
            "高低组之差里，指数收益会抵消，所以它检验的是排序，不是绝对跑赢指数。",
            "",
            "| 因子 | h | 天数 | 高低组差 | t | 高组超额 | t | 低组超额 | t |",
            "|------|---|------|----------|---|----------|---|----------|---|",
        ]
    )
    for row in spreads.itertuples(index=False):
        lines.append(
            f"| {row.measure} | {int(row.horizon)} | {int(row.n_days)} | "
            f"{_fmt(row.spread_mean)} | {_fmt(row.spread_t)} | "
            f"{_fmt(row.high_excess_mean)} | {_fmt(row.high_excess_t)} | "
            f"{_fmt(row.low_excess_mean)} | {_fmt(row.low_excess_t)} |"
        )
    lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")


def _write_wf_md(wf: pd.DataFrame) -> None:
    lines = [
        "# 文本窗口内的 Walk-Forward",
        "",
        "折全部落在合并面板的交易日上，也就是股吧文本和行情重叠的那段。",
        "训练段只估计 Fama–MacBeth 的平均斜率，测试段看这个斜率的符号能不能对上下一日（或三日）收益的符号。",
        "旧的 `walk_forward_report.md` 用的是另一套信号日历，不拿来支持或否定本章。",
        "",
        "| 折 | 训练 | 测试 | 因子 | h | 训练系数 | 测试 IC | 符号命中 | 测试观测 |",
        "|----|------|------|------|---|---------|---------|----------|----------|",
    ]
    if wf.empty:
        lines.append("| — | — | — | — | — | — | — | — | — |")
    for row in wf.itertuples(index=False):
        ic = "—" if pd.isna(row.test_ic) else f"{row.test_ic:.3f}"
        hit = "—" if pd.isna(row.test_sign_hit) else f"{row.test_sign_hit:.3f}"
        lines.append(
            f"| {int(row.fold)} | {row.train_start}–{row.train_end} | "
            f"{row.test_start}–{row.test_end} | {row.measure} | {int(row.horizon)} | "
            f"{row.train_coef:.4f} | {ic} | {hit} | {int(row.test_n)} |"
        )
    lines.append("")
    WF_MD.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    panel = pd.read_csv(PANEL)
    panel["trade_date"] = pd.to_datetime(panel["trade_date"])
    hs300 = load_hs300()
    specs = {
        "baseline": panel,
        "winsor_1_99": _winsor(panel),
        "excess_ew": _excess_ew(panel),
        "high_attention": _high_attention(panel),
    }
    result = _fm_table(specs)
    spreads = hs300_spreads(panel, hs300)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUT_CSV, index=False)
    spreads.to_csv(SPREAD_CSV, index=False)
    _write_fm_md(result, spreads)

    wf = walk_forward(panel)
    wf.to_csv(WF_CSV, index=False)
    _write_wf_md(wf)
    print(f"hs300 rows {len(hs300)} {hs300['date'].min().date()} {hs300['date'].max().date()}")
    print(f"wrote {OUT_CSV}")
    print(spreads.to_string(index=False))
    print(result.to_string(index=False))
    print(f"wrote {WF_CSV}")
    print(wf.to_string(index=False))


if __name__ == "__main__":
    main()
