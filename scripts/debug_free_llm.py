"""Debug the sentiment scorer with a no-key free chat model.

Does not write ai_score back into raw posts and does not enter sent_llm.
Thesis scores stay Jev / DeepSeek. This only checks that the OpenAI-compatible
client can score a few real posts and how far they sit from the dictionary.

Uses a local Ollama model when it is running (no API key).
Override with FREE_LLM_BASE_URL and FREE_LLM_MODEL.
Paid hosts are not called. Scores are not written back into raw posts.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from opinion_trading.core.ai_sentiment import AISentimentAnalyzer  # noqa: E402
from opinion_trading.core.deepseek_client import (  # noqa: E402
    SAMPLE_TEXTS,
    DeepSeekSettings,
    chat_completion,
    score_texts_deepseek,
)

OUT = ROOT / "data" / "reports" / "free_debug_scores.csv"
DEFAULT_BASE = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen2.5:3b"


def _one_score(reply: str) -> float:
    import re

    match = re.search(r"[-+]?\d+(?:\.\d+)?", str(reply))
    if not match:
        return float("nan")
    return max(-1.0, min(1.0, float(match.group(0))))


def _sample(n: int) -> pd.DataFrame:
    rows = []
    for path in sorted((ROOT / "data" / "raw").glob("raw_posts_*.csv")):
        df = pd.read_csv(path)
        if df.empty or "content" not in df.columns:
            continue
        noise = df.get("is_noise", False)
        if not isinstance(noise, pd.Series):
            noise = pd.Series(False, index=df.index)
        flag = noise.astype(str).str.lower().isin(["true", "1", "yes"])
        keep = df.loc[~flag].copy()
        keep["_file"] = str(path.relative_to(ROOT))
        keep["_idx"] = keep.index
        rows.append(keep)
        if sum(len(x) for x in rows) > n * 20:
            break
    all_rows = pd.concat(rows, ignore_index=True)
    title = all_rows.get("title", "").fillna("").astype(str)
    content = all_rows.get("content", "").fillna("").astype(str)
    text = content.where(content.str.strip().ne(""), title)
    same = content.str.strip().eq(title.str.strip())
    text = text.where(~same, content.where(content.str.strip().ne(""), title))
    all_rows["_text"] = text
    all_rows = all_rows[all_rows["_text"].str.len().between(12, 180)]
    return all_rows.sample(n=min(n, len(all_rows)), random_state=7)


def _score_one(text: str, settings: DeepSeekSettings) -> tuple[float, str]:
    try:
        return float(score_texts_deepseek([text], settings=settings)[0]), ""
    except Exception as exc:
        try:
            reply = chat_completion(
                "只输出一个 -1 到 1 的小数，不要解释。看空为负，看多为正，说不清为 0。\n"
                + text,
                system="你是股市帖子打分器。只输出一个小数。",
                settings=settings,
                max_tokens=16,
            )
            free = _one_score(reply)
            if free != free:
                return float("nan"), f"unparsed:{reply[:80]}"
            return free, f"json_failed:{exc}"[:160]
        except Exception as inner:
            return float("nan"), str(inner)[:160]


def main() -> None:
    import os

    n = int(os.environ.get("FREE_DEBUG_N", "8"))
    settings = DeepSeekSettings(
        api_key="",
        base_url=os.environ.get("FREE_LLM_BASE_URL", DEFAULT_BASE).rstrip("/"),
        model=os.environ.get("FREE_LLM_MODEL", DEFAULT_MODEL),
        timeout=90.0,
    )
    sample = _sample(n)
    keyword = AISentimentAnalyzer(enable_fusion=False)
    records = []
    for text in SAMPLE_TEXTS:
        free, err = _score_one(text, settings)
        records.append(
            {
                "symbol": "fixture",
                "keyword": round(float(keyword._keyword_result(text).score), 4),
                "free_llm": None if free != free else round(free, 4),
                "error": err,
                "text": text[:120],
            }
        )
        print("fixture", records[-1]["keyword"], records[-1]["free_llm"], err[:80])
    for _, row in sample.iterrows():
        text = str(row["_text"])
        kw = keyword._keyword_result(text).score
        free, err = _score_one(text, settings)
        records.append(
            {
                "symbol": row.get("symbol", ""),
                "keyword": round(float(kw), 4),
                "free_llm": None if free != free else round(free, 4),
                "error": err,
                "text": text[:120],
            }
        )
        print(
            records[-1]["symbol"],
            records[-1]["keyword"],
            records[-1]["free_llm"],
            err[:80],
        )
    out = pd.DataFrame(records)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)
    ok = out["free_llm"].notna().sum()
    fixture = out[out["symbol"] == "fixture"]["free_llm"].tolist()
    print(f"wrote {OUT} ok={ok}/{len(out)}")
    if len(fixture) == 3 and all(v == v for v in fixture):
        bull, bear, mid = fixture
        print(
            "calibration",
            "bull" if bull > 0.2 else "bull_miss",
            "bear" if bear < -0.2 else "bear_miss",
            "mid" if abs(mid) < 0.45 else "mid_miss",
        )


if __name__ == "__main__":
    main()
