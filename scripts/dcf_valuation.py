"""
dcf_valuation.py — Transparent Scenario DCF & Reverse DCF (USD)
Author: Muhammad Irham (muhamatirham99-collab)

A deliberately simple, fully transparent 5-year free-cash-flow DCF for the
Nasdaq-100 universe, following a fundamentals-first valuation checklist:

    UFCF proxy        = TTM free cash flow (Yahoo Finance), grown by revenue-
                        growth assumptions that fade linearly to terminal growth
    Discount rate     = CAPM cost of equity + after-tax cost of debt (WACC)
    Terminal value    = Gordon growth: FCF_5 * (1 + g) / (WACC - g)
    Equity value      = EV + cash - total debt
    Value per share   = Equity value / shares outstanding

Strict rules:
    - USD only. If price currency or financial-statement currency is not USD,
      the company is marked N/A (no FX conversion without an explicit rate/date).
    - Every input is labelled Fact / Assumption / N/A in tearsheets.
    - FCF <= 0, missing beta, missing shares, or WACC <= g => fair value N/A.
    - No hidden defaults: assumptions are module-level constants and printed.

Key assumptions (explicit, not facts):
    Equity risk premium 4.5% · Credit spread 1.5% · Tax rate 21%
    Terminal growth: Base 2.5% / Bull 3.0% / Bear 1.5%
    Initial growth: Base = clamp(observed revenue growth, 0%, 25%);
                    Bull = Base + 10pp (cap 35%); Bear = Base - 10pp (floor 0%)
    WACC: Bull = Base - 0.5pp; Bear = Base + 0.5pp

Outputs:
    data/dcf_valuation.csv
    docs/valuation/{TICKER}.md  (Top 10 Quant Score picks)
    docs/valuation/README.md    (index)
"""

from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DOCS = ROOT / "docs" / "valuation"

# ---------------- Explicit model assumptions (Assumptions, not facts) ----------------
EQUITY_RISK_PREMIUM = 0.045
CREDIT_SPREAD = 0.015
TAX_RATE = 0.21
EXPLICIT_YEARS = 5
BASE_TERMINAL_GROWTH = 0.025
BULL_TERMINAL_GROWTH = 0.030
BEAR_TERMINAL_GROWTH = 0.015
BASE_GROWTH_CAP = 0.25
GROWTH_BAND = 0.10
BULL_GROWTH_CAP = 0.35
WACC_BULL_ADJ = -0.005
WACC_BEAR_ADJ = 0.005


# ---------------- formatting helpers ----------------
def na(v) -> bool:
    try:
        return v is None or pd.isna(v) or (isinstance(v, float) and not np.isfinite(v))
    except Exception:
        return True


def fnum(v, digits=2, suffix=""):
    return f"{v:,.{digits}f}{suffix}" if not na(v) else "N/A"


def fpct(v, digits=1, sign=False):
    """v is already in percent units (e.g. 12.3 -> 12.3%)."""
    if na(v):
        return "N/A"
    return f"{v:+,.{digits}f}%" if sign else f"{v:,.{digits}f}%"


def fshare(v):
    return f"${v:,.2f}" if not na(v) else "N/A"


def fbig(v, digits=2):
    return f"${v/1e9:,.{digits}f}B" if not na(v) else "N/A"


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def load_inputs():
    base = pd.read_csv(DATA / "nasdaq100_all_101_extended.csv")
    df = base.copy()
    qm_path = DATA / "nasdaq100_quality_metrics.csv"
    if qm_path.exists():
        qm = pd.read_csv(qm_path)
        df = df.merge(qm, on="Ticker", how="left", suffixes=("", "_raw"))
    risk_path = DATA / "risk_momentum.csv"
    if risk_path.exists():
        risk = pd.read_csv(risk_path)
        keep = [c for c in ["Ticker", "Beta_QQQ", "Momentum_12_1_Pct"] if c in risk.columns]
        df = df.merge(risk[keep], on="Ticker", how="left")
    scores = pd.read_csv(DATA / "quant_scores.csv")
    keep = ["Ticker", "Rank", "Quant_Score", "Signal"]
    df = df.merge(scores[keep], on="Ticker", how="left")

    rf = np.nan
    as_of = None
    inputs_path = DATA / "market_inputs.csv"
    if inputs_path.exists():
        mi = pd.read_csv(inputs_path)
        rf_row = mi[mi["Metric"] == "Risk_Free_Rate_Pct"]
        if not rf_row.empty and pd.notna(rf_row["Value"].iloc[0]):
            rf = float(rf_row["Value"].iloc[0]) / 100.0
        d_row = mi[mi["Metric"] == "Market_Data_As_Of"]
        if not d_row.empty and pd.notna(d_row["As_Of"].iloc[0]):
            as_of = str(d_row["As_Of"].iloc[0])
    if as_of is None and (DATA / "nasdaq100_latest.csv").exists():
        latest = pd.read_csv(DATA / "nasdaq100_latest.csv")
        if "Date" in latest and latest["Date"].notna().any():
            as_of = str(latest["Date"].dropna().max())
    return df, rf, as_of


