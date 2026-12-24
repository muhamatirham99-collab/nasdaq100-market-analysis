"""
quant_scoring.py — Nasdaq-100 Composite Quantitative Factor Scoring Model (v3)
Author: Muhammad Irham (muhamatirham99-collab)

Builds an institutional-style multi-factor composite score for all 101
Nasdaq-100 constituents using percentile-rank normalization across seven
factor pillars:

    1. Value          (20%) — Forward P/E, EV/EBITDA (inverted)
    2. Profitability  (20%) — Net margin, gross margin, ROE, ROA
    3. Growth         (15%) — Revenue growth, earnings growth
    4. Cash Quality   (15%) — OCF/NI conversion, FCF margin
    5. Balance Sheet  (10%) — Net cash / market cap, current ratio, D/E (inverted)
    6. Momentum       (10%) — 12-1 month price momentum
    7. Sentiment      (10%) — Analyst consensus upside (min. 5 analysts)

Missing metrics/pillars are NOT zero-filled: the composite re-normalizes
weights over the pillars that are actually available for each ticker.

Inputs:
    data/nasdaq100_all_101_extended.csv  (price + 33 fundamentals)
    data/nasdaq100_quality_metrics.csv   (cash-flow & balance-sheet raw fields)
    data/risk_momentum.csv               (12-1 momentum; optional)

Output:
    data/quant_scores.csv — pillar scores, composite score, rank & signal
"""

from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

WEIGHTS = {
    "Score_Value": 0.20,
    "Score_Profitability": 0.20,
    "Score_Growth": 0.15,
    "Score_CashQuality": 0.15,
    "Score_BalanceSheet": 0.10,
    "Score_Momentum": 0.10,
    "Score_Sentiment": 0.10,
}


def pct_rank(series: pd.Series, ascending: bool = True) -> pd.Series:
    """Percentile rank in [0, 100]; NaN / inf stay NaN."""
    clean = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)
    return clean.rank(pct=True, ascending=ascending) * 100.0


def blend(cols: list[pd.Series], weights: list[float] | None = None) -> pd.Series:
    """Weighted average of percentile columns, re-normalizing over available values."""
    if weights is None:
        weights = [1.0 / len(cols)] * len(cols)
    num = sum(c.fillna(0.0) * w for c, w in zip(cols, weights))
    den = sum(c.notna().astype(float) * w for c, w in zip(cols, weights))
    return (num / den.replace(0, np.nan)).where(den > 0)


def merge_sources() -> pd.DataFrame:
    base = pd.read_csv(DATA / "nasdaq100_all_101_extended.csv")
    df = base.copy()

    qm_path = DATA / "nasdaq100_quality_metrics.csv"
    if qm_path.exists():
        qm = pd.read_csv(qm_path)
        df = df.merge(qm, on="Ticker", how="left", suffixes=("", "_raw"))

    risk_path = DATA / "risk_momentum.csv"
    if risk_path.exists():
        risk = pd.read_csv(risk_path)
        keep = [c for c in ["Ticker", "Momentum_12_1_Pct", "Return_1Y_Pct",
                            "Volatility_1Y_Pct", "Beta_QQQ", "Sharpe_1Y"] if c in risk.columns]
        df = df.merge(risk[keep], on="Ticker", how="left")
    return df


