"""Collect every number the deck needs into data_nm/facts.json (no new analysis; reads saved outputs)."""
import json
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent / "data_nm"
E = pd.read_csv(ROOT / "gnn2_preds.csv", dtype={"month": str}).dropna(subset=["ret_next"])
S = pd.read_csv(ROOT / "portfolio_series.csv", index_col=0); S.index = S.index.astype(str)
ff = pd.read_csv(ROOT / "raw" / "ff.csv", dtype={"date": str}); ff["m"] = ff.date.str[:7]; ff = ff.set_index("m")
MODELS = ["GNN v2", "Linear same features", "MLP no graph", "GNN v1", "Momentum 12-2"]


def nw_t(x, lags=6):
    x = np.asarray(x); mu = x.mean(); e = x - mu; n = len(x)
    v = (e @ e) / n + 2 * sum((1 - l / (lags + 1)) * (e[l:] @ e[:-l]) / n for l in range(1, lags + 1))
    return float(mu / np.sqrt(v / n))


def nw_alpha(y, X, lags=6):
    X = np.column_stack([np.ones(len(y)), X]); b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ b
    XtX = np.linalg.inv(X.T @ X); Sm = (X * e[:, None]).T @ (X * e[:, None])
    for l in range(1, lags + 1):
        G = (X[l:] * e[l:, None]).T @ (X[:-l] * e[:-l, None]); Sm += (1 - l / (lags + 1)) * (G + G.T)
    return float(b[0]), float(b[0] / np.sqrt(np.diag(XtX @ Sm @ XtX))[0])


ic = E.groupby("month").apply(lambda g: pd.Series({k: g[k].rank().corr(g.ret_next.rank()) for k in MODELS}))
F = {"ic": {}, "dm": {}}
for lab, I in [("all", ic), ("recent", ic[ic.index >= "2015"])]:
    F["ic"][lab] = {k: {"mean": float(I[k].mean()), "t": nw_t(I[k].dropna().values)} for k in MODELS}
    F["dm"][lab] = {b: nw_t((I["GNN v2"] - I[b]).dropna().values) for b in MODELS[1:]}
rf = ff.rf.reindex(S.index).fillna(0); FAC = ff.reindex(S.index)[["mktrf", "smb", "hml", "rmw", "cma", "umd"]].fillna(0).values


def stats(r, rfr):
    r = r.fillna(0); w = (1 + r).cumprod(); dd = float((w / w.cummax() - 1).min()); yrs = len(r) / 12
    ann = float(w.iloc[-1] ** (1 / yrs) - 1); ex = r - rfr
    return {"total": float(w.iloc[-1] - 1), "ann": ann, "vol": float(r.std() * np.sqrt(12)),
            "sharpe": float(ex.mean() / ex.std() * np.sqrt(12)), "maxdd": dd, "calmar": ann / abs(dd)}


F["lo"] = {k: stats(S[k], rf) for k in ["LO GNN v2", "LO Momentum 12-2", "LO Linear same features", "Equal-weight universe", "SPY", "60/40"]}
F["ls"] = {}
for k in MODELS:
    s = S[f"LS {k}"]
    a, t = nw_alpha(s.fillna(0).values, FAC)
    st = stats(s, pd.Series(0, index=S.index)); st.update({"mean": float(s.mean()), "alpha": a, "alpha_t": t,
                                                           "net_t": nw_t(s.dropna().values)})
    F["ls"][k] = st
a, t = nw_alpha((S["LO GNN v2"].fillna(0) - rf).values, FAC); F["lo_alpha"] = {"alpha": a, "t": t}
PER = [("2010-2014", "2010-01", "2014-12"), ("2015-2019", "2015-01", "2019-12"), ("COVID crash", "2020-02", "2020-03"),
       ("COVID recovery", "2020-04", "2020-12"), ("2021", "2021-01", "2021-12"), ("2022 rate hikes", "2022-01", "2022-12"),
       ("2023-2025", "2023-01", "2025-12")]
F["regimes"] = {lab: {c: float((1 + S[(S.index >= a) & (S.index <= b)][c].fillna(0)).prod() - 1)
                      for c in ["LO GNN v2", "LS GNN v2", "Equal-weight universe", "SPY", "60/40"]} for lab, a, b in PER}
F["period"] = [S.index[0], S.index[-1], len(S)]
json.dump(F, open(ROOT / "facts.json", "w"), indent=1)
print(json.dumps({"ic_all": F["ic"]["all"], "dm_all": F["dm"]["all"]}, indent=1))
print("LO GNN v2", {k: round(v, 3) for k, v in F["lo"]["LO GNN v2"].items()}, "| LS GNN v2 alpha", round(F["ls"]["GNN v2"]["alpha"] * 100, 2), "t", round(F["ls"]["GNN v2"]["alpha_t"], 2))

# round 2 (pre-registered, Holm-corrected): volatility-managed long-short and directional customer signal
import re
V = pd.read_csv(ROOT / "round2_volmanaged.csv", index_col=0); V.index = V.index.astype(str)
a, t = nw_alpha(V.net.fillna(0).values, ff.reindex(V.index)[["mktrf", "smb", "hml", "rmw", "cma", "umd"]].fillna(0).values)
st = stats(V.net, pd.Series(0, index=V.index))
txt2 = (ROOT / "round2.txt").read_text()
F["round2"] = {"vm": {"sharpe": st["sharpe"], "maxdd": st["maxdd"], "alpha": a, "alpha_t": t, "mean": float(V.net.mean())},
               "cust_t": float(re.search(r"customers' returns -> stock \(PRIMARY\)\s+slope [-\d.]+%/sd\s+NW t ([-\d.]+)", txt2).group(1)),
               "supp_t": float(re.search(r"suppliers' returns -> stock \(secondary\)\s+slope [-\d.]+%/sd\s+NW t ([-\d.]+)", txt2).group(1))}
json.dump(F, open(ROOT / "facts.json", "w"), indent=1)
print("round2:", F["round2"])
