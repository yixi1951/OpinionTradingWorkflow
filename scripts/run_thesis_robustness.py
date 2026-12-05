"""Write robustness, CSI 300 spread, and panel walk-forward reports.

Computation lives in opinion_trading.core.panel_validation. This script only
reads the merged panel and writes the csv/markdown the research run also
emits from `python -m opinion_trading.main --mode thesis_models`.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from opinion_trading.core.factor_backtest import fetch_hs300_benchmark  # noqa: E402
from opinion_trading.core.panel_validation import (  # noqa: E402
    high_low_benchmark_spread,
    robustness_fama_macbeth,
    walk_forward_panel,
)

PANEL = ROOT / "data" / "reports" / "thesis_panel_merged.csv"
OUT_CSV = ROOT / "data" / "reports" / "thesis_robustness_fm.csv"
OUT_MD = ROOT / "data" / "reports" / "thesis_robustness.md"
WF_CSV = ROOT / "data" / "reports" / "thesis_walkforward.csv"
WF_MD = ROOT / "data" / "reports" / "thesis_walkforward.md"
SPREAD_CSV = ROOT / "data" / "reports" / "thesis_hs300_spread.csv"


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
        "折全部落在合并面板的交易日上。训练段估计 Fama–MacBeth 斜率，测试段看符号是否对上收益。",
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
    start = str((panel["trade_date"].min() - pd.Timedelta(days=10)).date())
    end = str((panel["trade_date"].max() + pd.Timedelta(days=40)).date())
    hs300 = fetch_hs300_benchmark(
        start, end, cache_csv=str(ROOT / "data" / "reports" / "hs300_benchmark.csv")
    )
    result = robustness_fama_macbeth(panel)
    spreads = high_low_benchmark_spread(panel, hs300)
    wf = walk_forward_panel(panel)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUT_CSV, index=False)
    spreads.to_csv(SPREAD_CSV, index=False)
    wf.to_csv(WF_CSV, index=False)
    _write_fm_md(result, spreads)
    _write_wf_md(wf)
    print(f"hs300 {hs300['date'].min().date()} {hs300['date'].max().date()} rows={len(hs300)}")
    print(f"wrote {OUT_CSV}")
    print(spreads.to_string(index=False))
    print(f"wrote {WF_CSV} rows={len(wf)}")


if __name__ == "__main__":
    main()