def compute_scores(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    # ---- Normalize statement fields (Yahoo reports raw USD) ----
    raw_map = [
        ("totalRevenue", "Revenue_M"),
        ("netIncomeToCommon", "NetIncome_M"),
        ("operatingCashflow", "OCF_M"),
        ("freeCashflow", "FCF_M"),
        ("ebitda", "EBITDA_M"),
    ]
    for src, dst in raw_map:
        if src in df.columns:
            df[dst] = pd.to_numeric(df[src], errors="coerce") / 1e6

    # Fallbacks to the extended dataset when raw quality fields are unavailable
    if "FCF_M" not in df.columns or df["FCF_M"].isna().all():
        df["FCF_M"] = pd.to_numeric(df.get("FreeCashflow_M"), errors="coerce")
    else:
        df["FCF_M"] = df["FCF_M"].fillna(pd.to_numeric(df.get("FreeCashflow_M"), errors="coerce"))

    if {"totalCash", "totalDebt"}.issubset(df.columns):
        df["NetCash_M"] = (pd.to_numeric(df["totalCash"], errors="coerce")
                           - pd.to_numeric(df["totalDebt"], errors="coerce")) / 1e6
    else:
        df["NetCash_M"] = pd.Series(np.nan, index=df.index)

    # ---- Currency consistency guard ----
    # Prices / market cap are in USD, while Yahoo financial statements are reported
    # in `FinancialCurrency` (e.g. EUR for ASML/CCEP/FER, CNY for PDD). Cross-currency
    # metrics (FCF yield, net cash / market cap, EV/EBITDA) are set to NaN unless
    # statements are in USD — no FX conversion is applied without an explicit rate.
    if "FinancialCurrency" in df.columns:
        usd_fin = df["FinancialCurrency"].eq("USD")
    else:
        usd_fin = pd.Series(False, index=df.index)
    df["Financial_Currency"] = df.get("FinancialCurrency")

    # ---- Derived quality-of-earnings & cash-conversion metrics ----
    pos_ni = df["NetIncome_M"].where(df["NetIncome_M"] > 0) if "NetIncome_M" in df else pd.Series(np.nan, index=df.index)
    df["OCF_NI"] = df["OCF_M"] / pos_ni if "OCF_M" in df else np.nan
    df["FCF_NI"] = df["FCF_M"] / pos_ni
    df["FCF_Margin"] = df["FCF_M"] / df["Revenue_M"].where(df["Revenue_M"] > 0) if "Revenue_M" in df else np.nan
    fcf_yield = df["FCF_M"] / (pd.to_numeric(df["MarketCap_B"], errors="coerce") * 1000.0) * 100.0
    df["FCF_Yield_Pct"] = fcf_yield.where(usd_fin)
    df["Upside_Pct"] = ((pd.to_numeric(df["TargetMeanPrice"], errors="coerce")
                         - pd.to_numeric(df["Close"], errors="coerce"))
                        / pd.to_numeric(df["Close"], errors="coerce")) * 100.0
    df["Rule_of_40"] = pd.to_numeric(df["RevenueGrowth"], errors="coerce") * 100.0 \
        + pd.to_numeric(df["ProfitMargins"], errors="coerce") * 100.0

    # ---- Pillar 1: Value (cheaper = better) ----
    fpe = pd.to_numeric(df["ForwardPE"], errors="coerce")
    fpe_rank = pct_rank(fpe.where(fpe > 0), ascending=False)
    evebitda_raw = pd.to_numeric(df.get("enterpriseToEbitda"), errors="coerce")
    evebitda = evebitda_raw.where(usd_fin)  # exclude cross-currency EV/EBITDA artifacts
    evebitda_rank = pct_rank(evebitda.where(evebitda > 0), ascending=False)
    df["Score_Value"] = blend([fpe_rank, evebitda_rank], [0.70, 0.30])

    # ---- Pillar 2: Profitability (high margins & returns = better) ----
    df["Score_Profitability"] = blend([
        pct_rank(pd.to_numeric(df["ProfitMargins"], errors="coerce")),
        pct_rank(pd.to_numeric(df.get("grossMargins"), errors="coerce")),
        pct_rank(pd.to_numeric(df["ReturnOnEquity"], errors="coerce")),
        pct_rank(pd.to_numeric(df["ReturnOnAssets"], errors="coerce")),
    ])

    # ---- Pillar 3: Growth ----
    df["Score_Growth"] = blend([
        pct_rank(pd.to_numeric(df["RevenueGrowth"], errors="coerce")),
        pct_rank(pd.to_numeric(df["EarningsGrowth"], errors="coerce")),
    ])

    # ---- Pillar 4: Cash Quality (earnings backed by cash) ----
    ocf_ni_capped = df["OCF_NI"].clip(lower=0, upper=2.0)
    # Winsorize FCF margin to [-50%, +60%] before ranking so one extreme does not dominate
    fcf_margin_capped = df["FCF_Margin"].clip(lower=-0.5, upper=0.6)
    df["Score_CashQuality"] = blend([pct_rank(ocf_ni_capped), pct_rank(fcf_margin_capped)])

    # ---- Pillar 5: Balance Sheet strength ----
    netcash_capped = (df["NetCash_M"] / (pd.to_numeric(df["MarketCap_B"], errors="coerce") * 1000.0)) * 100.0
    # Cross-currency net cash / market cap is not comparable → NaN unless statements are USD
    netcash_capped = netcash_capped.where(usd_fin)
    netcash_rank = pct_rank(netcash_capped.clip(lower=-100, upper=100))
    current_rank = pct_rank(pd.to_numeric(df.get("currentRatio"), errors="coerce").clip(upper=5.0))
    de = pd.to_numeric(df.get("debtToEquity"), errors="coerce")
    de_rank = pct_rank(de.clip(lower=0, upper=500), ascending=False)
    df["Score_BalanceSheet"] = blend([netcash_rank, current_rank, de_rank], [0.50, 0.25, 0.25])

    # ---- Pillar 6: Momentum (12-1 month price momentum) ----
    df["Score_Momentum"] = pct_rank(pd.to_numeric(df.get("Momentum_12_1_Pct"), errors="coerce"))

    # ---- Pillar 7: Analyst Sentiment ----
    n_analysts = pd.to_numeric(df.get("NumberOfAnalystOpinions"), errors="coerce")
    upside_valid = df["Upside_Pct"].where(n_analysts >= 5)
    df["Score_Sentiment"] = pct_rank(upside_valid)

    # ---- Composite score with re-normalization over available pillars ----
    num = sum(df[col].fillna(0.0) * w for col, w in WEIGHTS.items())
    den = sum(df[col].notna().astype(float) * w for col, w in WEIGHTS.items())
    df["Factor_Coverage_Pct"] = (den * 100.0).round(1)
    df["Quant_Score"] = (num / den.replace(0, np.nan)).round(2)

    # Assign derived Series BEFORE the final sort (sorting changes positional order
    # while Series retain original index labels → label-aligned assignment would scramble values).
    df["EV_EBITDA"] = evebitda
    df["NetCash_MC_pct"] = netcash_capped
    df["GrossMargins"] = pd.to_numeric(df.get("grossMargins"), errors="coerce")

    df = df.sort_values("Quant_Score", ascending=False, na_position="last").reset_index(drop=True)
    df["Rank"] = np.arange(1, len(df) + 1)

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
        "Rank", "Ticker", "Company", "Sector", "Financial_Currency", "MarketCap_B", "Close",
        "ForwardPE", "EV_EBITDA", "ProfitMargins", "GrossMargins",
        "ReturnOnEquity", "RevenueGrowth", "OCF_NI", "FCF_NI", "FCF_Margin",
        "NetCash_MC_pct", "FCF_Yield_Pct", "Upside_Pct", "Rule_of_40",
        "Momentum_12_1_Pct", "Return_1Y_Pct", "Volatility_1Y_Pct", "Beta_QQQ",
        "Score_Value", "Score_Profitability", "Score_Growth",
        "Score_CashQuality", "Score_BalanceSheet", "Score_Momentum",
        "Score_Sentiment", "Factor_Coverage_Pct", "Quant_Score", "Signal",
    ]
    out = df[[c for c in cols if c in df.columns]]

    round_map = {
        "MarketCap_B": 2, "Close": 2, "ForwardPE": 2, "EV_EBITDA": 2,
        "ProfitMargins": 4, "GrossMargins": 4, "ReturnOnEquity": 4,
        "RevenueGrowth": 4, "OCF_NI": 2, "FCF_NI": 2, "FCF_Margin": 4,
        "NetCash_MC_pct": 2, "FCF_Yield_Pct": 3, "Upside_Pct": 2, "Rule_of_40": 1,
        "Momentum_12_1_Pct": 2, "Return_1Y_Pct": 2, "Volatility_1Y_Pct": 2, "Beta_QQQ": 2,
        "Score_Value": 1, "Score_Profitability": 1, "Score_Growth": 1,
        "Score_CashQuality": 1, "Score_BalanceSheet": 1, "Score_Momentum": 1,
        "Score_Sentiment": 1, "Factor_Coverage_Pct": 1,
    }
    return out.round({k: v for k, v in round_map.items() if k in out.columns})


def main():
    merged = merge_sources()
    scored = compute_scores(merged)
    out = DATA / "quant_scores.csv"
    scored.to_csv(out, index=False, encoding="utf-8")

    weight_sum = sum(WEIGHTS.values())
    assert abs(weight_sum - 1.0) < 1e-9, f"Weights must sum to 1.0, got {weight_sum}"

    print(f"Saved {len(scored)} scored tickers -> {out}")
    print(scored[["Rank", "Ticker", "Company", "Quant_Score", "Signal", "Factor_Coverage_Pct"]].head(15).to_string(index=False))
    print("\nSignal distribution:", scored["Signal"].value_counts().to_dict())
    print("Pillar weights:", WEIGHTS)


if __name__ == "__main__":
    main()
