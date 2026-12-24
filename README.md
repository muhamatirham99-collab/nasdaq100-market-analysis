<div align="center">

# 📈 Nasdaq-100 Quantitative Intelligence Engine

**Institutional-grade fundamental screening, multi-factor scoring, and visual analytics for all 101 Nasdaq-100 constituents.**

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-1A7F37.svg)](LICENSE)
[![Data: Yahoo Finance](https://img.shields.io/badge/Data-Yahoo%20Finance-6001D2?logo=yahoo&logoColor=white)](https://finance.yahoo.com/)
[![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](app/dashboard.py)
[![Automated Refresh](https://img.shields.io/badge/Data%20Refresh-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)](docs/refresh-data.yml)
[![Constituents](https://img.shields.io/badge/Constituents-101-0969DA)](#)

</div>

---

## 🚀 What Makes This Repository Different

Most stock datasets are just raw CSVs. This project is a **complete quantitative research stack**:

| Feature | Description |
|:---|:---|
| 📊 **Full 33-metric fundamental dataset** | Every one of the 101 Nasdaq-100 constituents — valuation, margins, ROE, ROA, FCF, balance sheet, analyst targets |
| 🧮 **Multi-factor Quant Score (0–100)** | Five-pillar percentile model: Value 25% · Quality 25% · Growth 20% · Cash Flow 15% · Sentiment 15% |
| 📈 **6 publication-grade charts** | Auto-generated via `matplotlib`, embedded directly in this README |
| 🖥️ **Interactive Streamlit screener** | Filter by sector, market cap, score & signal with live Plotly charts |
| 🔄 **Fully automated pipeline** | GitHub Actions refreshes prices, fundamentals, scores & charts every weekday after US close |
| 🧪 **Reproducible scripts** | Clean `scripts/` pipeline: fetch → score → visualize |

---

## 🧮 Composite Quantitative Score — Top 20 Ranking

Each stock is percentile-ranked within the index across five pillars, then combined into a weighted score:

| Pillar | Weight | Metrics |
|:---|---:|:---|
| **Value** | 25% | Forward P/E (inverted) |
| **Quality** | 25% | Net margin · Operating margin · ROE |
| **Growth** | 20% | Revenue growth · Earnings growth |
| **Cash Flow** | 15% | Free cash flow yield (FCF / Market Cap) |
| **Sentiment** | 15% | Analyst consensus upside (Target / Close − 1) |

> Signals: `≥80` Strong Buy · `65–79` Buy · `50–64` Hold · `35–49` Underweight · `<35` Avoid

| # | Ticker | Company | Sector | Market Cap | Fwd P/E | Net Margin | ROE | Rev Growth | Score | Signal |
|---:|:---|:---|:---|---:|---:|---:|---:|---:|---:|:---|
| 1 | **SNDK** | Sandisk Corporation | Technology | $104.5B | 2.6x | 67.0% | 141.2% | +377.9% | **98.3** | `Strong Buy` |
| 2 | **MU** | Micron Technology, Inc. | Technology | $904.5B | 3.9x | 69.3% | 104.5% | +366.3% | **94.2** | `Strong Buy` |
| 3 | **NVDA** | NVIDIA Corporation | Technology | $3.39T | 8.5x | 62.5% | 117.4% | +103.2% | **87.1** | `Strong Buy` |
| 4 | **WDC** | Western Digital Corporation | Technology | $137.2B | 9.2x | 69.2% | 129.6% | +55.5% | **82.5** | `Strong Buy` |
| 5 | **STX** | Seagate Technology Holdings plc | Technology | $140.4B | 9.5x | 31.9% | 259.4% | +61.0% | **81.9** | `Strong Buy` |
| 6 | **LRCX** | Lam Research Corporation | Technology | $238.8B | 15.7x | 32.3% | 70.1% | +54.4% | **76.3** | `Buy` |
| 7 | **AVGO** | Broadcom Inc. | Technology | $1.91T | 13.0x | 42.7% | 46.9% | +96.7% | **74.8** | `Buy` |
| 8 | **ADSK** | Autodesk, Inc. | Technology | $44.9B | 15.1x | 23.0% | 55.5% | +16.6% | **72.6** | `Buy` |
| 9 | **AMAT** | Applied Materials, Inc. | Technology | $250.1B | 12.8x | 29.3% | 43.4% | +53.1% | **72.4** | `Buy` |
| 10 | **NFLX** | Netflix, Inc. | Communication Services | $259.0B | 16.8x | 29.7% | 53.5% | +11.8% | **71.1** | `Buy` |
| 11 | **INTU** | Intuit Inc. | Technology | $72.8B | 10.7x | 22.0% | 25.6% | +12.1% | **71.0** | `Buy` |
| 12 | **FANG** | Diamondback Energy, Inc. | Energy | $47.8B | 8.2x | 11.6% | 4.9% | +32.0% | **69.5** | `Buy` |
| 13 | **ASML** | ASML Holding N.V. | Technology | $542.9B | 22.0x | 34.1% | 65.6% | +55.2% | **67.8** | `Buy` |
| 14 | **TER** | Teradyne, Inc. | Technology | $38.1B | 20.1x | 27.5% | 42.7% | +69.8% | **67.8** | `Buy` |
| 15 | **BKNG** | Booking Holdings Inc. | Consumer Cyclical | $112.5B | 12.4x | 25.5% | nan% | -1.3% | **66.9** | `Buy` |
| 16 | **ADI** | Analog Devices, Inc. | Technology | $177.7B | 18.6x | 32.9% | 14.8% | +42.2% | **66.0** | `Buy` |
| 17 | **PDD** | PDD Holdings Inc. | Consumer Cyclical | $124.9B | 7.0x | 20.5% | 21.3% | +0.1% | **64.8** | `Hold` |
| 18 | **TMUS** | T-Mobile US, Inc. | Communication Services | $178.5B | 11.8x | 12.0% | 19.4% | +7.4% | **64.4** | `Hold` |
| 19 | **KLAC** | KLA Corporation | Technology | $191.6B | 20.9x | 36.2% | 91.4% | +28.9% | **64.1** | `Hold` |
| 20 | **NXPI** | NXP Semiconductors N.V. | Technology | $68.7B | 14.9x | 23.4% | 28.7% | +19.3% | **63.7** | `Hold` |

---

## 📸 Visual Analytics

### Valuation vs Growth Matrix — Bubble Size = Market Cap
*Bottom-left = cheap quality · Top-left = high growth at low multiple · Bottom-right = expensive*

![Valuation vs Growth](assets/valuation_vs_growth.svg)

### Top 15 Constituents by Market Capitalization
![Top 15 Market Cap](assets/top15_marketcap.svg)

### Index Sector Allocation — $44.9 Trillion Total
![Sector Allocation](assets/sector_allocation.svg)

### Multi-Factor Quant Score Ranking
![Quant Score Top 20](assets/quant_score_top20.svg)

### Free Cash Flow Powerhouses
![FCF Leaders](assets/fcf_leaders.svg)

### Top Dividend Payers
![Dividend Yield](assets/dividend_yield.svg)

---

## 💰 Top 10 Free Cash Flow Generators

| Ticker | Company | Sector | FCF | Net Margin | Fwd P/E |
|:---|:---|:---|---:|---:|---:|
| **AAPL** | Apple Inc. | Technology | $105.7B | 27.6% | 32.3x |
| **NVDA** | NVIDIA Corporation | Technology | $77.3B | 62.5% | 8.5x |
| **PDD** | PDD Holdings Inc. | Consumer Cyclical | $55.1B | 20.5% | 7.0x |
| **MU** | Micron Technology, Inc. | Technology | $47.3B | 69.3% | 3.9x |
| **AVGO** | Broadcom Inc. | Technology | $33.2B | 42.7% | 13.0x |
| **GM** | General Motors Company | Consumer Cyclical | $28.5B | 2.1% | 6.1x |
| **NFLX** | Netflix, Inc. | Communication Services | $25.5B | 29.7% | 16.8x |
| **COST** | Costco Wholesale Corporation | Consumer Defensive | $19.7B | 3.1% | 41.1x |
| **META** | Meta Platforms, Inc. | Communication Services | $16.8B | 31.1% | 20.3x |
| **TMUS** | T-Mobile US, Inc. | Communication Services | $16.4B | 12.0% | 11.8x |

## 🏦 Top 10 Dividend Payers

| Ticker | Company | Dividend Yield | Payout Ratio | Market Cap |
|:---|:---|---:|---:|---:|
| **CMCSA** | Comcast Corporation | 5.17% | 42% | $93.1B |
| **KMB** | Kimberly-Clark Corporation | 5.01% | 97% | $63.0B |
| **PAYX** | Paychex, Inc. | 4.41% | 90% | $38.3B |
| **PEP** | PepsiCo, Inc. | 4.34% | 73% | $186.5B |
| **EXC** | Exelon Corporation | 3.88% | 65% | $44.9B |
| **MDLZ** | Mondelez International, Inc. | 3.32% | 64% | $79.4B |
| **AEP** | American Electric Power Company, Inc. | 3.14% | 62% | $67.5B |
| **XEL** | Xcel Energy Inc. | 3.06% | 55% | $50.2B |
| **TMUS** | T-Mobile US, Inc. | 2.99% | 39% | $178.5B |
| **FANG** | Diamondback Energy, Inc. | 2.84% | 57% | $47.8B |

---

## ⚡ Quickstart

```bash
# 1. Clone & install
git clone https://github.com/muhamatirham99-collab/nasdaq100-market-analysis.git
cd nasdaq100-market-analysis
pip install -r requirements.txt

# 2. Refresh data (prices + fundamentals via Yahoo Finance API)
python scripts/fetch_data.py

# 3. Recompute quant scores
python scripts/quant_scoring.py

# 4. Regenerate all charts
python scripts/generate_charts.py

# 5. Launch the interactive dashboard
streamlit run app/dashboard.py
```

> 🔄 **Enable Auto-Refresh:** Copy `docs/refresh-data.yml` to `.github/workflows/refresh-data.yml` (or add it via the GitHub web UI) to activate the weekday data-refresh workflow. GitHub requires the `workflow` token scope for API-based workflow creation.

---

## 📂 Repository Architecture

```
nasdaq100-market-analysis/
├── README.md                          ← You are here
├── requirements.txt
├── LICENSE
├── docs/refresh-data.yml              ← Auto-refresh workflow (weekdays 22:00 UTC)
│                                         copy to .github/workflows/ to activate
├── app/
│   └── dashboard.py                   ← Interactive Streamlit screener
├── scripts/
│   ├── fetch_data.py                  ← yfinance data pipeline
│   ├── quant_scoring.py               ← 5-pillar composite scoring model
│   └── generate_charts.py             ← Publication-grade chart generator
├── data/
│   ├── nasdaq100_constituents.csv     ← 101 index members
│   ├── nasdaq100_latest.csv           ← Latest OHLCV snapshot
│   ├── nasdaq100_all_101_extended.csv ← 33-metric fundamentals (master)
│   ├── nasdaq100_top30.csv            ← Top 30 by market cap
│   └── quant_scores.csv               ← Composite scores, ranks & signals
└── assets/                            ← Generated vector charts (SVG)
```

---

## 🔬 Methodology

- **Universe:** 101 securities (100 companies; Alphabet dual-class GOOGL/GOOG) — constituents as of Dec 21, 2026
- **Price data:** Latest daily OHLCV via Yahoo Finance
- **Fundamentals:** Trailing/forward valuation, margins, ROE/ROA, cash flow, balance sheet, analyst consensus (`yfinance`)
- **Scoring:** Percentile-rank normalization (0–100) within the index, weighted across 5 factor pillars; missing pillars are re-normalized
- **Signals:** Threshold labels derived solely from the composite score

> ⚠️ **Disclaimer:** This project is for educational and research purposes only. It is **not** financial advice. Data is sourced from Yahoo Finance and may be delayed or contain errors. Always do your own due diligence.

---

<div align="center">

**⭐ If you find this project useful, consider giving it a star!**

</div>
