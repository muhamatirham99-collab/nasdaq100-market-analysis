# 📊 Nasdaq-100 (US100) Comprehensive Market & Fundamental Analysis
*Automated quantitative equity analysis generated via Python & Yahoo Finance API.*

## 📌 Overview
This repository contains automated data extraction, cleaning, and fundamental analysis scripts for all **101 constituents** of the **Nasdaq-100 Index**. It evaluates market capitalizations, forward valuations, profitability metrics (ROE, Net Margins), cash flow generation, and Wall Street consensus upside.

---

## 🏆 Top 10 Market Cap Leaders
| Ticker | Company | Market Cap (USD) | Close Price | Forward P/E | Net Margin | ROE |
|:---|:---|---:|---:|---:|---:|---:|
| **AAPL** | Apple Inc. | $4,970.2B | $342.01 | 32.3 | 27.6% | 142.3% |
| **GOOGL** | Alphabet Inc. (A) | $3,567.2B | $290.16 | 18.8 | 50.0% | 44.3% |
| **GOOG** | Alphabet Inc. (C) | $3,514.5B | $285.87 | 18.5 | 50.0% | 44.3% |
| **MSFT** | Microsoft Corp. | $3,406.8B | $458.76 | 18.9 | 41.2% | 34.2% |
| **NVDA** | NVIDIA Corporation | $3,394.6B | $141.44 | 8.5 | 62.5% | 117.4% |
| **AMZN** | Amazon.com, Inc. | $2,915.4B | $269.62 | 24.7 | 16.9% | 27.4% |
| **SPCX** | SpaceX | $2,061.2B | $151.77 | 45.6 | -8.6% | N/A |
| **ANT** | Anthropic, PBC | $1,984.9B | $148.50 | -356.2 | 0.0% | N/A |
| **AVGO** | Broadcom Inc. | $1,912.6B | $399.79 | 13.0 | 42.7% | 46.9% |
| **META** | Meta Platforms, Inc. | $1,846.9B | $722.49 | 20.3 | 31.1% | 32.3% |

---

## 💰 Top Free Cash Flow (FCF) Generators
Companies generating the highest cash reserves after accounting for capital expenditures:
1. **Apple (AAPL)** — $105.65B
2. **NVIDIA (NVDA)** — $77.33B
3. **PDD Holdings (PDD)** — $55.05B
4. **Micron Technology (MU)** — $47.32B
5. **Broadcom (AVGO)** — $33.23B

---

## 💎 High-Growth & Attractive Valuations (Forward P/E < 30 & Rev. Growth > 10%)
| Ticker | Company | Forward P/E | Revenue Growth | Net Margin |
|:---|:---|---:|---:|---:|
| **MU** | Micron Technology | 3.9x | +366.3% | 69.3% |
| **NVDA** | NVIDIA Corporation | 8.5x | +103.2% | 62.5% |
| **AMAT** | Applied Materials | 12.8x | +53.1% | 29.3% |
| **LRCX** | Lam Research | 15.7x | +54.4% | 32.3% |
| **INTU** | Intuit Inc. | 10.6x | +12.1% | 22.0% |

---

## 📈 Top Analyst Consensus Upside (Wall Street Target Price vs. Close)
| Ticker | Company | Close Price | Target Mean Price | Upside Potential | Consensus |
|:---|:---|---:|---:|---:|:---|
| **MSTR** | Strategy Inc | $57.98 | $204.67 | **+253.0%** | Strong Buy |
| **SNDK** | Sandisk Corporation | $91.85 | $220.45 | **+140.0%** | Strong Buy |
| **NBIS** | Nebius Group | $99.37 | $218.27 | **+119.7%** | Buy |
| **LRCX** | Lam Research | $191.13 | $330.07 | **+72.7%** | Strong Buy |
| **AMAT** | Applied Materials | $317.75 | $539.69 | **+69.8%** | Strong Buy |

---

## 📂 Repository Files
- `nasdaq100_all_101_extended.csv`: Master dataset containing all 101 tickers and 33 fundamental columns.
- `nasdaq100_top30.csv`: Filtered top 30 companies by market capitalization.

## 🛠️ Tech Stack & Libraries
- Python 3.12
- `yfinance` (Data extraction)
- `pandas` (Data processing & aggregation)
- `pathlib` (File system management)
