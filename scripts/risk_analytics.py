"""
risk_analytics.py — Price-History Risk, Momentum & Market Inputs
Author: Muhammad Irham (muhamatirham99-collab)

Pulls 2 years of adjusted daily prices for all 101 Nasdaq-100 constituents plus
QQQ (benchmark) and the 10-year US Treasury yield (^TNX). Computes:

    - Return_1M_Pct, Return_3M_Pct, Return_6M_Pct, Return_1Y_Pct
    - Momentum_12_1_Pct  (12-month return skipping the most recent month)
    - Volatility_1Y_Pct  (annualized, sqrt(252))
    - Max_Drawdown_1Y_Pct
    - Beta_QQQ, Corr_QQQ (1-year daily returns vs QQQ)
    - Sharpe_1Y          ((Return_1Y − Rf) / Volatility, Rf = ^TNX yield)

Outputs:
    data/risk_momentum.csv   — per-ticker momentum & risk metrics
    data/market_inputs.csv   — risk-free rate (^TNX) + QQQ 1Y return, with dates

Note: returns are price returns (auto-adjusted close) and exclude dividends.
Missing history for recent listings is preserved as NaN, never zero-filled.
"""

from pathlib import Path
import math
import numpy as np
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BENCHMARK = "QQQ"
TRADING_DAYS = 252


def fetch_close_panel(tickers: list[str]) -> pd.DataFrame:
    """Download 2y adjusted daily closes; return DataFrame indexed by date."""
    data = yf.download(
        tickers=tickers, period="2y", interval="1d", auto_adjust=True,
        group_by="ticker", threads=True, progress=False,
    )
    closes = {}
    if isinstance(data.columns, pd.MultiIndex):
        level0 = data.columns.get_level_values(0)
        for t in tickers:
            if t in level0:
                try:
                    s = data[t]["Close"].dropna()
                except Exception:
                    continue
                if len(s) > 30:
                    closes[t] = s
    elif "Close" in data.columns:
        s = data["Close"].dropna()
        if len(s) > 30:
            closes[tickers[0]] = s
    if not closes:
        return pd.DataFrame()
    panel = pd.DataFrame(closes).sort_index()
    return panel


def fetch_risk_free_rate():
    """Latest 10Y US Treasury yield (percent) from ^TNX."""
    try:
        hist = yf.Ticker("^TNX").history(period="10d")
        hist = hist.dropna(subset=["Close"])
        if hist.empty:
            return None, None
        return float(hist["Close"].iloc[-1]), hist.index[-1].strftime("%Y-%m-%d")
    except Exception:
        return None, None


def _return_over(s: pd.Series, days: int):
    if len(s) <= days:
        return None
    return (s.iloc[-1] / s.iloc[-days - 1] - 1.0) * 100.0


