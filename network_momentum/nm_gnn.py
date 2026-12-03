"""Network momentum GNN vs linear benchmarks (design pre-registered in docs/network_momentum_preregistration.md).

SIGN-style multi-relational GNN: 1-hop and 2-hop neighbor averages over the learned, industry and economic
graphs are precomputed, then a small MLP (with a linear skip) predicts next-month return.
Walk-forward 2010-2025, expanding window, numpy only. Output: data_nm/gnn.txt and data_nm/gnn_preds.csv
"""
from pathlib import Path
import time
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent / "data_nm"
OWN = ["r1", "mom", "logcap"]
SEEDS, MAXEP, LR, L2, H1, H2 = 5, 200, 0.003, 1e-4, 32, 16
COST = 0.001   # per side

P = pd.read_csv(ROOT / "panel.csv", dtype={"month": str})
G = np.load(ROOT / "graphs.npz")
perms, months_all = G["perms"], list(G["months"])


def zw(x):
    x = np.asarray(x, float)
    if np.all(np.isnan(x)):
        return np.zeros_like(x)
    lo, hi = np.nanpercentile(x, [1, 99]); x = np.clip(x, lo, hi); s = np.nanstd(x)
    return np.nan_to_num((x - np.nanmean(x)) / (s if s > 0 else 1))


# ---------- features ----------
t0 = time.time()
feats, linfeats, ys, keep_rows = [], [], [], []
for m, g in P.groupby("month", sort=True):
    t = months_all.index(m)
    n = len(g)
    x = np.column_stack([zw(g[c].values) for c in OWN])
    loc = {j: k for k, j in enumerate(np.searchsorted(perms, g.permno.values))}
    # learned: rows of learn_t align with this month's panel rows (same universe order)
    nb = G[f"learn_{t}"]
    nbl = np.vectorize(lambda j: loc.get(j, -1))(nb) if nb.size else np.full((n, 10), -1)
    valid = nbl >= 0

    def a_learn(v):
        s = np.where(valid[..., None], v[np.maximum(nbl, 0)], 0.0).sum(1)
        return s / np.maximum(valid.sum(1), 1)[:, None]
    sic = g.sic3.values
    codes, inv = np.unique(np.nan_to_num(sic, nan=-1), return_inverse=True)
    gcount = np.bincount(inv)

    def a_ind(v):
        s = np.zeros((len(codes), v.shape[1]))
        np.add.at(s, inv, v)
        out = (s[inv] - v) / np.maximum(gcount[inv] - 1, 1)[:, None]
        out[(gcount[inv] <= 1) | np.isnan(sic)] = 0.0
        return out
    e = G[f"econ_{t}"]
    if len(e):
        a = np.array([loc[j] for j in e[:, 0]]); b = np.array([loc[j] for j in e[:, 1]])
        src, dst = np.concatenate([a, b]), np.concatenate([b, a])
        deg = np.bincount(src, minlength=n)
    else:
        src = dst = np.zeros(0, int); deg = np.zeros(n)

    def a_econ(v):
        s = np.zeros_like(v)
        if len(src):
            np.add.at(s, src, v[dst])
        return s / np.maximum(deg, 1)[:, None]
    hop1 = [a_learn(x), a_ind(x), a_econ(x)]
    hop2 = [a_learn(hop1[0]), a_ind(hop1[1]), a_econ(hop1[2])]
    F = np.column_stack([x] + hop1 + hop2 + [(deg > 0).astype(float), np.log1p(deg)])
    L1 = np.column_stack([x] + [zw(g[c].values) for c in ["sig_learn", "sig_ind", "sig_econ"]])
    y = g.ret_next.values
    ok = ~np.isnan(y)
    yw = np.clip(y, *np.nanpercentile(y, [1, 99]))
    yw = yw - np.nanmean(yw[ok])
    feats.append(F[ok]); linfeats.append(L1[ok]); ys.append(yw[ok])
    keep_rows.append(g[ok][["month", "permno", "ret_next"]])
