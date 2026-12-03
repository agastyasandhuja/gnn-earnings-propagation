"""Lower-turnover test (pre-registered 2026-12-02 in docs/network_momentum_preregistration.md).

Primary: economic-signal decile long-short held 3 months (overlapping Jegadeesh-Titman portfolios,
one third rebalanced each month), equal-weighted, net of 10 bp per side with measured turnover.
Secondary: (a) signal smoothed over the last 3 months, monthly rebalance; (b) GNN predictions held 3 months.
Output also saved as data_nm/turnover_series.csv for the charts.
"""
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent / "data_nm"
COST, K = 0.001, 3
P = pd.read_csv(ROOT / "panel.csv", dtype={"month": str})
months = sorted(P.month.unique())


def nw_t(x, lags=6):
    x = np.asarray(x); m = x.mean(); e = x - m; n = len(x)
    v = (e @ e) / n + 2 * sum((1 - l / (lags + 1)) * (e[l:] @ e[:-l]) / n for l in range(1, lags + 1))
    return m / np.sqrt(v / n)


def decile_weights(df, col):
    """month -> Series of weights (+1/n long top decile, -1/n short bottom decile), indexed by permno."""
    W = {}
    for m, g in df.dropna(subset=[col]).groupby("month"):
        if len(g) < 100:
            continue
        q = pd.qcut(g[col].rank(method="first"), 10, labels=False)
        L, S = g.permno[q == 9], g.permno[q == 0]
        W[m] = pd.concat([pd.Series(1 / len(L), index=L.values), pd.Series(-1 / len(S), index=S.values)])
    return W


RET = {m: g.set_index("permno").ret_next for m, g in P.groupby("month")}


def backtest(W, hold):
    """Portfolio at month m = average of the decile portfolios formed in the last `hold` months.
    Return realised in month m+1 (ret_next of formation month m). Turnover = sum |w_m - w_{m-1}| / 2."""
    ms = [m for m in months if m in W]
    rows, prev = [], None
    for i, m in enumerate(ms):
        parts = [W[ms[j]] for j in range(max(0, i - hold + 1), i + 1)]
        w = pd.concat(parts, axis=1).fillna(0).sum(axis=1) / hold
        r = RET[m].reindex(w.index)
        gross = float((w * r.fillna(0)).sum())   # missing next return (rare, <0.5%) counted as 0
        turn = float(w.abs().sum()) if prev is None else float(w.sub(prev, fill_value=0).abs().sum())
        rows.append((m, gross, turn, gross - COST * turn))
        prev = w
    return pd.DataFrame(rows, columns=["month", "gross", "traded", "net"]).set_index("month")


def report(name, df):
    out = [f"{name}"]
    for lo, hi in [("2005", "2025"), ("2015", "2025")]:
        d = df[(df.index >= lo) & (df.index <= hi + "-12")]
        out.append(f"   {lo}-{hi}: gross {d.gross.mean() * 100:.2f}%/mo (t {nw_t(d.gross.values):.2f}) | traded "
                   f"{d.traded.mean() * 100:.0f}% of book/mo | net {d.net.mean() * 100:.2f}%/mo "
                   f"(t {nw_t(d.net.values):.2f}, Sharpe {d.net.mean() / d.net.std() * np.sqrt(12):.2f})")
    return "\n".join(out)


We = decile_weights(P, "sig_econ")
base = backtest(We, 1)
prim = backtest(We, K)
P = P.sort_values(["permno", "month"])
P["sig_econ_s"] = P.groupby("permno").sig_econ.transform(lambda s: s.rolling(3, min_periods=2).mean())
smooth = backtest(decile_weights(P, "sig_econ_s"), 1)
G = pd.read_csv(ROOT / "gnn_preds.csv", dtype={"month": str})
Wg = decile_weights(G.rename(columns={"GNN": "pred"}), "pred")
gnn1, gnn3 = backtest(Wg, 1), backtest(Wg, K)

txt = "\n".join([
    "Lower-turnover test. 'traded' = sum of |weight change| per month (2.0 = whole long and short book replaced).",
    report("Reference: economic signal, monthly rebalance (hold 1)", base),
    report("PRIMARY: economic signal, hold 3 months (overlapping)", prim),
    report("Secondary (a): economic signal smoothed over 3 months, monthly rebalance", smooth),
    report("Secondary (b1): GNN predictions, hold 1 month (2010-2025)", gnn1),
    report("Secondary (b2): GNN predictions, hold 3 months (2010-2025)", gnn3),
])
d = prim[prim.index <= "2025-12"]
txt += f"\n\nPre-registered criterion (primary net mean > 0, NW t > 2, 2005-2025): " \
       f"{'MET' if (d.net.mean() > 0 and nw_t(d.net.values) > 2) else 'NOT MET'} (t {nw_t(d.net.values):.2f})"
print(txt)
open(ROOT / "turnover.txt", "w").write(txt + "\n")
pd.concat({"econ_h1": base, "econ_h3": prim, "econ_smooth": smooth, "gnn_h1": gnn1, "gnn_h3": gnn3}, axis=1) \
  .to_csv(ROOT / "turnover_series.csv")
