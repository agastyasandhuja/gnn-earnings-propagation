"""Alpha version portfolio test (pre-registered in docs/gnn_v2_preregistration.md, "Alpha version").

Industry-neutral long-short, rebalanced monthly, with a buffer: within each 2-digit SIC industry (industries with
fewer than 10 stocks pooled), enter longs in the top 10% by score and keep them while in the top 30%; shorts
mirror at the bottom. Each industry's legs are weighted by its number of stocks, so the book is industry-neutral.
Equal weights within a leg, 10 bp per side on measured turnover. Success: net 6-factor alpha, Newey-West t > 2.
Secondary: same construction on the original GNN predictions; the alpha GNN in the original decile/3-month build.
Output: data_nm/alpha_portfolio.txt, data_nm/alpha_portfolio_series.csv
"""
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent / "data_nm"
COST = 0.001
F6 = ["mktrf", "smb", "hml", "rmw", "cma", "umd"]
msf = pd.read_csv(ROOT / "raw" / "msf.csv", dtype={"date": str}, usecols=["permno", "date", "ret"])
msf["m"] = msf.date.str[:7]
RET = msf.pivot_table(index="m", columns="permno", values="ret"); MONTHS = list(RET.index)
nxt = {m: MONTHS[i + 1] for i, m in enumerate(MONTHS[:-1])}
ff = pd.read_csv(ROOT / "raw" / "ff.csv", dtype={"date": str}); ff["m"] = ff.date.str[:7]; ff = ff.set_index("m")
IND = pd.read_csv(ROOT / "alpha_target.csv", dtype={"month": str})[["month", "permno", "sic2"]]


def neutral_buffer(E, col):
    E = E.dropna(subset=[col]).merge(IND, on=["month", "permno"], how="left")
    rows, prevL, prevS, prevW = [], set(), set(), None
    for m, g in E.groupby("month", sort=True):
        if m not in nxt:
            continue
        g = g.copy()
        size = g.groupby("sic2").permno.transform("count")
        g["grp"] = np.where((size >= 10) & g.sic2.notna(), g.sic2, -1)
        g["pct"] = g.groupby("grp")[col].rank(pct=True)
        inL = (g.pct > 0.9) | (g.permno.isin(prevL) & (g.pct > 0.7))
        inS = ((g.pct <= 0.1) | (g.permno.isin(prevS) & (g.pct <= 0.3))) & ~inL
        g["side"] = np.where(inL, 1, np.where(inS, -1, 0))
        legs = g[g.side != 0].groupby(["grp", "side"]).permno.count().unstack(fill_value=0)
        both = legs[(legs.get(1, 0) > 0) & (legs.get(-1, 0) > 0)].index
        n_j = g.groupby("grp").permno.count()
        tot = n_j.reindex(both).sum()
        h = g[(g.side != 0) & g.grp.isin(both)].copy()
        h["w"] = h.side * h.grp.map(n_j) / tot / h.set_index(["grp", "side"]).index.map(legs.stack()).values
        w = h.set_index("permno").w
        r = RET.loc[nxt[m]].reindex(w.index).fillna(0.0)
        gross = float((w * r).sum())
        traded = float(w.abs().sum()) if prevW is None else float(w.sub(prevW, fill_value=0).abs().sum())
        rows.append((nxt[m], gross, gross - COST * traded, traded, int((h.side > 0).sum()), int((h.side < 0).sum())))
        prevL, prevS, prevW = set(h.permno[h.side > 0]), set(h.permno[h.side < 0]), w
    return pd.DataFrame(rows, columns=["m", "gross", "net", "traded", "n_long", "n_short"]).set_index("m")