F = np.vstack(feats).astype(np.float32)
L1F = np.vstack(linfeats).astype(np.float32)
Y = np.concatenate(ys).astype(np.float32)
META = pd.concat(keep_rows, ignore_index=True)
MON = META.month.values
print(f"features built: {F.shape[0]} rows x {F.shape[1]} inputs ({time.time() - t0:.0f}s)", flush=True)


# ---------- models ----------
def ols(Xtr, ytr, Xte):
    A = np.column_stack([np.ones(len(Xtr)), Xtr]); B = np.column_stack([np.ones(len(Xte)), Xte])
    return B @ np.linalg.lstsq(A, ytr, rcond=None)[0]


def mlp_train(X, y, epochs, seed, Xv=None, yv=None):
    r = np.random.default_rng(seed)
    d = X.shape[1]
    p = {"W1": r.normal(0, np.sqrt(2 / d), (d, H1)), "b1": np.zeros(H1),
         "W2": r.normal(0, np.sqrt(2 / H1), (H1, H2)), "b2": np.zeros(H2),
         "v": r.normal(0, 0.01, H2), "u": np.zeros(d), "c": np.array(0.0)}
    p = {k: v.astype(np.float32) for k, v in p.items()}
    mo = {k: np.zeros_like(v) for k, v in p.items()}; sq = {k: np.zeros_like(v) for k, v in p.items()}
    curve = []
    n = len(y)
    for ep in range(1, epochs + 1):
        Z1 = X @ p["W1"] + p["b1"]; A1 = np.maximum(Z1, 0)
        Z2 = A1 @ p["W2"] + p["b2"]; A2 = np.maximum(Z2, 0)
        yh = A2 @ p["v"] + X @ p["u"] + p["c"]
        g = 2 * (yh - y) / n
        Gd = {"v": A2.T @ g, "u": X.T @ g, "c": np.array(g.sum(), np.float32)}
        d2 = np.outer(g, p["v"]) * (Z2 > 0)
        Gd["W2"] = A1.T @ d2 + 2 * L2 * p["W2"]; Gd["b2"] = d2.sum(0)
        d1 = (d2 @ p["W2"].T) * (Z1 > 0)
        Gd["W1"] = X.T @ d1 + 2 * L2 * p["W1"]; Gd["b1"] = d1.sum(0)
        for k in p:
            mo[k] = 0.9 * mo[k] + 0.1 * Gd[k]; sq[k] = 0.999 * sq[k] + 0.001 * Gd[k] ** 2
            p[k] = p[k] - LR * (mo[k] / (1 - 0.9 ** ep)) / (np.sqrt(sq[k] / (1 - 0.999 ** ep)) + 1e-8)
        if Xv is not None:
            curve.append(float(((mlp_pred(p, Xv) - yv) ** 2).mean()))
    return p, curve


def mlp_pred(p, X):
    A1 = np.maximum(X @ p["W1"] + p["b1"], 0); A2 = np.maximum(A1 @ p["W2"] + p["b2"], 0)
    return A2 @ p["v"] + X @ p["u"] + p["c"]


YEARS = list(range(2010, 2026))
pred = {k: np.full(len(Y), np.nan) for k in ["L0 own only", "L1 linear network", "L2 linear, GNN inputs", "GNN"]}
for Yr in YEARS:
    tr = MON < f"{Yr}-01"; te = (MON >= f"{Yr}-01") & (MON <= f"{Yr}-12")
    if te.sum() == 0:
        continue
    va = tr & (MON >= f"{Yr - 1}-01"); inner = tr & ~va
    pred["L0 own only"][te] = ols(F[tr][:, :3], Y[tr], F[te][:, :3])
    pred["L1 linear network"][te] = ols(L1F[tr], Y[tr], L1F[te])
    pred["L2 linear, GNN inputs"][te] = ols(F[tr], Y[tr], F[te])
    _, curve = mlp_train(F[inner], Y[inner], MAXEP, 0, F[va], Y[va])
    ep = int(np.argmin(curve)) + 1
    pred["GNN"][te] = np.mean([mlp_pred(mlp_train(F[tr], Y[tr], ep, s)[0], F[te]) for s in range(SEEDS)], axis=0)
    print(f"  {Yr}: train {tr.sum()}, test {te.sum()}, epochs {ep} ({time.time() - t0:.0f}s)", flush=True)


