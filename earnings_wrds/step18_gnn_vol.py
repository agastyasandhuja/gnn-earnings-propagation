"""GNN horse race on volatility forecasting (pre-registered 2026-11-16, before running).

Same task and splits as step16: target = log realized variance over the next 5 trading days,
weekly, walk-forward by year 2019-2025, trained only on weeks whose target ended before the test year.
Node inputs (standardized on training weeks): own log RV over 1/5/22 days + market averages of the
same (identical information to linear model M1). The only extra is the graph:
  GNN-corr    5 most correlated firms (past 252 days), recomputed weekly          <- primary
  GNN-supply  supply-chain partners (snapshot at start of the quarter)
  GNN-random  5 random firms each week
  GNN-none    no neighbors (same network, message passing switched off)
Training: two-layer GraphSAGE (gnn.py), hidden 16, Adam lr 0.01, L2 1e-4. Number of epochs picked
on the last training year as validation (max 300), then retrained on all training weeks;
prediction = average of 5 seeds.
Pre-registered: the graph has value only if GNN-corr beats linear M1, GNN-none AND GNN-random,
each with Diebold-Mariano t < -2 (weekly cross-section average loss, Newey-West 4 lags).
"""
import time
import numpy as np, pandas as pd
import config as C
import gnn
from common import data, ids, raw

EPS, K, H, MAXEP, SEEDS = 1e-6, 5, 5, 300, 5
m = ids().drop_duplicates("ticker")
dsf = pd.read_csv(raw("dsf_v2.csv"), dtype={"date": str})
dsf = dsf[dsf.permno.isin(m.permno)]
Rt = dsf.pivot_table(index="date", columns="permno", values="ret").rename(columns=dict(zip(m.permno, m.ticker)))
Rt = Rt[sorted(Rt.columns)].sort_index()
dates, cols, R = np.array(Rt.index), list(Rt.columns), Rt.values
N, R2 = len(cols), Rt.values ** 2


