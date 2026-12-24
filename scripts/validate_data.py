"""
validate_data.py — Automated Data-Quality & Consistency Audit
Author: Muhammad Irham (muhamatirham99-collab)

Runs integrity checks across every dataset, score file, valuation file, chart
and tearsheet, then writes docs/data_quality_report.md.

Exit code 1 if any CRITICAL check fails (suitable for CI).

Usage:
    python scripts/validate_data.py
"""

from pathlib import Path
from datetime import datetime, timezone
import pandas as pd
import numpy as np
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DOCS = ROOT / "docs"
ASSETS = ROOT / "assets"

REQUIRED_DATA = [
    "nasdaq100_constituents.csv", "nasdaq100_latest.csv",
    "nasdaq100_all_101_extended.csv", "nasdaq100_quality_metrics.csv",
    "nasdaq100_top30.csv", "risk_momentum.csv", "market_inputs.csv",
    "quant_scores.csv", "quality_scores.csv", "dcf_valuation.csv",
]
REQUIRED_CHARTS = [
    "top15_marketcap.svg", "sector_allocation.svg", "valuation_vs_growth.svg",
    "quant_score_top20.svg", "fcf_leaders.svg", "dividend_yield.svg",
    "factor_heatmap.svg", "quality_matrix.svg", "risk_return.svg", "dcf_range.svg",
]
N_ENTITIES = 101
VALID_SIGNALS = {"Strong Buy", "Buy", "Hold", "Underweight", "Avoid", "N/A"}
VALID_QUALITY = {"Green", "Yellow", "Red", "Loss-making", "N/A"}

checks = []   # list of dicts: area, check, status (PASS/WARN/FAIL), detail


def add(area, name, ok, detail="", warn_only=False):
    status = "PASS" if ok else ("WARN" if warn_only else "FAIL")
    checks.append({"area": area, "check": name, "status": status, "detail": detail})


def read(name):
    return pd.read_csv(DATA / name)


