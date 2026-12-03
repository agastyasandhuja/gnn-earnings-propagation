"""Portfolio backtest (rules pre-registered in docs/gnn_v2_preregistration.md).

Each model's monthly predictions -> decile portfolios, equal-weighted, held 3 months (overlapping cohorts,
one third rebalanced each month), 10 bp per side on measured turnover.
  Long-short (top minus bottom decile): net Fama-French 5-factor + momentum alpha is the success test.
  Long-only (top decile): vs SPY, 60/40 (SPY/IEF, monthly rebalanced) and the equal-weighted universe.
Usage: python nm_portfolio.py [preds.csv]   (default data_nm/gnn2_preds.csv)
Output: data_nm/portfolio.txt, data_nm/portfolio_series.csv
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent / "data_nm"
PRED = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "gnn2_preds.csv"
HOLD, COST = 3, 0.001
E = pd.read_csv(PRED, dtype={"month": str})
MODELS = [c for c in ["GNN v2", "Linear same features", "MLP no graph", "GNN v1", "Momentum 12-2", "GNN",
                      "L1 linear network"] if c in E.columns]

msf = pd.read_csv(ROOT / "raw" / "msf.csv", dtype={"date": str}, usecols=["permno", "date", "ret"])
msf["m"] = msf.date.str[:7]
RET = msf.pivot_table(index="m", columns="permno", values="ret")
MONTHS = list(RET.index)


def nxt(m, k=1):
    return MONTHS[MONTHS.index(m) + k] if MONTHS.index(m) + k < len(MONTHS) else None


ff = pd.read_csv(ROOT / "raw" / "ff.csv", dtype={"date": str}); ff["m"] = ff.date.str[:7]; ff = ff.set_index("m")
etf = pd.read_csv(ROOT / "raw" / "etf.csv", dtype={"date": str}); etf["m"] = etf.date.str[:7]
spy = etf[etf.ticker == "SPY"].set_index("m").ret; ief = etf[etf.ticker == "IEF"].set_index("m").ret


def cohorts(col, side):
    """formation month -> Series of weights (sum 1 long, or +1/-1 long-short) for the decile portfolio."""
    out = {}
    for m, g in E.dropna(subset=[col]).groupby("month"):
        q = pd.qcut(g[col].rank(method="first"), 10, labels=False)
        L = g.permno[q == 9].values
        w = pd.Series(1 / len(L), index=L)
        if side == "ls":
            S = g.permno[q == 0].values
            w = pd.concat([w, pd.Series(-1 / len(S), index=S)])
        out[m] = w
    return out


def run(C):
    forms = sorted(C); real = [nxt(m) for m in forms]
    rows, prev = [], None
    for i, (f, r) in enumerate(zip(forms, real)):
        if r is None:
            continue
        w = pd.concat([C[forms[j]] for j in range(max(0, i - HOLD + 1), i + 1)], axis=1).fillna(0).sum(axis=1) / \
            min(HOLD, i + 1)
        ret = RET.loc[r].reindex(w.index).fillna(0.0)
        gross = float((w * ret).sum())
        traded = float(w.abs().sum()) if prev is None else float(w.sub(prev, fill_value=0).abs().sum())
        rows.append((r, gross, gross - COST * traded, traded)); prev = w
    return pd.DataFrame(rows, columns=["m", "gross", "net", "traded"]).set_index("m")


def nw_reg(y, X, lags=6):
    X = np.column_stack([np.ones(len(y)), X]); b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ b
    n = len(y); XtX = np.linalg.inv(X.T @ X); S = (X * e[:, None]).T @ (X * e[:, None])
    for l in range(1, lags + 1):
        G = (X[l:] * e[l:, None]).T @ (X[:-l] * e[:-l, None]); S += (1 - l / (lags + 1)) * (G + G.T)
    se = np.sqrt(np.diag(XtX @ S @ XtX))
    return b[0], b[0] / se[0]


def stats(r, rf):
    r = r.dropna(); rf = rf.reindex(r.index).fillna(0)
    w = (1 + r).cumprod(); dd = (w / w.cummax() - 1).min()
    yrs = len(r) / 12; ann = w.iloc[-1] ** (1 / yrs) - 1
    ex = r - rf
    return {"Total": w.iloc[-1] - 1, "Ann.": ann, "Vol": r.std() * np.sqrt(12),
            "Sharpe": ex.mean() / ex.std() * np.sqrt(12), "MaxDD": dd, "Calmar": ann / abs(dd) if dd < 0 else np.nan}


PERIODS = [("2010-2014", "2010-01", "2014-12"), ("2015-2019", "2015-01", "2019-12"),
           ("COVID crash", "2020-02", "2020-03"), ("COVID recovery", "2020-04", "2020-12"), ("2021", "2021-01", "2021-12"),
           ("2022 rate hikes", "2022-01", "2022-12"), ("2023-2025", "2023-01", "2025-12")]

series, out = {}, []
for k in MODELS:
    series[f"LS {k}"] = run(cohorts(k, "ls"))
    series[f"LO {k}"] = run(cohorts(k, "lo"))
idx = series[f"LS {MODELS[0]}"].index
start, end = idx[0], idx[-1]
bench = pd.DataFrame(index=[m for m in MONTHS if start <= m <= end])
bench["SPY"] = spy.reindex(bench.index); bench["60/40"] = 0.6 * bench.SPY + 0.4 * ief.reindex(bench.index)
ew = E.groupby("month").ret_next.mean(); ew.index = [nxt(m) for m in ew.index]
bench["Equal-weight universe"] = ew.reindex(bench.index)
rf = ff.rf.reindex(bench.index).fillna(0)
FAC = ff.reindex(bench.index)[["mktrf", "smb", "hml", "rmw", "cma", "umd"]].fillna(0).values

out.append(f"Portfolio backtest, months {start} to {end} ({len(bench)}), predictions from {PRED.name}")
out.append("\nLONG-SHORT (top minus bottom decile, hold 3 months, net of 10 bp per side)")
out.append(f"{'model':24s}{'net %/mo':>9s}{'net Sharpe':>11s}{'MaxDD':>8s}{'traded/mo':>10s}{'FF5+UMD alpha %/mo':>20s}{'t':>7s}")
for k in MODELS:
    s = series[f"LS {k}"].reindex(bench.index)
    a, t = nw_reg(s.net.fillna(0).values, FAC)
    st = stats(s.net, pd.Series(0, index=bench.index))
    out.append(f"{k:24s}{s.net.mean() * 100:9.2f}{st['Sharpe']:11.2f}{st['MaxDD'] * 100:7.0f}%{s.traded.mean() * 100:9.0f}%"
               f"{a * 100:20.2f}{t:7.2f}")
out.append("\nLONG-ONLY top decile (hold 3 months, net) vs benchmarks")
out.append(f"{'strategy':28s}{'Total':>9s}{'Ann.':>8s}{'Vol':>7s}{'Sharpe':>8s}{'MaxDD':>8s}{'Calmar':>8s}")
table = {}
for name, r in [(f"LO {k}", series[f'LO {k}'].net.reindex(bench.index)) for k in MODELS] + \
               [(b, bench[b]) for b in ["Equal-weight universe", "SPY", "60/40"]]:
    st = stats(r, rf); table[name] = st
    out.append(f"{name:28s}{st['Total'] * 100:8.0f}%{st['Ann.'] * 100:7.1f}%{st['Vol'] * 100:6.1f}%{st['Sharpe']:8.2f}"
               f"{st['MaxDD'] * 100:7.0f}%{st['Calmar']:8.2f}")
out.append("\nReturns by market period (long-only, net; compounded)")
cols = [f"LO {MODELS[0]}", "LO Momentum 12-2" if "Momentum 12-2" in MODELS else None, "Equal-weight universe", "SPY", "60/40"]
cols = [c for c in cols if c]
out.append(f"{'period':18s}" + "".join(f"{c[:22]:>24s}" for c in cols))
allr = pd.DataFrame({f"LO {k}": series[f'LO {k}'].net.reindex(bench.index) for k in MODELS})
allr = pd.concat([allr, bench], axis=1)
for lab, a, b in PERIODS:
    seg = allr[(allr.index >= a) & (allr.index <= b)]
    out.append(f"{lab:18s}" + "".join(f"{((1 + seg[c].fillna(0)).prod() - 1) * 100:23.1f}%" for c in cols))
lo_ex = allr[f"LO {MODELS[0]}"].fillna(0) - rf
a, t = nw_reg(lo_ex.values, FAC)
out.append(f"\nLong-only {MODELS[0]} FF5+UMD alpha: {a * 100:.2f}%/mo (t {t:.2f})")
txt = "\n".join(out)
print(txt)
open(ROOT / "portfolio.txt", "w").write(txt + "\n")
ser = pd.concat({k: v.net for k, v in series.items()}, axis=1).reindex(bench.index)
pd.concat([ser, bench, rf.rename("rf")], axis=1).to_csv(ROOT / "portfolio_series.csv")