def trail_mean(X, w):
    c = np.nancumsum(np.nan_to_num(X), axis=0); n = np.cumsum(~np.isnan(X), axis=0)
    s = c.copy(); s[w:] -= c[:-w]; k = n.copy(); k[w:] -= n[:-w]
    out = s / np.where(k > 0, k, np.nan); out[k < max(1, w // 2)] = np.nan
    return out


L = np.stack([np.log(trail_mean(R2, w) + EPS) for w in (1, 5, 22)], axis=-1)   # (days, N, 3)
fwd = np.full(R2.shape, np.nan); fwd[:-H] = trail_mean(R2, H)[H:]
Yd = np.log(fwd + EPS)

snap = pd.read_csv(data("snapshots.csv"))
S = {}
for q, a, b in snap[snap.edge_type == "supplies"][["quarter", "src", "dst"]].itertuples(index=False):
    S.setdefault(q, set()).update({(a, b), (b, a)})
ci = {c: j for j, c in enumerate(cols)}

ts = list(range(252, len(dates) - H, 5))
T = len(ts)
X = np.zeros((T, N, 6)); Y = np.full((T, N), np.nan); M = np.zeros((T, N))
G = {g: np.zeros((T, N, N)) for g in ["corr", "supply", "random", "none"]}
rng = np.random.default_rng(C.SEED)
for w, t in enumerate(ts):
    own = L[t]
    valid = ~np.isnan(own).any(axis=1)
    if valid.sum() <= K:
        continue
    corr = np.nan_to_num(pd.DataFrame(R[t - 251:t + 1]).corr(min_periods=120).values, nan=-np.inf)
    np.fill_diagonal(corr, -np.inf)
    q = f"{dates[t][:4]}Q{(int(dates[t][5:7]) - 1) // 3 + 1}"
    for j in np.where(valid)[0]:
        others = [k for k in np.where(valid)[0] if k != j]
        X[w, j, :3] = own[j]
        X[w, j, 3:] = own[others].mean(axis=0)
        top = [k for k in np.argsort(-corr[j]) if valid[k] and k != j][:K]
        G["corr"][w, j, top] = 1 / len(top)
        G["random"][w, j, rng.choice(others, K, replace=False)] = 1 / K
        sp = [ci[g] for g in cols if (cols[j], g) in S.get(q, set()) and valid[ci[g]]]
        if sp:
            G["supply"][w, j, sp] = 1 / len(sp)
        if not np.isnan(Yd[t, j]):
            Y[w, j] = Yd[t, j]; M[w, j] = 1
wdate = dates[ts]
wend = dates[np.minimum(np.array(ts) + H, len(dates) - 1)]


def nw_t(d, lags=4):
    mu = d.mean(); x = d - mu; n = len(x)
    v = (x @ x) / n + 2 * sum((1 - l / (lags + 1)) * (x[l:] @ x[:-l]) / n for l in range(1, lags + 1))
    return mu / np.sqrt(v / n)


YEARS = list(range(2019, 2026))
pred = {k: np.full((T, N), np.nan) for k in ["M1 linear", "GNN-corr", "GNN-supply", "GNN-random", "GNN-none"]}
chosen = {}
t0 = time.time()
for Yr in YEARS:
    tr = wend < f"{Yr}-01-01"
    te = np.array([d[:4] == str(Yr) for d in wdate])
    inner = wend < f"{Yr - 1}-01-01"
    va = tr & ~inner
    mu = X[tr][M[tr] > 0].mean(axis=0); sd = X[tr][M[tr] > 0].std(axis=0)
    Xs = (X - mu) / sd * M[..., None] + 0 * X
    # linear M1 with firm intercepts, same inputs
    rows = np.argwhere(M > 0)
    Z = np.column_stack([X[rows[:, 0], rows[:, 1]], np.eye(N)[rows[:, 1]]])
    rtr = tr[rows[:, 0]]; rte = te[rows[:, 0]]
    b = np.linalg.lstsq(Z[rtr], Y[rows[rtr, 0], rows[rtr, 1]], rcond=None)[0]
    pred["M1 linear"][rows[rte, 0], rows[rte, 1]] = Z[rte] @ b
    for g in ["corr", "supply", "random", "none"]:
        P = G[g]
        curves = [gnn.train(Xs[inner], P[inner], Y[inner], M[inner], MAXEP, seed=s,
                            val=(Xs[va], P[va], Y[va], M[va]))[1] for s in range(3)]
        ep = int(np.argmin(np.mean(curves, axis=0))) + 1
        chosen[(Yr, g)] = ep
        ps = [gnn.predict(gnn.train(Xs[tr], P[tr], Y[tr], M[tr], ep, seed=s)[0], Xs[te], P[te]) for s in range(SEEDS)]
        pred[f"GNN-{g}"][te] = np.mean(ps, axis=0)
    print(f"  {Yr} done ({time.time() - t0:.0f}s), epochs chosen: " +
          ", ".join(f"{g} {chosen[(Yr, g)]}" for g in ["corr", "supply", "random", "none"]), flush=True)

ok = (M > 0) & ~np.isnan(pred["M1 linear"])
for k in pred:
    ok &= ~np.isnan(pred[k])
yv = Y[ok]
base = ((yv - yv.mean()) ** 2).mean()
print(f"\nGNN horse race, walk-forward {YEARS[0]}-{YEARS[-1]}: {ok.sum()} firm-weeks, {ok.any(axis=1).sum()} weeks\n")
print(f"{'model':12s}{'MSE':>8s}{'OOS R2':>9s}")
L_ = {}
for k, pk in pred.items():
    e = np.where(ok, (Y - pk) ** 2, np.nan)
    L_[k] = np.nanmean(e, axis=1)[ok.any(axis=1)]
    print(f"{k:12s}{np.nanmean(e):8.4f}{(1 - np.nanmean(e) / base) * 100:8.1f}%")
print("\nDiebold-Mariano (negative = first model better):")
for a, b_ in [("GNN-corr", "M1 linear"), ("GNN-corr", "GNN-none"), ("GNN-corr", "GNN-random"),
              ("GNN-supply", "GNN-none"), ("GNN-none", "M1 linear")]:
    d = L_[a] - L_[b_]
    print(f"  {a:11s} vs {b_:11s} loss diff {d.mean():8.4f}  t {nw_t(d):6.2f}")
passed = all(nw_t(L_["GNN-corr"] - L_[b_]) < -2 for b_ in ["M1 linear", "GNN-none", "GNN-random"])
print(f"\nPre-registered criterion (GNN-corr beats M1, GNN-none and GNN-random, each t < -2): "
      f"{'PASSED' if passed else 'NOT MET'}")