# ---------------- core valuation math ----------------
def project_fcf(fcf0, g0, g_term, wacc, years=EXPLICIT_YEARS):
    """Return (EV, PV_terminal, flows list) or NaNs when inputs invalid."""
    if na(fcf0) or fcf0 <= 0 or na(g0) or na(g_term) or na(wacc) or wacc <= g_term:
        return np.nan, np.nan, []
    fcf = fcf0
    pv_sum = 0.0
    flows = []
    for t in range(1, years + 1):
        g = g0 + (g_term - g0) * (t - 1) / (years - 1)
        fcf = fcf * (1.0 + g)
        pv = fcf / ((1.0 + wacc) ** t)
        pv_sum += pv
        flows.append({"Year": t, "Growth": g, "FCF": fcf, "PV": pv})
    tv = fcf * (1.0 + g_term) / (wacc - g_term)
    pv_tv = tv / ((1.0 + wacc) ** years)
    return pv_sum + pv_tv, pv_tv, flows


def equity_per_share(ev, cash, debt, shares):
    if na(ev) or na(cash) or na(debt) or na(shares) or shares <= 0:
        return np.nan
    return (ev + cash - debt) / shares


def implied_initial_growth(price, fcf0, cash, debt, shares, wacc, g_term):
    """Solve for g0 so DCF value per share == current price (Reverse DCF)."""
    if any(na(x) for x in [price, fcf0, cash, debt, shares, wacc, g_term]) or fcf0 <= 0 or shares <= 0 or wacc <= g_term:
        return np.nan

    def value(g0):
        ev, _, _ = project_fcf(fcf0, g0, g_term, wacc)
        return equity_per_share(ev, cash, debt, shares)

    lo, hi = -0.50, 3.00
    v_lo, v_hi = value(lo), value(hi)
    if na(v_lo) or na(v_hi) or v_lo > price or v_hi < price:
        return np.nan
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if value(mid) < price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def valuate_row(r, rf):
    out = {
        "Ticker": r["Ticker"], "Company": r["Company"], "Sector": r["Sector"],
        "Quant_Rank": r.get("Rank"), "Quant_Score": r.get("Quant_Score"), "Signal": r.get("Signal"),
        "Close": r.get("Close"), "MarketCap_B": r.get("MarketCap_B"),
        "Price_Currency": r.get("Currency"), "Financial_Currency": r.get("FinancialCurrency"),
        "Rf_Pct": rf * 100.0 if not na(rf) else np.nan,
        "ERP_Pct_Assumption": EQUITY_RISK_PREMIUM * 100.0,
        "Tax_Rate_Assumption": TAX_RATE * 100.0,
        "Terminal_Growth_Base_Pct": BASE_TERMINAL_GROWTH * 100.0,
    }

    def n(col):
        v = r.get(col)
        try:
            return float(v) if not pd.isna(v) else np.nan
        except (TypeError, ValueError):
            return np.nan

    def nstr(col):
        v = r.get(col)
        return None if (v is None or (isinstance(v, float) and np.isnan(v))) else str(v)

    fcf0 = n("freeCashflow")
    if na(fcf0) and "FreeCashflow_M" in r:
        fcf0 = n("FreeCashflow_M") * 1e6
    cash, debt = n("totalCash"), n("totalDebt")
    shares = n("sharesOutstanding")
    price, mcap = n("Close"), n("MarketCap_B")
    if na(mcap) and not na(price) and not na(shares):
        mcap = price * shares / 1e9
    nyse = n("RevenueGrowth")

    beta_info, beta_qqq = n("Beta"), n("Beta_QQQ")
    if not na(beta_info):
        beta, beta_src = beta_info, "Yahoo Finance Beta"
    elif not na(beta_qqq):
        beta, beta_src = beta_qqq, "Beta_QQQ (1Y daily vs QQQ, computed)"
    else:
        beta, beta_src = np.nan, "N/A"

    out["FCF_TTM_M"] = fcf0 / 1e6 if not na(fcf0) else np.nan
    out["RevenueGrowth_Pct"] = nyse * 100.0 if not na(nyse) else np.nan
    out["Beta_Used"] = beta
    out["Beta_Source"] = beta_src
    out["Cash_M"] = cash / 1e6 if not na(cash) else np.nan
    out["Debt_M"] = debt / 1e6 if not na(debt) else np.nan
    out["Shares_Outstanding_M"] = shares / 1e6 if not na(shares) else np.nan

    note = ""
    pccy, fccy = nstr("Currency"), nstr("FinancialCurrency")

    # ---- Validity gates ----
    if pccy not in (None, "USD") or fccy not in (None, "USD"):
        note = f"N/A (currency mismatch: price {pccy or 'N/A'} vs financials {fccy or 'N/A'}; no FX conversion applied)"
    elif fccy is None:
        note = "N/A (financial-statement currency not available in source)"
    elif na(rf):
        note = "N/A (risk-free rate unavailable)"
    elif na(fcf0) or fcf0 <= 0:
        note = "N/A (TTM FCF missing or non-positive)"
    elif na(nyse):
        note = "N/A (revenue growth unavailable)"
    elif na(mcap) or mcap <= 0:
        note = "N/A (market cap unavailable)"
    elif na(shares) or shares <= 0:
        note = "N/A (shares outstanding unavailable)"
    elif na(cash) or na(debt):
        note = "N/A (cash/debt unavailable)"
    elif na(beta):
        note = "N/A (beta unavailable)"

    wacc = np.nan
    if not note:
        re = rf + beta * EQUITY_RISK_PREMIUM
        rd = rf + CREDIT_SPREAD
        e_val, d_val = mcap * 1e9, debt
        v = e_val + d_val
        wacc = (e_val / v) * re + (d_val / v) * rd * (1.0 - TAX_RATE)
        if wacc <= BASE_TERMINAL_GROWTH:
            note = f"N/A (WACC {wacc*100:.1f}% <= terminal growth {BASE_TERMINAL_GROWTH*100:.1f}%)"

    if not note:
        g_base = clamp(nyse, 0.0, BASE_GROWTH_CAP)
        g_bull = min(g_base + GROWTH_BAND, BULL_GROWTH_CAP)
        g_bear = max(g_base - GROWTH_BAND, 0.0)
        wacc_bull = max(wacc + WACC_BULL_ADJ, BULL_TERMINAL_GROWTH + 0.005)
        wacc_bear = wacc + WACC_BEAR_ADJ

        scenarios = {
            "Base": (g_base, BASE_TERMINAL_GROWTH, wacc),
            "Bull": (g_bull, BULL_TERMINAL_GROWTH, wacc_bull),
            "Bear": (g_bear, BEAR_TERMINAL_GROWTH, wacc_bear),
        }
        vals = {}
        for name, (g0, gt, w) in scenarios.items():
            ev, pv_tv, flows = project_fcf(fcf0, g0, gt, w)
            eq_ps = equity_per_share(ev, cash, debt, shares)
            vals[name] = {"g0": g0, "g_term": gt, "wacc": w, "ev": ev, "pv_tv": pv_tv,
                          "flows": flows, "value": eq_ps}
            out[f"WACC_{name}_Pct"] = w * 100.0
            out[f"Growth_{name}_Y1_Pct"] = g0 * 100.0
            out[f"DCF_{name}"] = eq_ps
            out[f"Upside_{name}_Pct"] = (eq_ps / price - 1.0) * 100.0 if not na(eq_ps) and price > 0 else np.nan

        out["WACC_Base_Pct"] = wacc * 100.0
        out["DCF_Base"] = vals["Base"]["value"]
        out["DCF_Bull"] = vals["Bull"]["value"]
        out["DCF_Bear"] = vals["Bear"]["value"]
        upside = out.get("Upside_Base_Pct", np.nan)
        if na(upside):
            out["DCF_Verdict"] = "N/A"
        elif upside > 15:
            out["DCF_Verdict"] = "Undervalued"
        elif upside < -15:
            out["DCF_Verdict"] = "Overvalued"
        else:
            out["DCF_Verdict"] = "Fair"
        out["Reverse_DCF_Growth_Pct"] = implied_initial_growth(
            price, fcf0, cash, debt, shares, wacc, BASE_TERMINAL_GROWTH
        ) * 100.0 if not na(price) else np.nan
        out["DCF_Note"] = ""
        out["_detail"] = vals
        out["_assumptions"] = {
            "rf": rf, "erp": EQUITY_RISK_PREMIUM, "spread": CREDIT_SPREAD, "tax": TAX_RATE,
            "beta": beta, "beta_src": beta_src, "wacc": wacc,
            "g_base": g_base, "g_bull": g_bull, "g_bear": g_bear,
            "price": price, "mcap": mcap, "cash": cash, "debt": debt, "shares": shares,
            "fcf0": fcf0, "nyse": nyse,
        }
    else:
        for col in ["WACC_Base_Pct", "WACC_Bull_Pct", "WACC_Bear_Pct",
                    "Growth_Base_Y1_Pct", "Growth_Bull_Y1_Pct", "Growth_Bear_Y1_Pct",
                    "DCF_Base", "DCF_Bull", "DCF_Bear",
                    "Upside_Base_Pct", "Upside_Bull_Pct", "Upside_Bear_Pct",
                    "Reverse_DCF_Growth_Pct"]:
            out[col] = np.nan
        out["DCF_Verdict"] = "N/A"
        out["DCF_Note"] = note
        out["_detail"] = None
        out["_assumptions"] = None
    return out