# ---------- evaluation ----------
def nw_t(x, lags=6):
    x = np.asarray(x); m = x.mean(); e = x - m; n = len(x)
    v = (e @ e) / n + 2 * sum((1 - l / (lags + 1)) * (e[l:] @ e[:-l]) / n for l in range(1, lags + 1))
    return m / np.sqrt(v / n)


E = META.copy()
for k, v in pred.items():
    E[k] = v
E = E.dropna(subset=list(pred))
E.to_csv(ROOT / "gnn_preds.csv", index=False)
ic = E.groupby("month").apply(lambda g: pd.Series({k: g[k].rank().corr(g.ret_next.rank()) for k in pred}))


def longshort(col, sub):
    gross, turn, prevL, prevS = [], [], None, None
    for m, g in sub.groupby("month"):
        q = pd.qcut(g[col].rank(method="first"), 10, labels=False)
        L, S = set(g.permno[q == 9]), set(g.permno[q == 0])
        gross.append(g.ret_next[q == 9].mean() - g.ret_next[q == 0].mean())
        turn.append(2.0 if prevL is None else (1 - len(L & prevL) / len(L)) + (1 - len(S & prevS) / len(S)))
        prevL, prevS = L, S
    gross, turn = np.array(gross), np.array(turn)
    net = gross - 2 * COST * turn
    return gross.mean(), nw_t(gross), net.mean(), net.mean() / net.std() * np.sqrt(12), turn.mean() / 2


out = []
for label, mask in [("ALL TEST YEARS 2010-2025", ic.index >= "2010"), ("2015-2025 only", ic.index >= "2015")]:
    I = ic[mask]
    out.append(f"\n=== {label}: {len(I)} months")
    out.append(f"{'model':24s}{'mean rank IC':>13s}{'IC t':>7s}{'LS gross %/mo':>15s}{'gross t':>9s}"
               f"{'net %/mo':>10s}{'net Sharpe':>12s}{'turnover/leg':>14s}")
    sub = E[E.month.isin(I.index)]
    for k in pred:
        g_, gt, n_, ns, tv = longshort(k, sub)
        out.append(f"{k:24s}{I[k].mean():13.4f}{nw_t(I[k].values):7.2f}{g_ * 100:15.2f}{gt:9.2f}"
                   f"{n_ * 100:10.2f}{ns:12.2f}{tv * 100:13.0f}%")
    out.append("Diebold-Mariano on monthly rank IC (positive = first model better), NW 6:")
    for a, b in [("GNN", "L1 linear network"), ("GNN", "L2 linear, GNN inputs"), ("L1 linear network", "L0 own only"),
                 ("L2 linear, GNN inputs", "L1 linear network")]:
        d = (I[a] - I[b]).values
        out.append(f"  {a:22s} vs {b:22s} IC diff {d.mean():8.4f}  t {nw_t(d):6.2f}")
txt = "\n".join(out)
d = (ic["GNN"] - ic["L1 linear network"]).values
txt += (f"\n\nPre-registered criterion (GNN beats L1 on rank IC, DM t > 2, 2010-2025): "
        f"{'MET' if nw_t(d) > 2 else 'NOT MET'} (t {nw_t(d):.2f})")
print(txt)
open(ROOT / "gnn.txt", "w").write(txt + "\n")
