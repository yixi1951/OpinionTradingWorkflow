"""Robustness tables for the thesis FM / Logit specification.

Reads data/reports/thesis_panel_merged.csv and writes:
  data/reports/thesis_robustness_fm.csv
  data/reports/thesis_robustness.md

Specs:
  baseline     — same panel as the main table
  winsor_1_99  — clip S at the 1st/99th percentile
  excess_ew    — replace return with return minus that day's equal-weight mean
  high_attention — keep rows with attention_m at or above the sample median
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from opinion_trading.core.fama_macbeth import run_fama_macbeth_grid  # noqa: E402

PANEL = ROOT / "data" / "reports" / "thesis_panel_merged.csv"
OUT_CSV = ROOT / "data" / "reports" / "thesis_robustness_fm.csv"
OUT_MD = ROOT / "data" / "reports" / "thesis_robustness.md"
MEASURES = ("sent_llm", "bullishness", "sent_dict")
HORIZONS = (1, 3, 5)
CONTROLS = ("lag_ret_1d", "attention_m")


def _winsor(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in MEASURES:
        lo, hi = np.nanpercentile(out[col].astype(float), [1, 99])
        out[col] = out[col].clip(lo, hi)
    return out


def _excess(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for h in HORIZONS:
        col = f"ret_{h}d"
        out[col] = out[col] - out.groupby("trade_date")[col].transform("mean")
    return out


def _high_attention(df: pd.DataFrame) -> pd.DataFrame:
    med = float(df["attention_m"].median())
    return df.loc[df["attention_m"] >= med].copy()


def main() -> None:
    panel = pd.read_csv(PANEL)
    panel["trade_date"] = pd.to_datetime(panel["trade_date"])
    specs = {
        "baseline": panel,
        "winsor_1_99": _winsor(panel),
        "excess_ew": _excess(panel),
        "high_attention": _high_attention(panel),
    }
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
    result = pd.concat(frames, ignore_index=True)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUT_CSV, index=False)

    lines = [
        "# 稳健性：Fama–MacBeth",
        "",
        "主因子为 sent_llm、bullishness，词典 sent_dict 为基线。控制变量为滞后收益与关注度。",
        "excess_ew 用当日样本等权平均收益作市场，不是沪深 300 指数本身。",
        "high_attention 保留关注度不低于样本中位数的观测。",
        "",
        "| 设定 | 因子 | h | 系数 | t | 观测 |",
        "|------|------|---|------|---|------|",
    ]
    for row in result.itertuples(index=False):
        lines.append(
            f"| {row.spec} | {row.measure} | {int(row.horizon)} | "
            f"{row.coef_mean:.4f} | {row.t_stat:.2f} | {int(row.n_obs)} |"
        )
    lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT_CSV}")
    print(result.to_string(index=False))


if __name__ == "__main__":
    main()
