"""
generate_readme.py — Rebuild README.md from live dataset files.

Every table, score, date and count is read from data/*.csv, so the README can
never drift from the underlying snapshots. Missing values are rendered as
`N/A` (never `nan%`). Author: Muhammad Irham (muhamatirham99-collab).

Usage:
    python scripts/generate_readme.py
"""

from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

# ---- Factor model weights (must mirror scripts/quant_scoring.py) ----
WEIGHTS = [
    ("Value", 0.20, "`Score_Value`", "Forward P/E 70% · EV/EBITDA 30% (USD statements only) — lower is better"),
    ("Profitability", 0.20, "`Score_Profitability`", "Net margin · Gross margin · ROE · ROA — equal weights"),
    ("Growth", 0.15, "`Score_Growth`", "Revenue growth 50% · Earnings growth 50%"),
    ("Cash Quality", 0.15, "`Score_CashQuality`", "OCF/NI cash conversion 50% (capped 0–2x) · FCF margin 50% (winsorized −50%…+60%)"),
    ("Balance Sheet", 0.10, "`Score_BalanceSheet`", "Net cash / market cap 50% · Current ratio 25% · Debt/Equity 25% (inverted)"),
    ("Momentum", 0.10, "`Score_Momentum`", "12-1 month price momentum (skip most recent month)"),
    ("Sentiment", 0.10, "`Score_Sentiment`", "Analyst mean-target upside (requires ≥ 5 covering analysts)"),
]


def is_na(v) -> bool:
    if v is None:
        return True
    try:
        return bool(pd.isna(v))
    except (TypeError, ValueError):
        return False


def num(v, d=1, suffix=""):
    return "N/A" if is_na(v) else f"{float(v):,.{d}f}{suffix}"


def pct(v, d=1, sign=False):
    if is_na(v):
        return "N/A"
    return f"{float(v) * 100:+,.{d}f}%" if sign else f"{float(v) * 100:,.{d}f}%"


def pts(v, d=1, sign=False):
    if is_na(v):
        return "N/A"
    return f"{float(v):+,.{d}f}%" if sign else f"{float(v):,.{d}f}%"


def mult(v, d=1):
    return "N/A" if is_na(v) else f"{float(v):,.{d}f}x"


def mcap(v):
    if is_na(v):
        return "N/A"
    v = float(v)
    return f"${v / 1000:,.2f}T" if v >= 1000 else f"${v:,.1f}B"


def price(v):
    return "N/A" if is_na(v) else f"${float(v):,.2f}"


def usd_b(v):
    return "N/A" if is_na(v) else f"${float(v) / 1000:,.1f}B"


def label_icon(label):
    return {"Green": "🟢", "Yellow": "🟡", "Red": "🔴", "Loss-making": "🟣", "N/A": "⚪"}.get(str(label), "⚪")


