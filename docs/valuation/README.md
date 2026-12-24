# DCF Valuation Tearsheets — Top 10 Quantitative Picks

Transparent 5-year FCF DCF with Base / Bull / Bear scenarios, WACC × terminal-growth
sensitivity, Reverse DCF (implied growth) and an explicit Fact vs Assumption audit.
**USD only** — companies with non-USD financial statements or missing core inputs are
marked `N/A` (no FX conversion, no forced target price).

Data as of **2026-12-23**. Risk-free rate: **5.0%** (10Y US Treasury, ^TNX).

| Rank | Ticker | Company | Sector | Price | Bear | Base | Bull | Base Upside | Verdict | Implied Y1 Growth (Reverse DCF) |
|---:|:---|:---|:---|---:|---:|---:|---:|---:|:---|---:|
| 1 | [SNDK](SNDK.md) | Sandisk Corporation | Technology | $86.34 | $80.46 | $104.36 | $132.12 | +20.9% | `Undervalued` | 14.7% |
| 2 | [MU](MU.md) | Micron Technology, Inc. | Technology | $771.03 | $435.97 | $562.18 | $710.29 | -27.1% | `Overvalued` | 44.3% |
| 3 | [NVDA](NVDA.md) | NVIDIA Corporation | Technology | $140.81 | $31.81 | $42.27 | $54.59 | -70.0% | `Overvalued` | 102.0% |
| 4 | [STX](STX.md) | Seagate Technology Holdings plc | Technology | $606.11 | $90.96 | $125.16 | $165.58 | -79.4% | `Overvalued` | 125.5% |
| 5 | [WDC](WDC.md) | Western Digital Corporation | Technology | $362.62 | $68.10 | $91.06 | $118.07 | -74.9% | `Overvalued` | 114.3% |
| 6 | [ASML](ASML.md) | ASML Holding N.V. | Technology | $1,365.01 | N/A | N/A | N/A | N/A | `N/A` | N/A |
| 7 | [LRCX](LRCX.md) | Lam Research Corporation | Technology | $181.28 | $40.41 | $54.01 | $70.17 | -70.2% | `Overvalued` | 102.9% |
| 8 | [AMAT](AMAT.md) | Applied Materials, Inc. | Technology | $302.12 | $38.37 | $52.37 | $69.29 | -82.7% | `Overvalued` | 144.6% |
| 9 | [TER](TER.md) | Teradyne, Inc. | Technology | $226.39 | $45.50 | $62.06 | $81.96 | -72.6% | `Overvalued` | 107.3% |
| 10 | [AVGO](AVGO.md) | Broadcom Inc. | Technology | $399.65 | $82.90 | $119.43 | $164.14 | -70.1% | `Overvalued` | 96.0% |

> **Model assumptions (not facts):** ERP 4.5% · credit spread 1.5% · tax 21% · terminal growth Base 2.5% / Bull 3.0% / Bear 1.5% · initial growth Base = clamp(rev growth, 0–25%), Bull +10pp (cap 35%), Bear −10pp (floor 0%) · WACC ±0.5pp in Bull/Bear.
>
> Source: Yahoo Finance TTM snapshot via `yfinance`; `scripts/dcf_valuation.py`. **Not investment advice** — DCF output is an assumption-driven estimate, not a price target. Verify against primary filings (10-K/10-Q).