# ---------------- tearsheet rendering ----------------
def sensitivity_table(a, fcf0, cash, debt, shares):
    if a is None or na(a["wacc"]):
        return "N/A — WACC inputs unavailable.\n"
    base_w = a["wacc"]
    waccs = [base_w - 0.01, base_w - 0.005, base_w, base_w + 0.005, base_w + 0.01]
    gs = [0.015, 0.020, 0.025, 0.030]
    header = "| WACC \\ Terminal g | " + " | ".join(f"{g*100:.1f}%" for g in gs) + " |\n"
    sep = "|:---|---:|---:|---:|---:|\n"
    rows = ""
    for w in waccs:
        cells = []
        for g in gs:
            if w <= g:
                cells.append("N/M")
            else:
                ev, _, _ = project_fcf(fcf0, a["g_base"], g, w)
                ps = equity_per_share(ev, cash, debt, shares)
                cells.append(f"${ps:,.2f}" if not na(ps) else "N/A")
        rows += f"| {w*100:.2f}% | " + " | ".join(cells) + " |\n"
    return header + sep + rows


def render_tearsheet(row, as_of):
    a, vals = row.get("_assumptions"), row.get("_detail")
    header_ccy = f"Price currency: {row.get('Price_Currency') or 'N/A'} · Financial statements: {row.get('Financial_Currency') or 'N/A'}"
    rank = row.get("Quant_Rank")
    rank_txt = f"#{int(rank)}" if not na(rank) else "N/A"
    verdict = row.get("DCF_Verdict", "N/A")
    base_val = row.get("DCF_Base", np.nan)
    upside = row.get("Upside_Base_Pct", np.nan)
    price = row.get("Close", np.nan)

    if a is None:
        summary = f"""**DCF Verdict: `{verdict}`** — {row.get('DCF_Note', 'N/A')}

- Fair value per share (Base / Bull / Bear): **N/A / N/A / N/A**
- Current price: {fshare(price)} · Upside to Base: N/A
"""
        detail_sections = f"""## 2. Inputs & Assumptions
| Component | Value | Status | Source |
|:---|---:|:---|:---|
| Current price | {fshare(price)} | Fact | Yahoo Finance ({as_of or 'N/A'}) |
| Price currency | {row.get('Price_Currency') or 'N/A'} | Fact | Yahoo Finance |
| Financial-statement currency | {row.get('Financial_Currency') or 'N/A'} | Fact | Yahoo Finance |
| TTM Free Cash Flow | N/A for valuation | N/A | Yahoo Finance (TTM) |
| Revenue growth | N/A for valuation | N/A | Yahoo Finance |
| Beta | N/A for valuation | N/A | Yahoo Finance / computed |
| Risk-free rate (10Y UST) | N/A for valuation | N/A | Yahoo Finance ^TNX |
| WACC | N/A | N/A | Derived |

Valuation is **N/A** because a core input is unavailable or currencies do not match.
No target price is forced. See the data-gap checklist below.

## 3. Base-Case Projection (USD)
N/A — DCF not computed.

## 4. Sensitivity Analysis — Fair Value per Share
N/A — DCF not computed.

## 5. Multiple Check (sanity check, not a valuation input)
| Multiple | Value | Status |
|:---|---:|:---|
| Forward P/E | {fnum(row.get('ForwardPE'), 1, 'x')} | Yahoo Finance |
| EV/EBITDA | {fnum(row.get('EV_EBITDA'), 1, 'x')} (N/A if cross-currency) | Yahoo Finance |
| Price / Book | {fnum(row.get('PriceToBook'), 1, 'x')} | Yahoo Finance |
"""
    else:
        detail_flows = vals["Base"]["flows"]
        flows_md = "\n".join(
            f"| {f['Year']} | {f['Growth']*100:.2f}% | ${f['FCF']/1e9:,.2f}B | ${f['PV']/1e9:,.2f}B |"
            for f in detail_flows
        )
        pv_explicit = sum(f["PV"] for f in detail_flows)
        ev = vals["Base"]["ev"]
        eq_val = ev + a["cash"] - a["debt"]
        cash_str = f"${a['cash']/1e9:,.2f}B"
        debt_str = f"${a['debt']/1e9:,.2f}B"
        shares_str = f"{a['shares']/1e6:,.2f}M"

        summary = f"""**DCF Verdict: `{verdict}`** — Base fair value **{fshare(base_val)}** vs. current price **{fshare(price)}** → **{fpct(upside, 1, sign=True)}** (USD, per share).

| Scenario | Initial growth (Y1) | Terminal g | WACC | Fair value / share | Upside vs. price |
|:---|---:|---:|---:|---:|---:|
| Bear | {fpct(vals['Bear']['g0']*100)} | {fpct(vals['Bear']['g_term']*100)} | {fpct(vals['Bear']['wacc']*100, 2)} | {fshare(vals['Bear']['value'])} | {fpct(row.get('Upside_Bear_Pct'), 1, True)} |
| **Base** | {fpct(vals['Base']['g0']*100)} | {fpct(vals['Base']['g_term']*100)} | {fpct(vals['Base']['wacc']*100, 2)} | **{fshare(vals['Base']['value'])}** | **{fpct(row.get('Upside_Base_Pct'), 1, True)}** |
| Bull | {fpct(vals['Bull']['g0']*100)} | {fpct(vals['Bull']['g_term']*100)} | {fpct(vals['Bull']['wacc']*100, 2)} | {fshare(vals['Bull']['value'])} | {fpct(row.get('Upside_Bull_Pct'), 1, True)} |

> **Reverse DCF:** At the Base WACC ({fpct(a['wacc']*100, 2)}) and terminal g ({fpct(BASE_TERMINAL_GROWTH*100)}), the current price implies a **{fpct(row.get('Reverse_DCF_Growth_Pct'), 1)}** initial FCF growth rate (Year 1) fading to {fpct(BASE_TERMINAL_GROWTH*100)} by Year 5.
"""
        detail_sections = f"""## 2. Inputs & Assumptions
| Component | Value | Status | Source |
|:---|---:|:---|:---|
| Current price | {fshare(a['price'])} | Fact | Yahoo Finance ({as_of or 'N/A'}) |
| Market capitalization | ${a['mcap']:,.2f}B | Fact | Yahoo Finance |
| TTM Free Cash Flow (FCF proxy) | {fbig(a['fcf0'])} | Fact | Yahoo Finance (TTM) |
| Revenue growth YoY | {fpct(a['nyse']*100)} | Fact | Yahoo Finance |
| Beta | {a['beta']:.2f} | Fact | {a['beta_src']} |
| Risk-free rate (10Y UST) | {a['rf']*100:.3f}% | Fact | Yahoo Finance ^TNX |
| Equity risk premium | {a['erp']*100:.1f}% | **Assumption** | Model constant |
| Credit spread (pre-tax cost of debt = Rf + spread) | {a['spread']*100:.1f}% | **Assumption** | Model constant |
| Tax rate | {a['tax']*100:.0f}% | **Assumption** | US statutory rate |
| WACC (Base) | {a['wacc']*100:.2f}% | Derived (Fact inputs + Assumptions) | CAPM + after-tax cost of debt |
| Initial FCF growth (Y1, Base) | {fpct(a['g_base']*100)} | **Assumption** | Observed revenue growth, clamped 0–25% |
| Initial FCF growth (Y1, Bull / Bear) | {fpct(a['g_bull']*100)} / {fpct(a['g_bear']*100)} | **Assumption** | Base ±10pp (cap 35%, floor 0%) |
| Terminal growth (Base) | {fpct(BASE_TERMINAL_GROWTH*100)} | **Assumption** | Model constant |
| Cash & equivalents | {cash_str} | Fact | Yahoo Finance (latest balance sheet) |
| Total debt | {debt_str} | Fact | Yahoo Finance (latest balance sheet) |
| Shares outstanding | {shares_str} | Fact | Yahoo Finance |

## 3. Base-Case Projection (USD)
| Year | FCF growth | FCF | PV @ WACC |
|---:|---:|---:|---:|
{flows_md}
| Terminal value (Gordon) | — | — | ${vals['Base']['pv_tv']/1e9:,.2f}B (PV) |

| Bridge (Base) | USD |
|:---|---:|
| PV of explicit FCF (Years 1–5) | ${pv_explicit/1e9:,.2f}B |
| PV of terminal value | ${vals['Base']['pv_tv']/1e9:,.2f}B |
| Enterprise value | ${ev/1e9:,.2f}B |
| + Cash & equivalents | +{cash_str} |
| − Total debt | −{debt_str} |
| **Equity value** | **${eq_val/1e9:,.2f}B** |
| ÷ Shares outstanding | {shares_str} |
| **Fair value per share (Base)** | **{fshare(base_val)}** |

## 4. Sensitivity Analysis — Fair Value per Share (Base growth path)
{sensitivity_table(a, a['fcf0'], a['cash'], a['debt'], a['shares'])}
> `N/M` = not meaningful (WACC ≤ terminal growth). WACC rows = Base WACC ± 0 / 50 / 100 bps.

## 5. Multiple Check (sanity check, not a valuation input)
| Multiple | Value | Status |
|:---|---:|:---|
| Forward P/E | {fnum(row.get('ForwardPE'), 1, 'x')} | Yahoo Finance |
| EV/EBITDA | {fnum(row.get('EV_EBITDA'), 1, 'x')} | Yahoo Finance |
| Price / Book | {fnum(row.get('PriceToBook'), 1, 'x') if 'PriceToBook' in row else 'N/A'} | Yahoo Finance |
| FCF yield (TTM FCF / market cap) | {fpct((a['fcf0']/(a['mcap']*1e9))*100 if not na(a.get('mcap')) and a.get('mcap', 0) > 0 else np.nan)} | Derived |

> Interpretation note: a DCF is an assumption-driven estimate, not a price target. Compare the Base/Bull/Bear range with the current price and the multiples above before drawing conclusions.
"""

    gaps = """- [ ] Historical financial statements (3–5 years) and quarterly trend
- [ ] Detailed capex, D&A, working-capital changes (ΔNWC) for a full UFCF build
- [ ] Interest expense & maturity profile (cost of debt is assumed as Rf + spread)
- [ ] Diluted share count / SBC dilution schedule
- [ ] Management guidance, backlog/KPIs and earnings-call transcript
- [ ] Non-operating assets, minority interests, leases & off-balance-sheet items
- [ ] Segment-level FCF quality (FCF proxy is Yahoo Finance TTM free cash flow)
"""

    return f"""# {row['Ticker']} — {row['Company']} · DCF Valuation Tearsheet

> **Quant Rank {rank_txt}** · Sector: {row['Sector']} · Quant Score: **{fnum(row.get('Quant_Score'), 1)}** (`{row.get('Signal', 'N/A')}`) · DCF Verdict: `{verdict}`
> Data as of **{as_of or 'N/A'}** · {header_ccy} · *Model output, not investment advice.*

## 1. Valuation Summary
{summary}
{detail_sections}
## 6. Data Gaps & Checklist
{gaps}
## 7. Key Caveats
- FCF from Yahoo Finance is used as a proxy for unlevered free cash flow; it is grown directly at the revenue-growth assumption (margin held constant).
- The DCF uses shares outstanding, not diluted shares; SBC dilution is not modelled.
- A single set of transparent model constants (ERP, credit spread, tax rate, terminal growth, growth bands) is applied to every company; company-specific judgement is not embedded.
- For non-USD financial statements or missing core inputs, valuation is intentionally shown as `N/A` instead of forcing a target price.

---
*Generated by `scripts/dcf_valuation.py` from Yahoo Finance data (as of {as_of or 'N/A'}). Facts are reported figures; Assumptions are explicit model inputs; N/A means unavailable or not meaningful. Verify against primary filings (10-K/10-Q) before acting.*
"""