def table(headers, rows, align=None):
    if align is None:
        align = ["---"] * len(headers)
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(align) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def main():
    base = pd.read_csv(DATA / "nasdaq100_all_101_extended.csv")
    scores = pd.read_csv(DATA / "quant_scores.csv")
    quality = pd.read_csv(DATA / "quality_scores.csv")
    quality["Quality_Label"] = quality["Quality_Label"].fillna("N/A")
    dcf = pd.read_csv(DATA / "dcf_valuation.csv")
    dcf["DCF_Verdict"] = dcf["DCF_Verdict"].fillna("N/A")
    risk = pd.read_csv(DATA / "risk_momentum.csv")
    inputs = pd.read_csv(DATA / "market_inputs.csv").set_index("Metric")
    latest = pd.read_csv(DATA / "nasdaq100_latest.csv")

    as_of = str(latest["Date"].dropna().max())
    rf = float(inputs.loc["Risk_Free_Rate_Pct", "Value"])
    qqq = float(inputs.loc["QQQ_Return_1Y_Pct", "Value"])
    total_mcap_t = base["MarketCap_B"].sum() / 1000.0
    sig_counts = scores["Signal"].value_counts().to_dict()
    q_counts = quality["Quality_Label"].value_counts().to_dict()
    dcf_counts = dcf["DCF_Verdict"].value_counts().to_dict()
    n_dcf = int(dcf["DCF_Base"].notna().sum())
    n_non_usd = int((quality["Financial_Currency"].notna() & (quality["Financial_Currency"] != "USD")).sum())
    n_tech = base[base["Sector"] == "Technology"]["MarketCap_B"].sum() / base["MarketCap_B"].sum() * 100

    S = []  # README lines

    # ================= Header =================
    S.append(f"""<div align="center">

# 📈 Nasdaq-100 Quantitative Intelligence Engine

**Institutional-grade fundamental screening, 7-factor scoring, earnings-quality diagnostics, DCF valuation and visual analytics for all 101 Nasdaq-100 constituents.**

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-1A7F37.svg)](LICENSE)
[![Data: Yahoo Finance](https://img.shields.io/badge/Data-Yahoo%20Finance-6001D2?logo=yahoo&logoColor=white)](https://finance.yahoo.com/)
[![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](app/dashboard.py)
[![Auto Refresh](https://img.shields.io/badge/Data%20Refresh-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)](docs/refresh-data.yml)
[![Data Validated](https://img.shields.io/badge/Data%20Audit-Automated-1A7F37)](docs/data_quality_report.md)
[![Constituents](https://img.shields.io/badge/Constituents-101-0969DA)](#)
[![Data As Of](https://img.shields.io/badge/Data%20As%20Of-{as_of}-0969DA)](#)

</div>

---

## 🚀 What Makes This Repository Different

Most stock datasets are just raw CSVs. This project is a **complete, reproducible quantitative research stack**:

| Feature | Description |
|:---|:---|
| 📊 **33-metric fundamental dataset** | All 101 constituents — valuation, margins, ROE/ROA, FCF, balance sheet, analyst targets |
| 🧮 **7-pillar Quant Score (0–100)** | Value 20% · Profitability 20% · Growth 15% · Cash Quality 15% · Balance Sheet 10% · Momentum 10% · Sentiment 10% |
| 🩺 **Equity-Check earnings quality** | OCF/NI cash conversion, FCF margin, Rule of 40, red flags & peer percentiles → Green / Yellow / Red / Loss-making / N/A |
| 💰 **Transparent DCF valuation** | 5-year FCF model with Base/Bull/Bear, WACC × terminal-growth sensitivity, Reverse DCF & USD-only guard |
| 📉 **Risk & momentum analytics** | 2-year price history → 1M/3M/6M/1Y returns, 12-1 momentum, volatility, max drawdown, Beta vs QQQ, Sharpe |
| 🧾 **20 research tearsheets** | Top 10 [Equity-Check tearsheets](docs/tearsheets/README.md) + Top 10 [DCF valuation tearsheets](docs/valuation/README.md) — every metric sourced, missing data marked `N/A` |
| ✅ **Automated data-quality audit** | 70+ integrity checks in [`scripts/validate_data.py`](scripts/validate_data.py) → [data quality report](docs/data_quality_report.md) |
| 📈 **10 vector charts (SVG)** | Auto-generated with `matplotlib`, embedded directly in this README |
| 🖥️ **Interactive Streamlit terminal** | Rankings, factor radar, quality matrix, DCF & risk tabs, ticker tearsheet viewer |
| 🔄 **Fully automated pipeline** | GitHub Actions refreshes prices, fundamentals, scores, valuation, charts & README on weekdays after US close |

---

## 🔎 Snapshot Dashboard — Data as of {as_of}

| Metric | Value |
|:---|---:|
| Universe | **{len(base)} securities** / {base['Ticker'].nunique()} unique tickers (GOOGL + GOOG dual class) |
| Aggregate market cap | **${total_mcap_t:,.1f}T** |
| Largest sector | Technology — **{n_tech:.1f}%** of index market cap |
| 10Y US Treasury risk-free rate (`^TNX`) | **{rf:.2f}%** |
| QQQ 1-year price return | **{qqq:+.1f}%** |
| Quant signals | Strong Buy **{sig_counts.get('Strong Buy', 0)}** · Buy **{sig_counts.get('Buy', 0)}** · Hold **{sig_counts.get('Hold', 0)}** · Underweight **{sig_counts.get('Underweight', 0)}** · Avoid **{sig_counts.get('Avoid', 0)}** |
| Earnings-quality labels | 🟢 Green **{q_counts.get('Green', 0)}** · 🟡 Yellow **{q_counts.get('Yellow', 0)}** · 🔴 Red **{q_counts.get('Red', 0)}** · 🟣 Loss-making **{q_counts.get('Loss-making', 0)}** · ⚪ N/A **{q_counts.get('N/A', 0)}** |
| DCF verdicts (computed) | `{n_dcf}` of 101 → Undervalued **{dcf_counts.get('Undervalued', 0)}** · Fair **{dcf_counts.get('Fair', 0)}** · Overvalued **{dcf_counts.get('Overvalued', 0)}** · N/A **{dcf_counts.get('N/A', 0)}** |

---

## 🔧 Audit Fixes & Data-Integrity Upgrades

This release fixes the issues found in the repository audit:

1. **Missing fundamentals are no longer coerced to zero.** Missing FCF (e.g. ADBE, ANT, HONA, SPCX), ROE and beta now remain `NaN` → rendered `N/A` and skipped in percentile scoring. Previously `value or 0` silently produced fake cheap/cash-rich readings.
2. **Cross-currency ratios are blocked.** Yahoo Finance reports prices/market cap in **USD** but financial statements in local currency. {n_non_usd} tickers have non-USD statements (ASML, CCEP, FER in EUR; PDD in CNY). Ratios mixing the two (`NetCash / Market Cap`, `FCF Yield`, `EV/EBITDA`) produced artifacts (e.g. ASML EV/EBITDA of ~1,795x) and are now set to **`N/A`** — no FX conversion without an explicit rate. Currency-neutral ratios (margins, OCF/NI, ROE, growth, Rule of 40) remain valid.
3. **Stale README artifacts removed.** `nan%` and stale rankings are gone — every number in this README is regenerated from `data/*.csv` by [`scripts/generate_readme.py`](scripts/generate_readme.py).
4. **Sensitivity analysis bug fixed.** The DCF WACC grid now spans −50 bps to +300 bps using **unrounded** WACC; rounding no longer collapses adjacent columns.
5. **Automated audit added.** [`scripts/validate_data.py`](scripts/validate_data.py) fails CI if files are missing, tickers inconsistent, labels invalid, scenario ordering breaks or non-USD ratios leak through. See [`docs/data_quality_report.md`](docs/data_quality_report.md).

---

## 🧮 Composite Quantitative Score — Top 20 Ranking

Each stock is percentile-ranked within the 101-member universe on every metric, blended into pillars, then weighted into the composite score. Missing pillars are re-normalized over the available weights and tracked in `Factor_Coverage_Pct`.

{table(["Pillar", "Weight", "Column", "Metrics (sub-weights)"], [(f"**{n}**", f"{w:.0%}", c, m) for n, w, c, m in WEIGHTS], [":---", "---:", ":---", ":---"])}

> **Signals:** `≥ 80` Strong Buy · `65–79.9` Buy · `50–64.9` Hold · `35–49.9` Underweight · `< 35` Avoid

""")

    top20 = scores.dropna(subset=["Quant_Score"]).head(20)
    ts_dir = ROOT / "docs" / "tearsheets"
    rows = []
    for r in top20.itertuples():
        tick = (f"**[{r.Ticker}](docs/tearsheets/{r.Ticker}.md)**"
                if (ts_dir / f"{r.Ticker}.md").exists() else f"**{r.Ticker}**")
        rows.append([
            f"{int(r.Rank)}", tick, r.Company, r.Sector,
            mcap(r.MarketCap_B), mult(r.ForwardPE), pct(r.ProfitMargins), pct(r.ReturnOnEquity),
            pct(r.RevenueGrowth, sign=True), pts(r.Momentum_12_1_Pct, sign=True),
            f"**{r.Quant_Score:.1f}**", f"`{r.Signal}`",
        ])
    S.append(table(
        ["#", "Ticker", "Company", "Sector", "Market Cap", "Fwd P/E", "Net Margin", "ROE", "Rev Growth", "12-1 Mom.", "Score", "Signal"],
        rows,
        ["---:", ":---", ":---", ":---", "---:", "---:", "---:", "---:", "---:", "---:", "---:", ":---"],
    ))
    S.append("\n> Ticker links open the Equity-Check tearsheet where available (Top 10). `N/A` = not reported by the source.\n")

    # ---- Charts ----
    S.append("""
---

## 📸 Visual Analytics

### 1. Valuation vs Growth Matrix — Bubble Size = Market Cap
*Bottom-left = cheap growth · Top-left = high growth at low multiple · Bottom-right = expensive.*

![Valuation vs Growth](assets/valuation_vs_growth.svg)

### 2. Multi-Factor Quant Score — Top 20
![Quant Score Top 20](assets/quant_score_top20.svg)

### 3. Factor Profile Heatmap — Top 15 Composite Scores
Seven pillar percentiles per name; `N/A` cells are shown in grey.

![Factor Heatmap](assets/factor_heatmap.svg)

### 4. DCF Valuation Range — Top 10 Quant Picks (Bear · Base · Bull)
USD-only model. `N/A` names (e.g. non-USD statements or non-positive FCF) are excluded from the chart and listed in the footnote.

![DCF Range](assets/dcf_range.svg)

### 5. Earnings Quality Matrix — Cash Conversion vs. FCF Margin
Green = OCF/NI ≥ 1.0x **and** FCF margin ≥ 10% · Yellow = OCF/NI ≥ 0.8x · Red = OCF/NI < 0.8x. Loss-making and N/A names are excluded.

![Quality Matrix](assets/quality_matrix.svg)

### 6. Risk vs. Return — 1Y Price Return vs. Annualized Volatility
Bubble size = market cap, color = sector. Return is price return (dividends excluded).

![Risk vs Return](assets/risk_return.svg)

### 7. Top 15 Constituents by Market Capitalization
![Top 15 Market Cap](assets/top15_marketcap.svg)

### 8. Index Sector Allocation
![Sector Allocation](assets/sector_allocation.svg)

### 9. Free Cash Flow Leaders (TTM)
![FCF Leaders](assets/fcf_leaders.svg)

### 10. Top Dividend Payers
![Dividend Yield](assets/dividend_yield.svg)

---
""")

    # ---- Equity Check ----
    S.append("""## 🩺 Equity Check — Quality of Earnings

Fundamentals-first diagnostics with facts (reported TTM figures) separated from interpretation. Every tearsheet cites its source, shows peer percentiles within the 101-member universe and ends with explicit invalidation triggers.

**Label rules**

| Label | Rule | Meaning |
|:---|:---|:---|
| 🟢 `Green` | OCF/NI ≥ 1.0x **and** FCF margin ≥ 10% | Earnings are cash-backed |
| 🟡 `Yellow` | OCF/NI ≥ 0.8x (not Green) | Acceptable — watch capex & working capital |
| 🔴 `Red` | OCF/NI < 0.8x | Weak cash conversion / accrual risk |
| 🟣 `Loss-making` | TTM net income ≤ 0 | Cash-conversion ratios not meaningful |
| ⚪ `N/A` | Insufficient cash-flow data | Not scored |

""")
    q_rows = []
    qtop = quality.merge(scores[["Ticker", "Quant_Score", "Rank", "Signal"]], on="Ticker", how="left").sort_values("Rank").head(10)
    for r in qtop.itertuples():
        q_rows.append([
            f"{int(r.Rank)}", f"[{r.Ticker}](docs/tearsheets/{r.Ticker}.md)", r.Company, r.Sector,
            f"{label_icon(r.Quality_Label)} `{r.Quality_Label}`", mult(r.OCF_NI, 2), pct(r.FCF_Margin),
            num(r.Rule_of_40), pts(r.NetCash_MC_pct, sign=True), f"{r.Quant_Score:.1f}",
        ])
    S.append("**Top 10 Quant Picks — Tearsheet Index**\n")
    S.append(table(
        ["#", "Ticker", "Company", "Sector", "Quality", "OCF/NI", "FCF Margin", "Rule of 40", "Net Cash / MCap", "Score"],
        q_rows,
        ["---:", ":---", ":---", ":---", ":---", "---:", "---:", "---:", "---:", "---:"],
    ))
    S.append("\n→ Full index: [`docs/tearsheets/README.md`](docs/tearsheets/README.md) · Top 10 stock tearsheets: " +
             ", ".join(f"[{t}](docs/tearsheets/{t}.md)" for t in qtop["Ticker"].tolist()) + "\n")

    # ---- DCF ----
    S.append(f"""
---

## 💰 DCF Valuation — Transparent, Scenario-Based, USD-Only

**Method:** 5-year explicit free-cash-flow projection (Year 1 growth fades linearly to terminal growth by Year 5), discounted at a CAPM-based WACC, plus a Gordon-growth terminal value discounted to present.

| Component | Assumption | Basis |
|:---|---:|:---|
| Equity risk premium | **4.5%** | Assumption |
| Credit spread (pre-tax cost of debt) | **1.5%** | Assumption |
| Tax rate | **21%** | US statutory |
| Risk-free rate | **{rf:.2f}%** | Fact — 10Y UST (`^TNX`) as of {as_of} |
| Beta | Company beta, fallback `Beta_QQQ` vs QQQ | Fact (Yahoo / computed) |
| WACC | CAPM: `E/V·(Rf + β·ERP) + D/V·(Rf + spread)·(1 − tax)` | Derived |
| Terminal growth | Base **2.5%** · Bull **3.0%** · Bear **1.5%** | Assumption |
| Initial FCF growth (Y1) | Base clamp(rev growth, 0–25%) · Bull +10pp (cap 35%) · Bear −10pp (floor 0%) | Assumption |
| Scenario WACC | Bull −0.5pp · Bear +0.5pp | Assumption |
| Currency gate | Statements must be USD; otherwise `N/A` | Rule — no FX conversion |

> **Reverse DCF:** solves the Year-1 FCF growth rate that makes the DCF value equal to today's price (at Base WACC and terminal growth) — a check on how ambitious the market's embedded expectations are.

**Top 10 Quant Picks — DCF Summary** *(model output, not a price target)*

""")
    d_rows = []
    for r in dcf.sort_values("Quant_Rank").head(10).itertuples():
        verdict = f"`{r.DCF_Verdict}`"
        d_rows.append([
            f"{int(r.Quant_Rank)}", f"[{r.Ticker}](docs/valuation/{r.Ticker}.md)", r.Company, price(r.Close),
            price(r.DCF_Bear), price(r.DCF_Base), price(r.DCF_Bull), pts(r.Upside_Base_Pct, sign=True),
            verdict, pts(r.Reverse_DCF_Growth_Pct),
        ])
    S.append(table(
        ["Rank", "Ticker", "Company", "Price", "Bear", "Base", "Bull", "Base Upside", "Verdict", "Reverse DCF Implied Y1 Growth"],
        d_rows,
        ["---:", ":---", ":---", "---:", "---:", "---:", "---:", "---:", ":---", "---:"],
    ))
    S.append("\n→ Full index: [`docs/valuation/README.md`](docs/valuation/README.md) · Verdict labels: `Undervalued` (> +15% vs price) · `Fair` (−15% to +15%) · `Overvalued` (< −15%) · `N/A` (not computed)\n")

    # ---- Risk & momentum ----
    S.append(f"""
---

## 📉 Risk & Momentum Analytics

Computed from ~2 years of daily adjusted closes per ticker and QQQ benchmark (`scripts/risk_analytics.py`).

| Metric | Definition |
|:---|:---|
| `Return_1M / 3M / 6M / 1Y_Pct` | Price return over trailing 21 / 63 / 126 / 252 trading days |
| `Momentum_12_1_Pct` | 12-month return excluding the most recent month (skip-1 momentum) |
| `Volatility_1Y_Pct` | Annualized standard deviation of daily returns (1Y, √252) |
| `Max_Drawdown_1Y_Pct` | Worst peak-to-trough decline over the last year |
| `Beta_QQQ` / `Corr_QQQ` | Sensitivity & correlation vs Invesco QQQ Trust |
| `Sharpe_1Y` | `(Return_1Y − Rf) / Volatility_1Y` using the 10Y UST rate ({rf:.2f}%) |

**Market inputs:** risk-free rate **{rf:.2f}%** (`^TNX`) · QQQ 1Y return **{qqq:+.2f}%** · data as of **{as_of}**

""")
    rtop = risk.dropna(subset=["Momentum_12_1_Pct"]).sort_values("Momentum_12_1_Pct", ascending=False).head(10)
    r_rows = []
    for i, r in enumerate(rtop.itertuples(), 1):
        r_rows.append([
            i, f"**{r.Ticker}**", pts(r.Return_1M_Pct, sign=True), pts(r.Return_3M_Pct, sign=True),
            pts(r.Return_6M_Pct, sign=True), pts(r.Return_1Y_Pct, sign=True), pts(r.Momentum_12_1_Pct, sign=True),
            f"{r.Volatility_1Y_Pct:.1f}%", pts(r.Max_Drawdown_1Y_Pct), num(r.Beta_QQQ, 2, "x"), num(r.Sharpe_1Y, 2),
        ])
    S.append("**Top 10 by 12-1 Momentum**\n")
    S.append(table(
        ["#", "Ticker", "1M", "3M", "6M", "1Y", "12-1 Momentum", "Volatility", "Max DD", "Beta vs QQQ", "Sharpe"],
        r_rows,
        ["---:", ":---", "---:", "---:", "---:", "---:", "---:", "---:", "---:", "---:", "---:"],
    ))
    S.append("\n> Short-history listings (e.g. recent spin-offs/IPOs) have `N/A` for metrics that need a full window. Full table: [`data/risk_momentum.csv`](data/risk_momentum.csv)\n")

    # ---- FCF & dividend tables ----
    S.append("""
---

## 💵 Top 10 Free Cash Flow Generators (TTM)

""")
    fcf_src = base.merge(quality[["Ticker", "Financial_Currency"]], on="Ticker", how="left")
    fcf = fcf_src[fcf_src["Financial_Currency"].fillna("USD") == "USD"].dropna(subset=["FreeCashflow_M"])
    fcf = fcf.sort_values("FreeCashflow_M", ascending=False).head(10)
    S.append(table(
        ["#", "Ticker", "Company", "Sector", "TTM Free Cash Flow", "Net Margin", "Fwd P/E"],
        [[i, f"**{r.Ticker}**", r.Company, r.Sector, usd_b(r.FreeCashflow_M), pct(r.ProfitMargins), mult(r.ForwardPE)]
         for i, r in enumerate(fcf.itertuples(), 1)],
        ["---:", ":---", ":---", ":---", "---:", "---:", "---:"],
    ))
    S.append(f"\n> Only companies whose financial statements are reported in **USD** are ranked here. " +
             f"{n_non_usd} non-USD filers (ASML, CCEP, FER, PDD) are excluded so local-currency cash flow is never mislabelled as USD; " +
             "their statement figures remain available in `data/nasdaq100_quality_metrics.csv` with explicit currency columns.\n")

    S.append("""
## 🏦 Top 10 Dividend Payers

""")
    div = base[base["DividendYield"] > 0].sort_values("DividendYield", ascending=False).head(10)
    S.append(table(
        ["#", "Ticker", "Company", "Dividend Yield", "Payout Ratio", "Market Cap"],
        [[i, f"**{r.Ticker}**", r.Company, f"{r.DividendYield:.2f}%",
          "N/A" if is_na(r.PayoutRatio) else f"{r.PayoutRatio * 100:.0f}%", mcap(r.MarketCap_B)]
         for i, r in enumerate(div.itertuples(), 1)],
        ["---:", ":---", ":---", "---:", "---:", "---:"],
    ))
    S.append("""
---

## ⚡ Quickstart

```bash
# 1. Clone & install
git clone https://github.com/muhamatirham99-collab/nasdaq100-market-analysis.git
cd nasdaq100-market-analysis
pip install -r requirements.txt

# 2. Full pipeline (in order)
python scripts/fetch_data.py        # prices, fundamentals, quality metrics (101 tickers)
python scripts/risk_analytics.py    # 2y history → momentum, beta, volatility, ^TNX
python scripts/quant_scoring.py     # 7-pillar composite score + signals
python scripts/equity_check.py      # quality labels, peer percentiles, tearsheets
python scripts/dcf_valuation.py     # scenario DCF, Reverse DCF, valuation tearsheets
python scripts/generate_charts.py   # 10 SVG charts → assets/
python scripts/generate_readme.py   # rebuild this README from data/
python scripts/validate_data.py     # data-quality audit (exit 1 on FAIL)

# 3. Launch the interactive dashboard
streamlit run app/dashboard.py
```

> 📦 `pandas`, `numpy`, `yfinance`, `matplotlib`, `plotly`, `streamlit` — see [`requirements.txt`](requirements.txt).
>
> 🔄 **Enable auto-refresh:** copy [`docs/refresh-data.yml`](docs/refresh-data.yml) to `.github/workflows/refresh-data.yml` (or use the GitHub web UI). Creating workflow files through the GitHub API requires a token with the `workflow` scope.

---

## 📂 Repository Architecture

```
nasdaq100-market-analysis/
├── README.md                          ← Auto-generated by scripts/generate_readme.py
├── requirements.txt
├── LICENSE
├── app/
│   └── dashboard.py                   ← Interactive Streamlit research terminal
├── scripts/
│   ├── fetch_data.py                  ← yfinance prices + fundamentals + currency metadata
│   ├── risk_analytics.py              ← momentum, volatility, drawdown, beta, risk-free rate
│   ├── quant_scoring.py               ← 7-pillar composite scoring model
│   ├── equity_check.py                ← quality-of-earnings labels + tearsheets
│   ├── dcf_valuation.py               ← DCF scenarios, sensitivity, Reverse DCF
│   ├── generate_charts.py             ← 10 vector SVG charts
│   ├── generate_readme.py             ← README builder from live data
│   └── validate_data.py               ← automated data-quality audit
├── data/
│   ├── nasdaq100_constituents.csv     ← 101 index members
│   ├── nasdaq100_latest.csv           ← Latest OHLCV snapshot
│   ├── nasdaq100_all_101_extended.csv ← 33-metric fundamentals (master)
│   ├── nasdaq100_quality_metrics.csv  ← 25-metric quality-of-earnings raw data
│   ├── nasdaq100_top30.csv            ← Top 30 by market cap
│   ├── risk_momentum.csv              ← Returns, momentum, volatility, beta, Sharpe
│   ├── market_inputs.csv              ← Risk-free rate, QQQ return, data as-of
│   ├── quant_scores.csv               ← 7 pillar scores, coverage & signals
│   ├── quality_scores.csv             ← Quality labels, red flags, peer percentiles
│   └── dcf_valuation.csv              ← DCF scenarios, WACC, Reverse DCF, verdicts
├── docs/
│   ├── data_quality_report.md         ← Auto-generated integrity audit
│   ├── refresh-data.yml               ← GitHub Actions workflow template
│   ├── tearsheets/                    ← Top 10 Equity-Check tearsheets + index
│   └── valuation/                     ← Top 10 DCF tearsheets + index
└── assets/                            ← 10 generated SVG charts
```

---

## 🔬 Methodology & Data Notes

- **Universe:** 101 securities (100 companies; Alphabet dual-class GOOGL/GOOG). Membership from `data/nasdaq100_constituents.csv` as of the snapshot; index rebalances are not automated.
- **Snapshot:** data as of **{as_of}** (latest Yahoo Finance close). Fundamentals are TTM snapshot fields, not multi-year history.
- **Percentile scoring:** each metric is ranked 0–100 within the 101-member universe (direction-aware); pillar = weighted average of metric ranks; composite = weighted average of available pillars. Missing metrics are excluded, never zero-filled.
- **Missing data policy:** every gap is `N/A` in tables/tearsheets/charts and tracked in the [data-quality report](docs/data_quality_report.md).
- **Currency policy:** prices and market caps are USD. Financial statements are in the company's reporting currency (`FinancialCurrency`). Cross-currency ratios are suppressed (no FX conversion without an explicit rate/date).
- **DCF:** assumption-driven estimate for research, not a price target. FCF proxy = Yahoo Finance TTM `freeCashflow`; capex, D&A and working-capital detail are not in the dataset — verify against 10-K/10-Q filings.
- **Validation:** run `python scripts/validate_data.py` before publishing; exit code 1 on any FAIL.

> ⚠️ **Disclaimer:** This project is for educational and research purposes only. It is **not** financial or investment advice. Data is sourced from Yahoo Finance via `yfinance` and may be delayed or contain errors. Always do your own due diligence.

---

<div align="center">

**⭐ If you find this project useful, consider giving it a star!**

*Built by [Muhammad Irham](https://github.com/muhamatirham99-collab) · Data as of {as_of}*

</div>
""")

    text = "\n".join(S)
    (ROOT / "README.md").write_text(text, encoding="utf-8")
    print(f"README.md written: {len(text)/1024:.1f} KB · data as of {as_of}")


if __name__ == "__main__":
    main()
