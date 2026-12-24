"""
quant_scoring.py — Nasdaq-100 Composite Quantitative Factor Scoring Model
Author: Muhammad Irham (muhamatirham99-collab)

Builds an institutional-style multi-factor composite score for all 101
Nasdaq-100 constituents using percentile-rank normalization across five
factor pillars:

    1. Value      (25%) — Forward P/E (inverted)
    2. Quality    (25%) — Net margin, operating margin, ROE
    3. Growth     (20%) — Revenue growth, earnings growth
    4. Cash Flow  (15%) — Free cash flow yield (FCF / Market Cap)
    5. Sentiment  (15%) — Analyst consensus upside (Target / Close - 1)

Outputs:
    data/quant_scores.csv  — per-ticker pillar percentiles + composite score
"""

from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def pct_rank(series: pd.Series, ascending: bool = True) -> pd.Series:
    """Percentile rank 0-100, ignoring NaN."""
    return series.rank(pct=True, ascending=ascending) * 100.0


def compute_scores(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    # Derived metrics
    df["FCF_Yield_Pct"] = (df["FreeCashflow_M"] / (df["MarketCap_B"] * 1000.0)) * 100.0
    df["Upside_Pct"] = ((df["TargetMeanPrice"] - df["Close"]) / df["Close"]) * 100.0

    # --- Pillar: Value (lower Forward P/E is better, only positive PE valid) ---
    fpe = df["ForwardPE"].where(df["ForwardPE"] > 0)
    df["Score_Value"] = pct_rank(fpe, ascending=False)

    # --- Pillar: Quality (profit margin, operating margin, ROE) ---
    q_cols = ["ProfitMargins", "OperatingMargins", "ReturnOnEquity"]
    q_ranks = pd.concat([pct_rank(df[c]) for c in q_cols], axis=1)
    df["Score_Quality"] = q_ranks.mean(axis=1, skipna=True)

    # --- Pillar: Growth (revenue growth, earnings growth) ---
    df["Score_Growth"] = pd.concat(
        [pct_rank(df["RevenueGrowth"]), pct_rank(df["EarningsGrowth"])], axis=1
    ).mean(axis=1, skipna=True)

    # --- Pillar: Cash Flow (FCF yield) ---
    df["Score_CashFlow"] = pct_rank(df["FCF_Yield_Pct"])

    # --- Pillar: Sentiment (analyst upside, min 5 analysts) ---
    upside_valid = df["Upside_Pct"].where(df["NumberOfAnalystOpinions"] >= 5)
    df["Score_Sentiment"] = pct_rank(upside_valid)

    weights = {
        "Score_Value": 0.25,
        "Score_Quality": 0.25,
        "Score_Growth": 0.20,
        "Score_CashFlow": 0.15,
        "Score_Sentiment": 0.15,
    }

    # Weighted average over available pillars (renormalize when a pillar is NaN)
    weighted_sum = sum(df[col].fillna(0) * w for col, w in weights.items())
    weight_avail = sum(df[col].notna().astype(float) * w for col, w in weights.items())
    df["Quant_Score"] = (weighted_sum / weight_avail.replace(0, np.nan)).round(2)

    df = df.sort_values("Quant_Score", ascending=False).reset_index(drop=True)
    df["Rank"] = df.index + 1

    def label(score):
        if pd.isna(score):
            return "N/A"
        if score >= 80:
            return "Strong Buy"
        if score >= 65:
            return "Buy"
        if score >= 50:
            return "Hold"
        if score >= 35:
            return "Underweight"
        return "Avoid"

    df["Signal"] = df["Quant_Score"].apply(label)

    cols = [
        "Rank", "Ticker", "Company", "Sector", "MarketCap_B", "Close",
        "ForwardPE", "ProfitMargins", "ReturnOnEquity", "RevenueGrowth",
        "FCF_Yield_Pct", "Upside_Pct",
        "Score_Value", "Score_Quality", "Score_Growth",
        "Score_CashFlow", "Score_Sentiment", "Quant_Score", "Signal",
    ]
    out_cols = [c for c in cols if c in df.columns]
    return df[out_cols].round({"MarketCap_B": 2, "Close": 2, "ForwardPE": 2,
                                "ProfitMargins": 4, "ReturnOnEquity": 4,
                                "RevenueGrowth": 4, "FCF_Yield_Pct": 3,
                                "Upside_Pct": 2, "Score_Value": 1,
                                "Score_Quality": 1, "Score_Growth": 1,
                                "Score_CashFlow": 1, "Score_Sentiment": 1})


def main():
    src = ROOT / "data" / "nasdaq100_all_101_extended.csv"
    if not src.exists():
        src = ROOT.parent / "nasdaq100_all_101_extended.csv"
    raw = pd.read_csv(src)
    scored = compute_scores(raw)
    out = DATA / "quant_scores.csv"
    DATA.mkdir(exist_ok=True)
    scored.to_csv(out, index=False)
    print(f"Saved {len(scored)} scored tickers -> {out}")
    print(scored[["Rank", "Ticker", "Company", "Quant_Score", "Signal"]].head(15).to_string(index=False))


if __name__ == "__main__":
    main()