def deciles_hold3(E, col):
    C = {}
    for m, g in E.dropna(subset=[col]).groupby("month", sort=True):
        q = pd.qcut(g[col].rank(method="first"), 10, labels=False)
        L, S = g.permno[q == 9].values, g.permno[q == 0].values
        C[m] = pd.concat([pd.Series(1 / len(L), index=L), pd.Series(-1 / len(S), index=S)])
    forms = sorted(C); rows, prev = [], None
    for i, f in enumerate(forms):
        if f not in nxt:
            continue
        w = pd.concat([C[forms[j]] for j in range(max(0, i - 2), i + 1)], axis=1).fillna(0).sum(axis=1) / min(3, i + 1)
        r = RET.loc[nxt[f]].reindex(w.index).fillna(0.0); gross = float((w * r).sum())
        traded = float(w.abs().sum()) if prev is None else float(w.sub(prev, fill_value=0).abs().sum())
        rows.append((nxt[f], gross, gross - COST * traded, traded)); prev = w
    return pd.DataFrame(rows, columns=["m", "gross", "net", "traded"]).set_index("m")


def nw_reg(y, X, lags=6):
    X = np.column_stack([np.ones(len(y)), X]); b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ b
    XtX = np.linalg.inv(X.T @ X); S = (X * e[:, None]).T @ (X * e[:, None])
    for l in range(1, lags + 1):
        G = (X[l:] * e[l:, None]).T @ (X[:-l] * e[:-l, None]); S += (1 - l / (lags + 1)) * (G + G.T)
    return b, b / np.sqrt(np.diag(XtX @ S @ XtX)), 1 - e.var() / y.var()


def report(name, s):
    s = s[s.index <= "2025-12"]
    fac = ff.reindex(s.index)[F6].fillna(0).values
    b, t, r2 = nw_reg(s.net.values, fac)
    w = (1 + s.net).cumprod(); dd = (w / w.cummax() - 1).min()
    load = " ".join(f"{k} {v:+.2f}" for k, v in zip(F6, b[1:]))
    return (f"{name}\n   net {s.net.mean() * 100:.2f}%/mo (gross {s.gross.mean() * 100:.2f}), Sharpe {s.net.mean() / s.net.std() * np.sqrt(12):.2f}, "
            f"max DD {dd * 100:.0f}%, traded {s.traded.mean() * 100:.0f}% of book/mo, months {len(s)}\n"
            f"   6-factor alpha {b[0] * 100:.2f}%/mo (NW t {t[0]:.2f}), factors explain {r2 * 100:.0f}% | loadings: {load}"), b[0], t[0]


A = pd.read_csv(ROOT / "gnn2a_preds.csv", dtype={"month": str})
O = pd.read_csv(ROOT / "gnn2_preds.csv", dtype={"month": str})
prim = neutral_buffer(A, "GNN v2")
out = ["ALPHA VERSION (alpha-trained GNN, industry-neutral long-short with buffer, monthly, net of 10 bp per side)"]
txt, a, t = report("PRIMARY", prim); out.append(txt)
out.append(f"   average names: {prim.n_long.mean():.0f} long / {prim.n_short.mean():.0f} short")
out.append("\nSecondary (which change matters):")
s1 = neutral_buffer(O, "GNN v2"); out.append(report("  original GNN, new construction", s1)[0])
s2 = deciles_hold3(A, "GNN v2"); out.append(report("  alpha GNN, original decile / 3-month construction", s2)[0])
s3 = neutral_buffer(A, "Linear same features"); out.append(report("  ridge on alpha target, new construction", s3)[0])
Av = A.dropna(subset=["alpha_next"])
ica = Av.groupby("month").apply(lambda g: g["GNN v2"].rank().corr(g.alpha_next.rank()))
icr = A.dropna(subset=["ret_next"]).groupby("month").apply(lambda g: g["GNN v2"].rank().corr(g.ret_next.rank()))
out.append(f"\nAlpha GNN rank IC vs alpha target {ica.mean():.4f} (t {ica.mean() / ica.std() * np.sqrt(len(ica)):.2f}); "
           f"vs raw return {icr.mean():.4f}")
out.append(f"\nPre-registered criterion (primary net 6-factor alpha t > 2): {'MET' if t > 2 else 'NOT MET'} (t {t:.2f})")
res = "\n".join(out); print(res)
open(ROOT / "alpha_portfolio.txt", "w").write(res + "\n")
pd.concat({"primary": prim.net, "orig_gnn_new_build": s1.net, "alpha_gnn_old_build": s2.net}, axis=1).to_csv(ROOT / "alpha_portfolio_series.csv")
