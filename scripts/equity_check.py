"""
equity_check.py — Quality-of-Earnings Diagnostic & Equity Tearsheets
Author: Muhammad Irham (muhamatirham99-collab)

Implements a fundamentals-first "Equity Check" layer on top of the dataset:
separates FACT (reported TTM figures from Yahoo Finance) from INTERPRETATION,
compares each company with Nasdaq-100 peers via percentile ranks, assigns a
quality-of-earnings label, flags anomalies, and generates markdown tearsheets
for the Top 10 quantitative picks.

Quality labels (based on TTM figures):
    Green        OCF/NI >= 1.0x AND FCF margin >= 10%
    Yellow       OCF/NI >= 0.8x (but not Green)
    Red          OCF/NI < 0.8x
    Loss-making  Net income <= 0 (cash-conversion ratios not meaningful)
    N/A          Cash-flow data missing

Outputs:
    data/quality_scores.csv
    docs/tearsheets/{TICKER}.md  (Top 10 Quant Score picks)
    docs/tearsheets/README.md    (index)
"""

from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DOCS = ROOT / "docs" / "tearsheets"


def load_merged() -> tuple[pd.DataFrame, str | None]:
    base = pd.read_csv(DATA / "nasdaq100_all_101_extended.csv")
    df = base.copy()
    qm_path = DATA / "nasdaq100_quality_metrics.csv"
    if qm_path.exists():
        qm = pd.read_csv(qm_path)
        df = df.merge(qm, on="Ticker", how="left", suffixes=("", "_raw"))
    scores = pd.read_csv(DATA / "quant_scores.csv")
    keep = ["Ticker", "Rank", "Quant_Score", "Signal", "Factor_Coverage_Pct",
            "Score_Value", "Score_Profitability", "Score_Growth", "Score_CashQuality",
            "Score_BalanceSheet", "Score_Momentum", "Score_Sentiment"]
    df = df.merge(scores[[c for c in keep if c in scores.columns]], on="Ticker", how="left")
    as_of = None
    latest_path = DATA / "nasdaq100_latest.csv"
    if latest_path.exists():
        latest = pd.read_csv(latest_path)
        if "Date" in latest and latest["Date"].notna().any():
            as_of = str(latest["Date"].dropna().max())
    return df, as_of


def _pctl(series: pd.Series) -> pd.Series:
    s = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)
    return (s.rank(pct=True) * 100.0).round(0)