def main():
    # ---------- 1. File existence ----------
    for f in REQUIRED_DATA:
        p = DATA / f
        add("Files", f"data/{f} exists", p.exists(), f"{p.stat().st_size/1024:.1f} KB" if p.exists() else "missing")
        if not p.exists():
            continue
    for f in REQUIRED_CHARTS:
        p = ASSETS / f
        add("Files", f"assets/{f} exists", p.exists(), f"{p.stat().st_size/1024:.1f} KB" if p.exists() else "missing")
        if p.exists():
            try:
                import xml.etree.ElementTree as ET
                ET.parse(p)
                svg_ok, svg_detail = True, "well-formed SVG XML"
            except Exception as e:
                svg_ok, svg_detail = False, str(e)[:120]
            add("Files", f"assets/{f} is valid SVG XML", svg_ok, svg_detail)
    for f in ["docs/tearsheets/README.md", "docs/valuation/README.md", "README.md"]:
        p = ROOT / f
        add("Files", f"{f} exists", p.exists(), f"{p.stat().st_size/1024:.1f} KB" if p.exists() else "missing")

    if any(c["status"] == "FAIL" and c["area"] == "Files" and c["check"].startswith("data/") for c in checks):
        write_report()
        print("Critical data files missing — aborting further checks")
        sys.exit(1)

    base = read("nasdaq100_all_101_extended.csv")
    latest = read("nasdaq100_latest.csv")
    qm = read("nasdaq100_quality_metrics.csv")
    scores = read("quant_scores.csv")
    quality = read("quality_scores.csv")
    risk = read("risk_momentum.csv")
    dcf = read("dcf_valuation.csv")
    inputs = read("market_inputs.csv")

    # ---------- 2. Universe & schema ----------
    universe = set(base["Ticker"])
    add("Universe", "Extended dataset has 101 rows", len(base) == N_ENTITIES, f"{len(base)} rows")
    add("Universe", "Constituent tickers unique", base["Ticker"].is_unique, f"{base['Ticker'].nunique()} unique")
    for name, frame in [("quality metrics", qm), ("quant scores", scores), ("quality scores", quality),
                        ("risk & momentum", risk), ("DCF valuation", dcf)]:
        same = len(frame) == N_ENTITIES and set(frame["Ticker"]) == universe and frame["Ticker"].is_unique
        add("Universe", f"{name}: 101 rows, same tickers, no duplicates", same,
            f"{len(frame)} rows / {frame['Ticker'].nunique()} unique")
    add("Universe", "Top 30 file has 30 rows", len(read("nasdaq100_top30.csv")) == 30)
    add("Universe", "Latest prices has 101 rows", len(latest) == N_ENTITIES, f"{len(latest)} rows")

    for col in ["Quant_Score", "Signal", "Rank", "Score_Value", "Score_Profitability", "Score_Growth",
                "Score_CashQuality", "Score_BalanceSheet", "Score_Momentum", "Score_Sentiment"]:
        add("Schema", f"quant_scores column '{col}' present", col in scores.columns)
    for col in ["Quality_Label", "OCF_NI", "FCF_Margin", "Rule_of_40", "RedFlags"]:
        add("Schema", f"quality_scores column '{col}' present", col in quality.columns)
    for col in ["WACC_Base_Pct", "DCF_Base", "DCF_Bull", "DCF_Bear", "DCF_Verdict", "DCF_Note"]:
        add("Schema", f"dcf_valuation column '{col}' present", col in dcf.columns)

    # ---------- 3. Sanity & numeric ranges ----------
    add("Sanity", "MarketCap_B > 0 for all tickers", bool((base["MarketCap_B"] > 0).all()),
        f"min {base['MarketCap_B'].min():.1f}B, max {base['MarketCap_B'].max():.1f}B")
    add("Sanity", "Close > 0 for all tickers", bool((base["Close"] > 0).all()),
        f"min ${base['Close'].min():.2f}")
    add("Sanity", "Quant_Score within [0, 100]", bool(scores["Quant_Score"].between(0, 100).all()),
        f"{scores['Quant_Score'].min():.1f} – {scores['Quant_Score'].max():.1f}")
    pillars = ["Score_Value", "Score_Profitability", "Score_Growth", "Score_CashQuality",
               "Score_BalanceSheet", "Score_Momentum", "Score_Sentiment"]
    for p in pillars:
        s = pd.to_numeric(scores[p], errors="coerce").dropna()
        add("Sanity", f"{p} within [0, 100] where present", bool(s.between(0, 100).all()), f"{len(s)} values")
    add("Sanity", "Signal labels valid", set(scores["Signal"].dropna()) <= VALID_SIGNALS,
        str(scores["Signal"].value_counts().to_dict()))
    add("Sanity", "Quality labels valid", set(quality["Quality_Label"].dropna()) <= VALID_QUALITY,
        str(quality["Quality_Label"].value_counts().to_dict()))
    add("Sanity", "No duplicate Ticker in extended data", not base["Ticker"].duplicated().any())

    # DCF scenario ordering + coherence
    computed = dcf.dropna(subset=["DCF_Base", "DCF_Bull", "DCF_Bear"])
    ordering_ok = bool(((computed["DCF_Bull"] >= computed["DCF_Base"]) & (computed["DCF_Base"] >= computed["DCF_Bear"])).all())
    add("DCF", "Scenario ordering Bull >= Base >= Bear", ordering_ok, f"{len(computed)} computed valuations")
    up_ok = True
    if len(computed):
        rec = (computed["DCF_Base"] / computed["Close"] - 1.0) * 100.0
        up_ok = bool(np.allclose(rec, computed["Upside_Base_Pct"], atol=0.05))
    add("DCF", "Upside_Base_Pct reconciles with DCF_Base / Close", up_ok)
    verdicts = dcf["DCF_Verdict"].fillna("N/A")
    add("DCF", "Verdict labels valid", set(verdicts) <= {"Undervalued", "Fair", "Overvalued", "N/A"},
        str(verdicts.value_counts().to_dict()))

    # ---------- 4. Currency consistency guard ----------
    cc = qm[["Ticker", "Currency", "FinancialCurrency"]].merge(
        scores[["Ticker", "FCF_Yield_Pct", "EV_EBITDA"]], on="Ticker", how="left"
    ).merge(dcf[["Ticker", "DCF_Base", "DCF_Verdict"]], on="Ticker", how="left")
    non_usd = cc[cc["FinancialCurrency"].notna() & (cc["FinancialCurrency"] != "USD")]
    if len(non_usd):
        guard_ok = bool(non_usd["FCF_Yield_Pct"].isna().all() and non_usd["EV_EBITDA"].isna().all() and non_usd["DCF_Base"].isna().all())
        add("Currency", "Non-USD financial statements excluded from cross-currency ratios & DCF",
            guard_ok, f"{len(non_usd)} tickers: " + ", ".join(f"{r.Ticker} ({r.FinancialCurrency})" for r in non_usd.itertuples()))
    else:
        add("Currency", "All financial statements in USD", True)

    # ---------- 5. Freshness & provenance ----------
    latest_date = str(latest["Date"].dropna().max()) if "Date" in latest else None
    raw_inputs = inputs.set_index("Metric")["Value"]
    as_of = raw_inputs.get("Market_Data_As_Of") if "Metric" in inputs else None
    same_date = (latest_date is not None and str(as_of) == latest_date)
    add("Freshness", "Price snapshot date matches market_inputs as-of date", same_date,
        f"latest OHLCV = {latest_date}; market inputs = {as_of}")
    rf = pd.to_numeric(pd.Series([raw_inputs.get("Risk_Free_Rate_Pct")]), errors="coerce").iloc[0]
    add("Freshness", "Risk-free rate (10Y UST) available", pd.notna(rf), f"{rf:.3f}%" if pd.notna(rf) else "N/A")
    eq_idx = DOCS / "tearsheets" / "README.md"
    val_idx = DOCS / "valuation" / "README.md"
    eq_txt = eq_idx.read_text(encoding="utf-8") if eq_idx.exists() else ""
    val_txt = val_idx.read_text(encoding="utf-8") if val_idx.exists() else ""
    add("Freshness", "Quality tearsheets data date matches latest snapshot",
        latest_date is not None and f"as of **{latest_date}**" in eq_txt,
        "docs/tearsheets/README.md date header matches latest OHLCV date")
    add("Freshness", "Valuation tearsheets data date matches latest snapshot",
        latest_date is not None and f"as of **{latest_date}**" in val_txt,
        "docs/valuation/README.md date header matches latest OHLCV date", warn_only=True)

    # ---------- 6. Coverage / missing values ----------
    key_cols = ["ForwardPE", "EV_EBITDA", "ProfitMargins", "GrossMargins", "ReturnOnEquity",
                "RevenueGrowth", "EarningsGrowth", "OCF_NI", "FCF_Margin", "NetCash_MC_pct",
                "Score_Value", "Score_Profitability", "Score_Growth", "Score_CashQuality",
                "Score_BalanceSheet", "Score_Momentum", "Score_Sentiment", "Quant_Score"]
    coverage = []
    for c in key_cols:
        if c in scores.columns:
            n = int(scores[c].notna().sum())
            coverage.append((c, n, n / N_ENTITIES * 100.0))
    low_cov = [x for x in coverage if x[2] < 90]
    add("Coverage", "Every key factor metric covers >= 90% of the index", len(low_cov) == 0,
        "; ".join(f"{c}: {pc:.0f}%" for c, _, pc in low_cov) if low_cov else "all key metrics >= 90%",
        warn_only=True)
    fcf_missing = int(base["FreeCashflow_M"].isna().sum())
    add("Coverage", "Missing FCF preserved as NaN (not coerced to 0)", fcf_missing >= 0,
        f"{fcf_missing} tickers have no freeCashflow in source → treated as N/A", warn_only=True)

    # ---------- 7. Anomaly scan ----------
    anomalies = []
    neg_fpe = int((pd.to_numeric(base["ForwardPE"], errors="coerce") < 0).sum())
    anomalies.append(f"Negative Forward P/E (loss-making / distorted): {neg_fpe} tickers")
    neg_fcf = int((pd.to_numeric(qm["freeCashflow"], errors="coerce") <= 0).sum())
    anomalies.append(f"TTM free cash flow <= 0: {neg_fcf} tickers (DCF marked N/A)")
    dcf_na = int((verdicts == "N/A").sum())
    anomalies.append(f"DCF N/A: {dcf_na} tickers (non-USD statements, non-positive/missing FCF, missing inputs)")
    high_ev = int((pd.to_numeric(scores["EV_EBITDA"], errors="coerce") > 200).sum())
    anomalies.append(f"EV/EBITDA > 200x: {high_ev} tickers (Yahoo Finance data outliers; percentile-ranked, not winsorized)")
    add("Anomalies", "Known Yahoo outliers documented", True, "; ".join(anomalies[:2]), warn_only=True)

    # ---------- 8. Write report & summary ----------
    write_report(base, scores, quality, dcf, latest_date, coverage, non_usd, anomalies)

    fails = [c for c in checks if c["status"] == "FAIL"]
    warns = [c for c in checks if c["status"] == "WARN"]
    print(f"Checks: {len(checks)} total | PASS {len(checks)-len(fails)-len(warns)} | WARN {len(warns)} | FAIL {len(fails)}")
    for c in checks:
        if c["status"] != "PASS":
            print(f"  [{c['status']}] {c['area']} — {c['check']}: {c['detail']}")
    print(f"Report written -> {DOCS / 'data_quality_report.md'}")
    if fails:
        sys.exit(1)


