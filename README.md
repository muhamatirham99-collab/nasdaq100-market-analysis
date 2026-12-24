<div align="center">

# 📈 Nasdaq-100 Quantitative Intelligence Engine

**Institutional-grade fundamental screening, 7-factor scoring, earnings-quality diagnostics, DCF valuation and visual analytics for all 101 Nasdaq-100 constituents.**

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-1A7F37.svg)](LICENSE)
[![Data: Yahoo Finance](https://img.shields.io/badge/Data-Yahoo%20Finance-6001D2?logo=yahoo&logoColor=white)](https://finance.yahoo.com/)
[![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](app/dashboard.py)
[![Auto Refresh](https://img.shields.io/badge/Data%20Refresh-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)](docs/refresh-data.yml)
[![Data Validated](https://img.shields.io/badge/Data%20Audit-Automated-1A7F37)](docs/data_quality_report.md)
[![Constituents](https://img.shields.io/badge/Constituents-101-0969DA)](#)
[![Data As Of](https://img.shields.io/badge/Data%20As%20Of-2026-12-23-0969DA)](#)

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

## 🔎 Snapshot Dashboard — Data as of 2026-12-23

| Metric | Value |
|:---|---:|
| Universe | **101 securities** / 101 unique tickers (GOOGL + GOOG dual class) |
| Aggregate market cap | **$44.9T** |
| Largest sector | Technology — **51.8%** of index market cap |
| 10Y US Treasury risk-free rate (`^TNX`) | **5.03%** |
| QQQ 1-year price return | **+9.9%** |
| Quant signals | Strong Buy **2** · Buy **9** · Hold **36** · Underweight **49** · Avoid **5** |
| Earnings-quality labels | 🟢 Green **49** · 🟡 Yellow **37** · 🔴 Red **5** · 🟣 Loss-making **9** · ⚪ N/A **1** |
| DCF verdicts (computed) | `81` of 101 → Undervalued **18** · Fair **8** · Overvalued **55** · N/A **20** |

---

## 🔧 Audit Fixes & Data-Integrity Upgrades

This release fixes the issues found in the repository audit:

1. **Missing fundamentals are no longer coerced to zero.** Missing FCF (e.g. ADBE, ANT, HONA, SPCX), ROE and beta now remain `NaN` → rendered `N/A` and skipped in percentile scoring. Previously `value or 0` silently produced fake cheap/cash-rich readings.
2. **Cross-currency ratios are blocked.** Yahoo Finance reports prices/market cap in **USD** but financial statements in local currency. 4 tickers have non-USD statements (ASML, CCEP, FER in EUR; PDD in CNY). Ratios mixing the two (`NetCash / Market Cap`, `FCF Yield`, `EV/EBITDA`) produced artifacts (e.g. ASML EV/EBITDA of ~1,795x) and are now set to **`N/A`** — no FX conversion without an explicit rate. Currency-neutral ratios (margins, OCF/NI, ROE, growth, Rule of 40) remain valid.
3. **Stale README artifacts removed.** `nan%` and stale rankings are gone — every number in this README is regenerated from `data/*.csv` by [`scripts/generate_readme.py`](scripts/generate_readme.py).
4. **Sensitivity analysis bug fixed.** The DCF WACC grid now spans −50 bps to +300 bps using **unrounded** WACC; rounding no longer collapses adjacent columns.
5. **Automated audit added.** [`scripts/validate_data.py`](scripts/validate_data.py) fails CI if files are missing, tickers inconsistent, labels invalid, scenario ordering breaks or non-USD ratios leak through. See [`docs/data_quality_report.md`](docs/data_quality_report.md).

---

## 🧮 Composite Quantitative Score — Top 20 Ranking

Each stock is percentile-ranked within the 101-member universe on every metric, blended into pillars, then weighted into the composite score. Missing pillars are re-normalized over the available weights and tracked in `Factor_Coverage_Pct`.

| Pillar | Weight | Column | Metrics (sub-weights) |
|:---|---:|:---|:---|
| **Value** | 20% | `Score_Value` | Forward P/E 70% · EV/EBITDA 30% (USD statements only) — lower is better |
| **Profitability** | 20% | `Score_Profitability` | Net margin · Gross margin · ROE · ROA — equal weights |
| **Growth** | 15% | `Score_Growth` | Revenue growth 50% · Earnings growth 50% |
| **Cash Quality** | 15% | `Score_CashQuality` | OCF/NI cash conversion 50% (capped 0–2x) · FCF margin 50% (winsorized −50%…+60%) |
| **Balance Sheet** | 10% | `Score_BalanceSheet` | Net cash / market cap 50% · Current ratio 25% · Debt/Equity 25% (inverted) |
| **Momentum** | 10% | `Score_Momentum` | 12-1 month price momentum (skip most recent month) |
| **Sentiment** | 10% | `Score_Sentiment` | Analyst mean-target upside (requires ≥ 5 covering analysts) |

> **Signals:** `≥ 80` Strong Buy · `65–79.9` Buy · `50–64.9` Hold · `35–49.9` Underweight · `< 35` Avoid


| # | Ticker | Company | Sector | Market Cap | Fwd P/E | Net Margin | ROE | Rev Growth | 12-1 Mom. | Score | Signal |
|---:|:---|:---|:---|---:|---:|---:|---:|---:|---:|---:|:---|
| 1 | **[SNDK](docs/tearsheets/SNDK.md)** | Sandisk Corporation | Technology | $99.4B | 2.5x | 67.0% | 141.2% | +377.9% | +166.8% | **90.7** | `Strong Buy` |
| 2 | **[MU](docs/tearsheets/MU.md)** | Micron Technology, Inc. | Technology | $871.8B | 3.8x | 69.3% | 104.5% | +366.3% | +156.2% | **89.2** | `Strong Buy` |
| 3 | **[NVDA](docs/tearsheets/NVDA.md)** | NVIDIA Corporation | Technology | $3.38T | 8.5x | 62.5% | 117.4% | +103.2% | -9.9% | **74.6** | `Buy` |
| 4 | **[STX](docs/tearsheets/STX.md)** | Seagate Technology Holdings plc | Technology | $139.1B | 9.4x | 31.9% | 259.4% | +61.0% | +85.0% | **74.0** | `Buy` |
| 5 | **[WDC](docs/tearsheets/WDC.md)** | Western Digital Corporation | Technology | $135.7B | 9.1x | 69.2% | 129.6% | +55.5% | +68.3% | **72.8** | `Buy` |
| 6 | **[ASML](docs/tearsheets/ASML.md)** | ASML Holding N.V. | Technology | $526.1B | 21.3x | 34.1% | 65.6% | +55.2% | +31.7% | **70.8** | `Buy` |
| 7 | **[LRCX](docs/tearsheets/LRCX.md)** | Lam Research Corporation | Technology | $226.4B | 14.9x | 32.3% | 70.1% | +54.4% | +20.0% | **68.6** | `Buy` |
| 8 | **[AMAT](docs/tearsheets/AMAT.md)** | Applied Materials, Inc. | Technology | $237.8B | 12.2x | 29.3% | 43.4% | +53.1% | +34.6% | **66.4** | `Buy` |
| 9 | **[TER](docs/tearsheets/TER.md)** | Teradyne, Inc. | Technology | $35.4B | 18.6x | 27.5% | 42.7% | +69.8% | +18.6% | **66.1** | `Buy` |
| 10 | **[AVGO](docs/tearsheets/AVGO.md)** | Broadcom Inc. | Technology | $1.91T | 13.0x | 42.7% | 46.9% | +96.7% | -7.7% | **66.0** | `Buy` |
| 11 | **FANG** | Diamondback Energy, Inc. | Energy | $50.8B | 8.2x | 11.6% | 4.9% | +32.0% | +21.5% | **65.4** | `Buy` |
| 12 | **ADI** | Analog Devices, Inc. | Technology | $175.0B | 18.3x | 32.9% | 14.8% | +42.2% | +38.5% | **63.5** | `Hold` |
| 13 | **INTU** | Intuit Inc. | Technology | $73.5B | 10.8x | 22.0% | 25.6% | +12.1% | -58.6% | **63.0** | `Hold` |
| 14 | **ADSK** | Autodesk, Inc. | Technology | $44.9B | 15.1x | 23.0% | 55.5% | +16.6% | -15.0% | **62.6** | `Hold` |
| 15 | **TXN** | Texas Instruments Incorporated | Technology | $268.4B | 24.9x | 34.2% | 39.7% | +27.7% | +66.4% | **62.0** | `Hold` |
| 16 | **KLAC** | KLA Corporation | Technology | $183.2B | 19.9x | 36.2% | 91.4% | +28.9% | +15.8% | **60.4** | `Hold` |
| 17 | **ADBE** | Adobe Inc. | Technology | $79.8B | 6.7x | 27.4% | 61.3% | +10.8% | -37.4% | **59.2** | `Hold` |
| 18 | **BKNG** | Booking Holdings Inc. | Consumer Cyclical | $112.5B | 12.4x | 25.5% | N/A | -1.3% | -32.5% | **58.4** | `Hold` |
| 19 | **META** | Meta Platforms, Inc. | Communication Services | $1.87T | 20.5x | 31.1% | 32.3% | +26.1% | -14.7% | **58.2** | `Hold` |
| 20 | **ALAB** | Astera Labs, Inc. | Technology | $37.0B | 29.2x | 29.6% | 28.2% | +153.7% | +9.7% | **58.0** | `Hold` |

> Ticker links open the Equity-Check tearsheet where available (Top 10). `N/A` = not reported by the source.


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

## 🩺 Equity Check — Quality of Earnings

Fundamentals-first diagnostics with facts (reported TTM figures) separated from interpretation. Every tearsheet cites its source, shows peer percentiles within the 101-member universe and ends with explicit invalidation triggers.

**Label rules**

| Label | Rule | Meaning |
|:---|:---|:---|
| 🟢 `Green` | OCF/NI ≥ 1.0x **and** FCF margin ≥ 10% | Earnings are cash-backed |
| 🟡 `Yellow` | OCF/NI ≥ 0.8x (not Green) | Acceptable — watch capex & working capital |
| 🔴 `Red` | OCF/NI < 0.8x | Weak cash conversion / accrual risk |
| 🟣 `Loss-making` | TTM net income ≤ 0 | Cash-conversion ratios not meaningful |
| ⚪ `N/A` | Insufficient cash-flow data | Not scored |


**Top 10 Quant Picks — Tearsheet Index**

| # | Ticker | Company | Sector | Quality | OCF/NI | FCF Margin | Rule of 40 | Net Cash / MCap | Score |
|---:|:---|:---|:---|:---|---:|---:|---:|---:|---:|
| 1 | [SNDK](docs/tearsheets/SNDK.md) | Sandisk Corporation | Technology | 🟡 `Yellow` | 0.90x | 38.8% | 444.9 | +5.0% | 90.7 |
| 2 | [MU](docs/tearsheets/MU.md) | Micron Technology, Inc. | Technology | 🟢 `Green` | 1.02x | 25.8% | 435.6 | +8.0% | 89.2 |
| 3 | [NVDA](docs/tearsheets/NVDA.md) | NVIDIA Corporation | Technology | 🔴 `Red` | 0.70x | 21.4% | 165.7 | +1.1% | 74.6 |
| 4 | [STX](docs/tearsheets/STX.md) | Seagate Technology Holdings plc | Technology | 🟢 `Green` | 1.10x | 16.6% | 92.9 | -1.0% | 74.0 |
| 5 | [WDC](docs/tearsheets/WDC.md) | Western Digital Corporation | Technology | 🔴 `Red` | 0.49x | 18.9% | 124.7 | +0.3% | 72.8 |
| 6 | [ASML](docs/tearsheets/ASML.md) | ASML Holding N.V. | Technology | 🟢 `Green` | 1.69x | 26.3% | 89.3 | N/A | 70.8 |
| 7 | [LRCX](docs/tearsheets/LRCX.md) | Lam Research Corporation | Technology | 🟡 `Yellow` | 0.90x | 17.4% | 86.7 | +1.6% | 68.6 |
| 8 | [AMAT](docs/tearsheets/AMAT.md) | Applied Materials, Inc. | Technology | 🟡 `Yellow` | 0.88x | 7.0% | 82.4 | +0.9% | 66.4 |
| 9 | [TER](docs/tearsheets/TER.md) | Teradyne, Inc. | Technology | 🟡 `Yellow` | 0.97x | 12.0% | 97.3 | +0.9% | 66.1 |
| 10 | [AVGO](docs/tearsheets/AVGO.md) | Broadcom Inc. | Technology | 🟢 `Green` | 1.04x | 31.2% | 139.4 | -1.5% | 66.0 |

→ Full index: [`docs/tearsheets/README.md`](docs/tearsheets/README.md) · Top 10 stock tearsheets: [SNDK](docs/tearsheets/SNDK.md), [MU](docs/tearsheets/MU.md), [NVDA](docs/tearsheets/NVDA.md), [STX](docs/tearsheets/STX.md), [WDC](docs/tearsheets/WDC.md), [ASML](docs/tearsheets/ASML.md), [LRCX](docs/tearsheets/LRCX.md), [AMAT](docs/tearsheets/AMAT.md), [TER](docs/tearsheets/TER.md), [AVGO](docs/tearsheets/AVGO.md)


---

## 💰 DCF Valuation — Transparent, Scenario-Based, USD-Only

**Method:** 5-year explicit free-cash-flow projection (Year 1 growth fades linearly to terminal growth by Year 5), discounted at a CAPM-based WACC, plus a Gordon-growth terminal value discounted to present.

| Component | Assumption | Basis |
|:---|---:|:---|
| Equity risk premium | **4.5%** | Assumption |
| Credit spread (pre-tax cost of debt) | **1.5%** | Assumption |
| Tax rate | **21%** | US statutory |
| Risk-free rate | **5.03%** | Fact — 10Y UST (`^TNX`) as of 2026-12-23 |
| Beta | Company beta, fallback `Beta_QQQ` vs QQQ | Fact (Yahoo / computed) |
| WACC | CAPM: `E/V·(Rf + β·ERP) + D/V·(Rf + spread)·(1 − tax)` | Derived |
| Terminal growth | Base **2.5%** · Bull **3.0%** · Bear **1.5%** | Assumption |
| Initial FCF growth (Y1) | Base clamp(rev growth, 0–25%) · Bull +10pp (cap 35%) · Bear −10pp (floor 0%) | Assumption |
| Scenario WACC | Bull −0.5pp · Bear +0.5pp | Assumption |
| Currency gate | Statements must be USD; otherwise `N/A` | Rule — no FX conversion |

> **Reverse DCF:** solves the Year-1 FCF growth rate that makes the DCF value equal to today's price (at Base WACC and terminal growth) — a check on how ambitious the market's embedded expectations are.

**Top 10 Quant Picks — DCF Summary** *(model output, not a price target)*


| Rank | Ticker | Company | Price | Bear | Base | Bull | Base Upside | Verdict | Reverse DCF Implied Y1 Growth |
|---:|:---|:---|---:|---:|---:|---:|---:|:---|---:|
| 1 | [SNDK](docs/valuation/SNDK.md) | Sandisk Corporation | $86.34 | $80.46 | $104.36 | $132.12 | +20.9% | `Undervalued` | 14.7% |
| 2 | [MU](docs/valuation/MU.md) | Micron Technology, Inc. | $771.03 | $435.97 | $562.18 | $710.29 | -27.1% | `Overvalued` | 44.3% |
| 3 | [NVDA](docs/valuation/NVDA.md) | NVIDIA Corporation | $140.81 | $31.81 | $42.27 | $54.59 | -70.0% | `Overvalued` | 102.0% |
| 4 | [STX](docs/valuation/STX.md) | Seagate Technology Holdings plc | $606.11 | $90.96 | $125.16 | $165.58 | -79.3% | `Overvalued` | 125.5% |
| 5 | [WDC](docs/valuation/WDC.md) | Western Digital Corporation | $362.62 | $68.10 | $91.06 | $118.07 | -74.9% | `Overvalued` | 114.2% |
| 6 | [ASML](docs/valuation/ASML.md) | ASML Holding N.V. | $1,365.01 | N/A | N/A | N/A | N/A | `N/A` | N/A |
| 7 | [LRCX](docs/valuation/LRCX.md) | Lam Research Corporation | $181.28 | $40.41 | $54.01 | $70.17 | -70.2% | `Overvalued` | 102.9% |
| 8 | [AMAT](docs/valuation/AMAT.md) | Applied Materials, Inc. | $302.12 | $38.37 | $52.37 | $69.29 | -82.7% | `Overvalued` | 144.6% |
| 9 | [TER](docs/valuation/TER.md) | Teradyne, Inc. | $226.39 | $45.50 | $62.06 | $81.96 | -72.6% | `Overvalued` | 107.3% |
| 10 | [AVGO](docs/valuation/AVGO.md) | Broadcom Inc. | $399.65 | $82.90 | $119.43 | $164.14 | -70.1% | `Overvalued` | 96.0% |

→ Full index: [`docs/valuation/README.md`](docs/valuation/README.md) · Verdict labels: `Undervalued` (> +15% vs price) · `Fair` (−15% to +15%) · `Overvalued` (< −15%) · `N/A` (not computed)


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
| `Sharpe_1Y` | `(Return_1Y − Rf) / Volatility_1Y` using the 10Y UST rate (5.03%) |

**Market inputs:** risk-free rate **5.03%** (`^TNX`) · QQQ 1Y return **+9.94%** · data as of **2026-12-23**


**Top 10 by 12-1 Momentum**

| # | Ticker | 1M | 3M | 6M | 1Y | 12-1 Momentum | Volatility | Max DD | Beta vs QQQ | Sharpe |
|---:|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **MRNA** | +27.9% | +36.9% | +312.6% | +637.6% | +476.9% | 194.9% | -34.2% | 1.08x | 3.25 |
| 2 | **SNDK** | +9.0% | -62.0% | -63.9% | +190.7% | +166.8% | 114.9% | -74.8% | 2.97x | 1.62 |
| 3 | **MU** | +8.9% | -28.6% | -36.4% | +179.1% | +156.2% | 88.9% | -51.0% | 2.66x | 1.96 |
| 4 | **AMD** | +7.5% | -22.5% | -8.4% | +126.9% | +111.0% | 78.3% | -37.7% | 2.53x | 1.55 |
| 5 | **CRWD** | +10.5% | -3.4% | +50.6% | +110.7% | +90.7% | 61.9% | -27.5% | 0.92x | 1.71 |
| 6 | **STX** | +16.7% | -33.0% | -40.8% | +115.8% | +85.0% | 81.6% | -58.2% | 2.16x | 1.36 |
| 7 | **PANW** | +43.6% | +25.3% | +72.8% | +163.7% | +83.7% | 55.6% | -26.9% | 0.89x | 2.85 |
| 8 | **MRVL** | +13.7% | -36.4% | -41.5% | +94.4% | +71.0% | 89.6% | -61.3% | 2.61x | 1.00 |
| 9 | **WDC** | +22.1% | -19.4% | -46.3% | +105.5% | +68.3% | 86.6% | -65.0% | 2.36x | 1.16 |
| 10 | **TXN** | +0.9% | +9.0% | -4.9% | +67.8% | +66.4% | 49.6% | -23.4% | 1.30x | 1.26 |

> Short-history listings (e.g. recent spin-offs/IPOs) have `N/A` for metrics that need a full window. Full table: [`data/risk_momentum.csv`](data/risk_momentum.csv)


---

## 💵 Top 10 Free Cash Flow Generators (TTM)


| # | Ticker | Company | Sector | TTM Free Cash Flow | Net Margin | Fwd P/E |
|---:|:---|:---|:---|---:|---:|---:|
| 1 | **AAPL** | Apple Inc. | Technology | $105.7B | 27.6% | 32.4x |
| 2 | **NVDA** | NVIDIA Corporation | Technology | $77.3B | 62.5% | 8.5x |
| 3 | **MU** | Micron Technology, Inc. | Technology | $47.3B | 69.3% | 3.7x |
| 4 | **AVGO** | Broadcom Inc. | Technology | $33.2B | 42.7% | 13.0x |
| 5 | **GM** | General Motors Company | Consumer Cyclical | $28.5B | 2.1% | 6.1x |
| 6 | **NFLX** | Netflix, Inc. | Communication Services | $25.5B | 29.7% | 17.2x |
| 7 | **COST** | Costco Wholesale Corporation | Consumer Defensive | $19.7B | 3.1% | 41.8x |
| 8 | **META** | Meta Platforms, Inc. | Communication Services | $16.8B | 31.1% | 20.5x |
| 9 | **TMUS** | T-Mobile US, Inc. | Communication Services | $16.4B | 12.0% | 11.9x |
| 10 | **CMCSA** | Comcast Corporation | Communication Services | $13.1B | 9.2% | 7.7x |

> Only companies whose financial statements are reported in **USD** are ranked here. 4 non-USD filers (ASML, CCEP, FER, PDD) are excluded so local-currency cash flow is never mislabelled as USD; their statement figures remain available in `data/nasdaq100_quality_metrics.csv` with explicit currency columns.


## 🏦 Top 10 Dividend Payers


| # | Ticker | Company | Dividend Yield | Payout Ratio | Market Cap |
|---:|:---|:---|---:|---:|---:|
| 1 | **CMCSA** | Comcast Corporation | 5.17% | 42% | $96.2B |
| 2 | **KMB** | Kimberly-Clark Corporation | 5.01% | 97% | $62.3B |
| 3 | **PAYX** | Paychex, Inc. | 4.43% | 92% | $39.4B |
| 4 | **PEP** | PepsiCo, Inc. | 4.34% | 73% | $190.4B |
| 5 | **EXC** | Exelon Corporation | 3.88% | 65% | $45.2B |
| 6 | **MDLZ** | Mondelez International, Inc. | 3.32% | 64% | $80.1B |
| 7 | **AEP** | American Electric Power Company, Inc. | 3.14% | 62% | $68.3B |
| 8 | **XEL** | Xcel Energy Inc. | 3.06% | 55% | $51.0B |
| 9 | **TMUS** | T-Mobile US, Inc. | 2.99% | 39% | $179.5B |
| 10 | **KDP** | Keurig Dr Pepper Inc. | 2.81% | 83% | $47.3B |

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