def derive(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    num = lambda col: pd.to_numeric(df[col], errors="coerce") if col in df.columns else pd.Series(np.nan, index=df.index)

    df["Revenue_M"] = num("totalRevenue") / 1e6
    df["NetIncome_M"] = num("netIncomeToCommon") / 1e6
    df["OCF_M"] = num("operatingCashflow") / 1e6
    df["FCF_M"] = num("freeCashflow") / 1e6
    df["EBITDA_M"] = num("ebitda") / 1e6
    # fallbacks to extended dataset only if raw quality fields are absent
    df["OCF_M"] = df["OCF_M"].fillna(num("operatingCashflow_raw") / 1e6)
    df["FCF_M"] = df["FCF_M"].fillna(num("FreeCashflow_M"))
    # Currency guard: prices/market cap are USD, statements use FinancialCurrency.
    # Cross-currency ratios are marked N/A (no FX conversion without an explicit rate).
    fin_ccy = df["FinancialCurrency"] if "FinancialCurrency" in df.columns else pd.Series(None, index=df.index)
    df["Financial_Currency"] = fin_ccy
    usd_fin = fin_ccy.eq("USD")

    df["NetCash_M"] = (num("totalCash") - num("totalDebt")) / 1e6
    df["NetCash_MC_pct"] = (df["NetCash_M"] / (num("MarketCap_B") * 1000.0) * 100.0).where(usd_fin)
    df["Gross_Margin"] = num("grossMargins")
    df["Net_Margin"] = num("ProfitMargins")
    df["CurrentRatio"] = num("currentRatio")
    df["QuickRatio"] = num("quickRatio")
    df["DebtToEquity"] = num("debtToEquity")

    pos_ni = df["NetIncome_M"].where(df["NetIncome_M"] > 0)
    df["OCF_NI"] = df["OCF_M"] / pos_ni
    df["FCF_NI"] = df["FCF_M"] / pos_ni
    df["FCF_Margin"] = df["FCF_M"] / df["Revenue_M"].where(df["Revenue_M"] > 0)
    df["Rule_of_40"] = num("RevenueGrowth") * 100.0 + num("ProfitMargins") * 100.0
    df["Upside_Pct"] = ((num("TargetMeanPrice") - num("Close")) / num("Close")) * 100.0

    def quality_label(r):
        if pd.isna(r["OCF_M"]) or pd.isna(r["NetIncome_M"]):
            return "N/A"
        if r["NetIncome_M"] <= 0:
            return "Loss-making"
        if pd.isna(r["OCF_NI"]):
            return "N/A"
        if r["OCF_NI"] >= 1.0 and pd.notna(r["FCF_Margin"]) and r["FCF_Margin"] >= 0.10:
            return "Green"
        if r["OCF_NI"] >= 0.8:
            return "Yellow"
        return "Red"

    df["Quality_Label"] = df.apply(quality_label, axis=1)

    def red_flags(r):
        flags = []
        if pd.notna(r["OCF_NI"]) and r["OCF_NI"] < 0.8 and pd.notna(r["NetIncome_M"]) and r["NetIncome_M"] > 0:
            flags.append(f"Low earnings cash conversion (OCF/NI {r['OCF_NI']:.2f}x < 0.8x)")
        if pd.notna(r["FCF_NI"]) and r["FCF_NI"] < 0.5 and pd.notna(r["NetIncome_M"]) and r["NetIncome_M"] > 0:
            flags.append(f"FCF < 50% of net income (FCF/NI {r['FCF_NI']:.2f}x — capex / accrual risk)")
        if pd.notna(r["FCF_Margin"]) and r["FCF_Margin"] < 0:
            flags.append(f"Negative free cash flow margin ({r['FCF_Margin']*100:.1f}%)")
        if pd.notna(r["NetIncome_M"]) and r["NetIncome_M"] <= 0:
            flags.append("Loss-making (TTM net income <= 0)")
        if pd.notna(r["NetCash_MC_pct"]) and r["NetCash_MC_pct"] < -50:
            flags.append(f"Net debt exceeds 50% of market cap ({r['NetCash_MC_pct']:.1f}%)")
        if pd.notna(r["Upside_Pct"]) and r["Upside_Pct"] < -5:
            flags.append(f"Trades above analyst mean target ({r['Upside_Pct']:.1f}% upside)")
        if pd.isna(r["OCF_M"]) or pd.isna(r["FCF_M"]):
            flags.append("Cash-flow field missing in source (N/A)")
        if pd.isna(r["DebtToEquity"]):
            flags.append("Debt/Equity missing in source (N/A)")
        if pd.isna(r["RevenueGrowth"]):
            flags.append("Revenue growth missing in source (N/A)")
        return "; ".join(flags) if flags else "None"

    df["RedFlags"] = df.apply(red_flags, axis=1)

    # Peer comparison: percentile within the 101-member universe (higher = better)
    df["Pctl_OCF_NI"] = _pctl(df["OCF_NI"])
    df["Pctl_FCF_Margin"] = _pctl(df["FCF_Margin"])
    df["Pctl_Rule40"] = _pctl(df["Rule_of_40"])
    df["Pctl_ROE"] = _pctl(df["ReturnOnEquity"])
    df["Pctl_RevGrowth"] = _pctl(df["RevenueGrowth"])
    return df


# ---------- formatting helpers (never print raw nan%) ----------
def is_na(v) -> bool:
    try:
        return v is None or pd.isna(v)
    except Exception:
        return False


def pct(v, digits=1, sign=False):
    if is_na(v):
        return "N/A"
    return f"{v * 100:+,.{digits}f}%" if sign else f"{v * 100:,.{digits}f}%"


def pct_pts(v, digits=1, sign=False):
    if is_na(v):
        return "N/A"
    return f"{v:+,.{digits}f}%" if sign else f"{v:,.{digits}f}%"


def num(v, digits=2, suffix=""):
    return f"{v:,.{digits}f}{suffix}" if not is_na(v) else "N/A"


def usd_b(millions, digits=1):
    """Format a USD amount in billions (kept for compatibility)."""
    return f"${millions/1000:,.{digits}f}B" if not is_na(millions) else "N/A"


def money_b(millions, currency, digits=1):
    """Format an absolute amount using its ISO currency code (never mixes currencies)."""
    ccy = str(currency) if currency is not None and not is_na(currency) else "N/A"
    return f"{ccy} {millions/1000:,.{digits}f}B" if not is_na(millions) and ccy != "N/A" else "N/A"


def money_unit(value, currency, digits=2):
    ccy = str(currency) if currency is not None and not is_na(currency) else "N/A"
    return f"{ccy} {value:,.{digits}f}" if not is_na(value) and ccy != "N/A" else "N/A"


def pctl_text(v):
    return f"{v:.0f}th" if not is_na(v) else "N/A"


def tear_sheet(r, as_of: str | None) -> str:
    label = r["Quality_Label"]
    verdict_map = {
        "Green": "**Green — cash-backed earnings.** Operating cash flow covers net income (OCF/NI ≥ 1.0x) and FCF margin ≥ 10%.",
        "Yellow": f"**Yellow — acceptable cash conversion** (OCF/NI {num(r['OCF_NI'], 2, 'x')}). Watch capex, working capital and FCF conversion.",
        "Red": f"**Red — weak cash conversion** (OCF/NI {num(r['OCF_NI'], 2, 'x')} < 0.8x). Reported earnings are not fully backed by operating cash.",
        "Loss-making": "**N/A (Loss-making)** — TTM net income is negative, so cash-conversion ratios are not meaningful. Speculative.",
        "N/A": "**N/A** — insufficient cash-flow data in source to conclude on earnings quality.",
    }
    verdict = verdict_map.get(label, "**N/A**")

    if r["RedFlags"] == "None":
        flags_md = "- [x] No diagnostic red flags triggered from the available TTM data."
    else:
        flags_md = "\n".join(f"- [ ] {f.strip()}" for f in r["RedFlags"].split(";"))

    missing = []
    for field, name in [("operatingCashflow", "Operating cash flow"),
                        ("freeCashflow", "Free cash flow"),
                        ("debtToEquity", "Debt/Equity"),
                        ("grossMargins", "Gross margin")]:
        if is_na(r.get(field)):
            missing.append(name)
    missing.extend([
        "Historical quarterly trend (4–8 quarters: revenue, margins, OCF, working capital)",
        "Accounts receivable / inventory / DSO / DIO / DPO detail",
        "Management guidance & earnings-call transcript",
        "Segment-level revenue and one-off / non-GAAP reconciliation",
    ])
    missing_md = "\n".join(f"- [ ] {m}" for m in missing)

    price_ccy = str(r.get("Currency")) if not is_na(r.get("Currency")) else "N/A"
    fin_ccy = str(r.get("Financial_Currency") or r.get("FinancialCurrency")) if not is_na(r.get("Financial_Currency") or r.get("FinancialCurrency")) else "N/A"
    if fin_ccy == "N/A":
        currency_note = "\n> ⚠️ **Currency note:** financial-statement currency is unavailable in source; cross-currency ratios are set to **N/A**.\n"
    elif fin_ccy != price_ccy:
        currency_note = (f"\n> ⚠️ **Currency note:** price/market cap are in **{price_ccy}**, while financial statements "
                         f"are reported in **{fin_ccy}**. Absolute statement amounts are shown in {fin_ccy}; cross-currency "
                         f"ratios (Net cash / market cap, EV/EBITDA) are set to **N/A** — no FX conversion is applied.\n")
    else:
        currency_note = ""

    analyst_n = "N/A" if is_na(r.get("NumberOfAnalystOpinions")) else f"{int(r['NumberOfAnalystOpinions'])} analysts"
    target_text = "N/A" if is_na(r.get("TargetMeanPrice")) else f"{price_ccy} {num(r['TargetMeanPrice'], 2)}"
    mcap_text = money_b(r["MarketCap_B"] * 1000.0, price_ccy) if not is_na(r.get("MarketCap_B")) else "N/A"
    price_text = money_unit(r.get("Close"), price_ccy)
    cash_text = money_b(r["totalCash"] / 1e6, fin_ccy) if not is_na(r.get("totalCash")) else "N/A"
    debt_text = money_b(r["totalDebt"] / 1e6, fin_ccy) if not is_na(r.get("totalDebt")) else "N/A"
    ev_ebitda = ("N/A" if (fin_ccy != "USD" or is_na(r.get("enterpriseToEbitda")))
                 else f"{num(r['enterpriseToEbitda'], 1, 'x')}")

    if fin_ccy != "USD":
        bs_interp = "cross-currency net cash ratio not computed — see absolute cash and debt"
    elif is_na(r.get("NetCash_MC_pct")):
        bs_interp = "insufficient data"
    elif r["NetCash_MC_pct"] > 10:
        bs_interp = "fortress balance sheet"
    elif r["NetCash_MC_pct"] > -50:
        bs_interp = "neutral / moderately levered — monitor refinancing"
    else:
        bs_interp = "levered balance sheet"

    data_as_of = as_of or "N/A"

    return f"""# {r['Ticker']} — {r['Company']} · Equity Check Tearsheet

> **Quant Rank #{int(r['Rank'])}** · Sector: {r['Sector']} · Quant Score: **{num(r['Quant_Score'], 1)}** (`{r['Signal']}`) · Quality Label: `{label}`
> Data as of **{data_as_of}** · Source: Yahoo Finance TTM fundamentals via `yfinance` · Price currency: **{price_ccy}** · Financial statements: **{fin_ccy}** · *Not investment advice.*
{currency_note}
## 1. Verdict & Quality of Earnings
{verdict}

**Label rules:** Green = OCF/NI ≥ 1.0x & FCF margin ≥ 10% · Yellow = OCF/NI ≥ 0.8x · Red = OCF/NI < 0.8x · Loss-making = TTM net income ≤ 0 · N/A = missing data.

## 2. Metric Table
| Metric | Period | Value | Reference / Delta | Source | Status |
|:---|:---|:---|---:|:---|:---|
| Market Cap | TTM | {mcap_text} | Price {price_text} | Yahoo Finance | Fact |
| Revenue | TTM | {money_b(r['Revenue_M'], fin_ccy)} | Rev growth {pct(r['RevenueGrowth'], sign=True)} YoY · {pctl_text(r['Pctl_RevGrowth'])} pctl | Yahoo Finance | Fact |
| Net Income | TTM | {money_b(r['NetIncome_M'], fin_ccy)} | Net margin {pct(r['Net_Margin'])} | Yahoo Finance | Fact |
| Operating Cash Flow | TTM | {money_b(r['OCF_M'], fin_ccy)} | OCF/NI {num(r['OCF_NI'], 2, 'x')} · {pctl_text(r['Pctl_OCF_NI'])} pctl | Yahoo Finance | Fact |
| Free Cash Flow | TTM | {money_b(r['FCF_M'], fin_ccy)} | FCF margin {pct(r['FCF_Margin'])} · {pctl_text(r['Pctl_FCF_Margin'])} pctl | Yahoo Finance | Fact |
| Gross Margin | TTM | {pct(r['Gross_Margin'])} | — | Yahoo Finance | Fact |
| Return on Equity | TTM | {pct(r['ReturnOnEquity'])} | ROA {pct(r.get('ReturnOnAssets'))} · {pctl_text(r['Pctl_ROE'])} pctl | Yahoo Finance | Fact |
| Rule of 40 | TTM | {num(r['Rule_of_40'], 1)} | Rev growth + net margin (%) · {pctl_text(r['Pctl_Rule40'])} pctl | Derived | Fact (calc) |
| Net Cash / Market Cap | TTM | {pct_pts(r['NetCash_MC_pct'])} | Cash {cash_text} vs Debt {debt_text} | Derived | Fact (calc) |
| Current Ratio | TTM | {num(r['CurrentRatio'], 2, 'x')} | Quick {num(r.get('QuickRatio'), 2, 'x')} | Yahoo Finance | Fact |
| Debt / Equity | TTM | {num(r['DebtToEquity'], 1)} | — | Yahoo Finance | Fact |
| Forward P/E | FY est. | {num(r.get('ForwardPE'), 1, 'x')} | EV/EBITDA {ev_ebitda} | Yahoo Finance | Fact |
| Analyst Mean Target | 12m | {target_text} | Upside {pct_pts(r['Upside_Pct'], sign=True)} ({analyst_n}) | Yahoo Finance | Fact |

## 3. Three Things That Stand Out
1. **Growth engine:** revenue {pct(r['RevenueGrowth'], sign=True)} YoY with {pct(r['Gross_Margin'])} gross margin and Rule-of-40 of {num(r['Rule_of_40'], 1)} — *interpretation: growth is {'profitable' if not is_na(r['Rule_of_40']) and r['Rule_of_40'] >= 40 else 'below the 40% benchmark; monitor profitability'}.*
2. **Cash conversion:** OCF/NI {num(r['OCF_NI'], 2, 'x')} and FCF/NI {num(r['FCF_NI'], 2, 'x')} (FCF margin {pct(r['FCF_Margin'])}) — *interpretation: {'earnings are cash-backed' if label == 'Green' else ('acceptable but watch capex/working capital' if label == 'Yellow' else 'cash backing is weak or not meaningful — verify capex and working-capital swings')}.*
3. **Balance sheet:** net cash {pct_pts(r['NetCash_MC_pct'])} of market cap, current ratio {num(r['CurrentRatio'], 2, 'x')}, cash {cash_text} vs debt {debt_text} — *interpretation: {bs_interp}.*

**Peer comparison (percentile within Nasdaq-100, N=101, higher = better)**
| Metric | Value | Percentile | Source / Status |
|:---|---:|---:|:---|
| OCF/NI (cash conversion) | {num(r['OCF_NI'], 2, 'x')} | {pctl_text(r['Pctl_OCF_NI'])} | Derived · Fact (calc) |
| FCF margin | {pct(r['FCF_Margin'])} | {pctl_text(r['Pctl_FCF_Margin'])} | Derived · Fact (calc) |
| Rule of 40 | {num(r['Rule_of_40'], 1)} | {pctl_text(r['Pctl_Rule40'])} | Derived · Fact (calc) |
| Return on Equity | {pct(r['ReturnOnEquity'])} | {pctl_text(r['Pctl_ROE'])} | Yahoo Finance · Fact |
| Revenue growth YoY | {pct(r['RevenueGrowth'], sign=True)} | {pctl_text(r['Pctl_RevGrowth'])} | Yahoo Finance · Fact |

## 4. Red Flags & Missing Data
**Diagnostic flags (TTM snapshot)**
{flags_md}

**Data not yet available in this dataset (checklist)**
{missing_md}

## 5. Invalidation Triggers (monitor quarterly)
- OCF/NI falls below **0.8x** for two consecutive quarters.
- FCF margin turns negative or capex exceeds operating cash flow.
- Revenue growth decelerates below **10% YoY** or turns negative.
- Analyst mean target falls below current price (upside < 0%).
- Net debt / market cap rises above **50%** or current ratio drops below **1.0x**.

---
*Generated by `scripts/equity_check.py` from Yahoo Finance TTM fundamentals (as of {data_as_of}). Facts are reported figures or direct calculations; interpretations are analytical judgments, not investment advice. Verify against primary filings (10-K/10-Q) before acting.*
"""


def main():
    df, as_of = load_merged()
    df = derive(df)

    cols = [
        "Ticker", "Company", "Sector", "Currency", "Financial_Currency", "MarketCap_B",
        "Revenue_M", "NetIncome_M", "OCF_M", "FCF_M", "OCF_NI", "FCF_NI", "FCF_Margin",
        "Gross_Margin", "Net_Margin", "NetCash_MC_pct", "CurrentRatio", "DebtToEquity",
        "Rule_of_40", "Quality_Label", "RedFlags", "Pctl_OCF_NI", "Pctl_FCF_Margin",
        "Pctl_Rule40", "Pctl_ROE", "Pctl_RevGrowth",
    ]
    df["Data_As_Of"] = as_of
    quality = df[[c for c in cols + ["Data_As_Of"] if c in df.columns]].sort_values("Ticker")
    quality.to_csv(DATA / "quality_scores.csv", index=False, float_format="%.4f", encoding="utf-8")
    print("Quality label distribution:", quality["Quality_Label"].value_counts().to_dict())

    # ---- Tearsheets for Top 10 Quant Score picks ----
    DOCS.mkdir(parents=True, exist_ok=True)
    for old in DOCS.glob("*.md"):
        old.unlink()
    top10 = df.sort_values("Quant_Score", ascending=False, na_position="last").head(10)
    index_rows = []
    for _, r in top10.iterrows():
        (DOCS / f"{r['Ticker']}.md").write_text(tear_sheet(r, as_of), encoding="utf-8")
        index_rows.append(
            f"| {int(r['Rank'])} | [{r['Ticker']}]({r['Ticker']}.md) | {r['Company']} | {r['Sector']} | "
            f"{num(r['Quant_Score'], 1)} | `{r['Signal']}` | `{r['Quality_Label']}` | "
            f"{num(r['OCF_NI'], 2, 'x')} | {pct(r['FCF_Margin'])} | {num(r['Rule_of_40'], 1)} |"
        )

    index = f"""# Equity Check Tearsheets — Top 10 Quantitative Picks

Fundamentals-first quality-of-earnings diagnostics following the **Equity-Check** framework:
Facts (reported TTM figures, data as of **{as_of or 'N/A'}**) are separated from interpretation,
each metric cites its source and peer percentile, missing data is marked `N/A`, and every
tearsheet ends with measurable invalidation triggers.

| Rank | Ticker | Company | Sector | Quant Score | Signal | Quality | OCF/NI | FCF Margin | Rule of 40 |
|---:|:---|:---|:---|---:|:---|:---|---:|---:|---:|
""" + "\n".join(index_rows) + f"""

> **Label rules:** Green = OCF/NI ≥ 1.0x & FCF margin ≥ 10% · Yellow = OCF/NI ≥ 0.8x · Red = OCF/NI < 0.8x · Loss-making = negative TTM net income · N/A = insufficient data.
>
> Data: Yahoo Finance TTM snapshot as of {as_of or 'N/A'}, currency USD. Source: `scripts/equity_check.py`. Not investment advice — verify against primary filings (10-K/10-Q).
"""
    (DOCS / "README.md").write_text(index, encoding="utf-8")
    print(f"Wrote {len(top10)} tearsheets + index to {DOCS}")
    print(f"Data as of: {as_of}")


if __name__ == "__main__":
    main()