def main():
    df, rf, as_of = load_inputs()
    rows = [valuate_row(r, rf) for _, r in df.iterrows()]
    results = pd.DataFrame([{k: v for k, v in r.items() if not k.startswith("_")} for r in rows])

    out_cols = [
        "Ticker", "Company", "Sector", "Quant_Rank", "Quant_Score", "Signal",
        "Close", "MarketCap_B", "Price_Currency", "Financial_Currency",
        "FCF_TTM_M", "RevenueGrowth_Pct", "Beta_Used", "Beta_Source",
        "Rf_Pct", "ERP_Pct_Assumption", "Tax_Rate_Assumption",
        "WACC_Base_Pct", "WACC_Bull_Pct", "WACC_Bear_Pct",
        "Growth_Base_Y1_Pct", "Growth_Bull_Y1_Pct", "Growth_Bear_Y1_Pct",
        "Terminal_Growth_Base_Pct", "DCF_Bear", "DCF_Base", "DCF_Bull",
        "Upside_Bear_Pct", "Upside_Base_Pct", "Upside_Bull_Pct",
        "Reverse_DCF_Growth_Pct", "DCF_Verdict", "DCF_Note",
    ]
    results["DCF_Verdict"] = results["DCF_Verdict"].fillna("N/A")
    results["DCF_Note"] = results["DCF_Note"].fillna("")
    round_map = {
        "Rf_Pct": 3, "WACC_Base_Pct": 2, "WACC_Bull_Pct": 2, "WACC_Bear_Pct": 2,
        "Growth_Base_Y1_Pct": 2, "Growth_Bull_Y1_Pct": 2, "Growth_Bear_Y1_Pct": 2,
        "DCF_Bear": 2, "DCF_Base": 2, "DCF_Bull": 2,
        "Upside_Bear_Pct": 2, "Upside_Base_Pct": 2, "Upside_Bull_Pct": 2,
        "Reverse_DCF_Growth_Pct": 2, "Beta_Used": 2, "RevenueGrowth_Pct": 2,
        "FCF_TTM_M": 2, "Close": 2, "MarketCap_B": 2,
    }
    results = results.round({k: v for k, v in round_map.items() if k in results.columns})
    results[out_cols].to_csv(DATA / "dcf_valuation.csv", index=False, encoding="utf-8")

    processed = pd.DataFrame(rows)
    print("DCF verdict distribution:", results["DCF_Verdict"].value_counts(dropna=False).to_dict())
    print("DCF N/A count:", (results["DCF_Verdict"] == "N/A").sum())
    top_show = results.sort_values("Quant_Rank").head(10)[
        ["Quant_Rank", "Ticker", "Close", "DCF_Bear", "DCF_Base", "DCF_Bull",
         "Upside_Base_Pct", "DCF_Verdict", "Reverse_DCF_Growth_Pct"]
    ]
    print(top_show.round(2).to_string(index=False))

    # ---- Tearsheets for Top 10 quantitative picks ----
    DOCS.mkdir(parents=True, exist_ok=True)
    for old in DOCS.glob("*.md"):
        old.unlink()
    # Rebuild row dicts containing helper keys for rendering
    top10 = processed.sort_values("Quant_Rank", na_position="last").head(10)
    index_rows = []
    for _, r in top10.iterrows():
        merged = dict(r)
        # attach base multiples for the multiple-check table
        base_row = df[df["Ticker"] == r["Ticker"]].iloc[0]
        for col in ["ForwardPE", "EV_EBITDA", "PriceToBook"]:
            merged[col] = base_row.get(col, np.nan)
            if col == "EV_EBITDA":
                sc = pd.read_csv(DATA / "quant_scores.csv")
                q = sc[sc["Ticker"] == r["Ticker"]]
                if not q.empty:
                    merged[col] = q.iloc[0].get("EV_EBITDA", np.nan)
        (DOCS / f"{r['Ticker']}.md").write_text(render_tearsheet(pd.Series(merged), as_of), encoding="utf-8")
        index_rows.append(
            f"| {int(r['Quant_Rank']) if not na(r['Quant_Rank']) else 'N/A'} | "
            f"[{r['Ticker']}]({r['Ticker']}.md) | {r['Company']} | {r['Sector']} | "
            f"{fshare(r['Close'])} | {fshare(r['DCF_Bear'])} | {fshare(r['DCF_Base'])} | "
            f"{fshare(r['DCF_Bull'])} | {fpct(r['Upside_Base_Pct'], 1, True)} | `{r['DCF_Verdict']}` | "
            f"{fpct(r['Reverse_DCF_Growth_Pct'], 1)} |"
        )

    index = f"""# DCF Valuation Tearsheets — Top 10 Quantitative Picks

Transparent 5-year FCF DCF with Base / Bull / Bear scenarios, WACC × terminal-growth
sensitivity, Reverse DCF (implied growth) and an explicit Fact vs Assumption audit.
**USD only** — companies with non-USD financial statements or missing core inputs are
marked `N/A` (no FX conversion, no forced target price).

Data as of **{as_of or 'N/A'}**. Risk-free rate: **{fpct(rf*100 if not na(rf) else np.nan)}** (10Y US Treasury, ^TNX).

| Rank | Ticker | Company | Sector | Price | Bear | Base | Bull | Base Upside | Verdict | Implied Y1 Growth (Reverse DCF) |
|---:|:---|:---|:---|---:|---:|---:|---:|---:|:---|---:|
""" + "\n".join(index_rows) + f"""

> **Model assumptions (not facts):** ERP 4.5% · credit spread 1.5% · tax 21% · terminal growth Base 2.5% / Bull 3.0% / Bear 1.5% · initial growth Base = clamp(rev growth, 0–25%), Bull +10pp (cap 35%), Bear −10pp (floor 0%) · WACC ±0.5pp in Bull/Bear.
>
> Source: Yahoo Finance TTM snapshot via `yfinance`; `scripts/dcf_valuation.py`. **Not investment advice** — DCF output is an assumption-driven estimate, not a price target. Verify against primary filings (10-K/10-Q).
"""
    (DOCS / "README.md").write_text(index, encoding="utf-8")
    print(f"Wrote {len(top10)} DCF tearsheets + index to {DOCS}")
    print(f"Data as of: {as_of} | Rf: {fpct(rf*100 if not na(rf) else np.nan)}")


if __name__ == "__main__":
    main()