def compute_ticker_metrics(ticker: str, close: pd.Series, bench: pd.Series, rf_pct):
    s = close.dropna()
    row = {"Ticker": ticker}
    if len(s) < 30:
        return row | {"History_Days": len(s)}

    last252 = s.iloc[-TRADING_DAYS:] if len(s) > TRADING_DAYS else s
    row["History_Days"] = int(len(s))
    row["Return_1M_Pct"] = _return_over(s, 21)
    row["Return_3M_Pct"] = _return_over(s, 63)
    row["Return_6M_Pct"] = _return_over(s, 126)
    row["Return_1Y_Pct"] = _return_over(s, TRADING_DAYS)

    # 12-1 momentum: price 1 month ago / price 12 months ago − 1
    if len(s) > TRADING_DAYS + 21:
        row["Momentum_12_1_Pct"] = (s.iloc[-22] / s.iloc[-TRADING_DAYS - 1] - 1.0) * 100.0
    else:
        row["Momentum_12_1_Pct"] = None

    daily = last252.pct_change().dropna()
    vol = float(daily.std(ddof=1) * math.sqrt(TRADING_DAYS) * 100.0) if len(daily) > 20 else None
    row["Volatility_1Y_Pct"] = vol

    drawdown = (last252 / last252.cummax() - 1.0)
    row["Max_Drawdown_1Y_Pct"] = float(drawdown.min() * 100.0) if len(drawdown) else None

    # Beta / correlation vs QQQ on aligned daily returns (last 1 year)
    beta = corr = None
    if bench is not None and len(bench) > 30:
        b = bench.dropna()
        joined = pd.concat([s.pct_change(), b.pct_change()], axis=1, join="inner").dropna()
        joined = joined.iloc[-TRADING_DAYS:]
        if len(joined) >= 60 and joined.iloc[:, 1].var(ddof=1) > 0:
            cov = joined.iloc[:, 0].cov(joined.iloc[:, 1])
            var = joined.iloc[:, 1].var(ddof=1)
            beta = float(cov / var)
            corr = float(joined.iloc[:, 0].corr(joined.iloc[:, 1]))
    row["Beta_QQQ"] = beta
    row["Corr_QQQ"] = corr

    if rf_pct is not None and row["Return_1Y_Pct"] is not None and vol not in (None, 0):
        row["Sharpe_1Y"] = (row["Return_1Y_Pct"] - rf_pct) / vol
    else:
        row["Sharpe_1Y"] = None
    return row


def main():
    constituents = pd.read_csv(DATA / "nasdaq100_constituents.csv")
    tickers = constituents["Ticker"].tolist()
    print(f"[1/3] Downloading 2y price history for {len(tickers)} tickers + {BENCHMARK}...")
    panel = fetch_close_panel(tickers + [BENCHMARK])
    print(f"      -> price panel: {panel.shape[0]} sessions x {panel.shape[1]} tickers "
          f"({panel.index.min().date()} to {panel.index.max().date()})")

    rf_pct, rf_date = fetch_risk_free_rate()
    print(f"[2/3] Risk-free rate (^TNX): {rf_pct if rf_pct is not None else 'N/A'}% as of {rf_date or 'N/A'}")

    bench = panel[BENCHMARK] if BENCHMARK in panel.columns else None
    rows = []
    for t in tickers:
        if t in panel.columns:
            rows.append(compute_ticker_metrics(t, panel[t], bench, rf_pct))
        else:
            rows.append({"Ticker": t, "History_Days": 0})
    risk = pd.DataFrame(rows)
    risk.to_csv(DATA / "risk_momentum.csv", index=False, encoding="utf-8")

    qqq_1y = _return_over(bench.dropna(), TRADING_DAYS) if bench is not None else None
    as_of = panel.index.max().strftime("%Y-%m-%d") if not panel.empty else None
    inputs = pd.DataFrame([
        {"Metric": "Risk_Free_Rate_Pct", "Value": rf_pct, "As_Of": rf_date or as_of,
         "Source": "Yahoo Finance ^TNX (10Y US Treasury Yield)"},
        {"Metric": "QQQ_Return_1Y_Pct", "Value": qqq_1y, "As_Of": as_of,
         "Source": "Yahoo Finance QQQ adjusted close"},
        {"Metric": "Market_Data_As_Of", "Value": as_of, "As_Of": as_of,
         "Source": "Yahoo Finance daily close"},
    ])
    inputs.to_csv(DATA / "market_inputs.csv", index=False, encoding="utf-8")

    print(f"[3/3] Saved risk_momentum.csv ({len(risk)} rows) & market_inputs.csv")
    show = ["Ticker", "Return_1Y_Pct", "Momentum_12_1_Pct", "Volatility_1Y_Pct",
            "Max_Drawdown_1Y_Pct", "Beta_QQQ", "Sharpe_1Y"]
    print(risk[show].sort_values("Momentum_12_1_Pct", ascending=False).head(10).round(2).to_string(index=False))
    print(f"Tickers with 12-1 momentum: {risk['Momentum_12_1_Pct'].notna().sum()}/{len(risk)}")


if __name__ == "__main__":
    main()