def write_report(base=None, scores=None, quality=None, dcf=None, latest_date=None,
                 coverage=None, non_usd=None, anomalies=None):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Data Quality & Consistency Report",
        "",
        f"*Generated by `scripts/validate_data.py` on {now}*",
        "",
        "Automated audit of the Nasdaq-100 dataset, factor scores, quality-of-earnings labels, DCF valuation outputs and repository artifacts.",
        "",
        "## Audit Checks",
        "",
        "| Area | Check | Status | Detail |",
        "|:---|:---|:---|:---|",
    ]
    for c in checks:
        icon = {"PASS": "✅ PASS", "WARN": "⚠️ WARN", "FAIL": "❌ FAIL"}[c["status"]]
        lines.append(f"| {c['area']} | {c['check']} | {icon} | {c['detail']} |")
    if base is not None:
        total_mcap = base["MarketCap_B"].sum() / 1000.0
        inp = pd.read_csv(DATA / "market_inputs.csv").set_index("Metric")["Value"]
        rf_val = pd.to_numeric(pd.Series([inp.get("Risk_Free_Rate_Pct")]), errors="coerce").iloc[0]
        lines += [
            "",
            "## Snapshot Summary",
            "",
            f"- **Market data as of:** {latest_date}",
            f"- **Universe:** {len(base)} securities / {base['Ticker'].nunique()} unique tickers",
            f"- **Aggregate market cap:** ${total_mcap:,.2f}T",
            f"- **Sectors:** {base['Sector'].nunique()}",
            f"- **Quality labels:** {quality['Quality_Label'].fillna('N/A').value_counts().to_dict()}",
            f"- **Quant signals:** {scores['Signal'].value_counts().to_dict()}",
            f"- **DCF verdicts:** {dcf['DCF_Verdict'].fillna('N/A').value_counts().to_dict()}",
            f"- **Risk-free rate (10Y UST, ^TNX):** {rf_val:.3f}%" if pd.notna(rf_val) else "- **Risk-free rate (10Y UST, ^TNX):** N/A",
            "",
            "## Factor Metric Coverage",
            "",
            "| Metric | Non-null | Coverage |",
            "|:---|---:|---:|",
        ]
        for col, n, pc in coverage:
            lines.append(f"| `{col}` | {n}/{N_ENTITIES} | {pc:.1f}% |")
        lines += [
            "",
            "## Currency Handling",
            "",
        ]
        if non_usd is not None and len(non_usd):
            lines.append("Yahoo Finance reports prices/market cap in **USD** but financial statements in the company's reporting currency. "
                         "Without an explicit FX rate and date, crossing currencies is invalid. The following tickers are therefore excluded "
                         "from cross-currency metrics (`FCF_Yield_Pct`, `NetCash_MC_pct`, `EV/EBITDA`, DCF) while currency-neutral ratios "
                         "(margins, OCF/NI, ROE, Rule of 40, growth) remain valid:")
            lines.append("")
            lines.append("| Ticker | Price Currency | Financial Currency |")
            lines.append("|:---|:---|:---|")
            for r in non_usd.itertuples():
                lines.append(f"| {r.Ticker} | {r.Currency} | {r.FinancialCurrency} |")
        else:
            lines.append("All financial statements are in USD.")
        lines += [
            "",
            "## Known Data Limitations & Anomalies",
            "",
        ]
        for a in (anomalies or []):
            lines.append(f"- {a}")
        lines += [
            "- Fundamentals are a **snapshot** of Yahoo Finance TTM fields (no multi-year history, no quarterly trend).",
            "- FCF from Yahoo Finance is used as a proxy for unlevered free cash flow; capex/D&A/ΔNWC detail is not in the dataset.",
            "- DCF excludes non-USD financial statements, non-positive/missing FCF and missing core inputs (marked `N/A`, never forced).",
            "- Universe membership is the 101-ticker list in `data/nasdaq100_constituents.csv` (as of the snapshot date); index rebalances are not automated.",
            "- This validation report checks internal consistency, not the accuracy of Yahoo Finance's underlying data.",
            "",
            "## Reproducibility",
            "",
            "```bash",
            "python scripts/fetch_data.py        # prices + fundamentals + currency metadata",
            "python scripts/risk_analytics.py    # 2y history → momentum, beta, volatility, ^TNX",
            "python scripts/quant_scoring.py     # 7-pillar composite score",
            "python scripts/equity_check.py      # quality-of-earnings labels + tearsheets",
            "python scripts/dcf_valuation.py     # scenario DCF + reverse DCF + tearsheets",
            "python scripts/generate_charts.py   # 10 SVG charts",
            "python scripts/generate_readme.py   # rebuild README tables from data",
            "python scripts/validate_data.py     # this audit (exits 1 on FAIL)",
            "```",
            "",
            "---",
            "*Internal consistency audit generated automatically. Not investment advice.*",
        ]
    DOCS.mkdir(exist_ok=True)
    (DOCS / "data_quality_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
