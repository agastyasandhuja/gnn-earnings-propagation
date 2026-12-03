"""New problem: does a graph help forecast volatility? (pre-registered 2026-11-16, before any results)

Target: y = log realized variance over the NEXT 5 trading days, from daily returns:
        log(mean(r^2 over t+1..t+5) + 1e-6), every 5th trading day (non-overlapping), each firm.
Own HAR inputs at t (known at the close of t): log of mean r^2 over the last 1, 5, 22 days.
Models (pooled OLS, firm intercepts), all walk-forward by year 2019-2025, trained only on
samples whose target window ended before the test year:
  M0 HAR        own inputs
  M1 +market    + the same three inputs averaged over all other firms
  M2 +corr      M1 + the three inputs averaged over the 5 most correlated firms
                (daily-return correlation over the past 252 days, recomputed at each t)   <- PRIMARY
  M3 +random    M1 + averages over 5 random other firms (control: is it just "averaging 5 firms"?)
  M4 +supply    M1 + averages over supply-chain partners (snapshot at start of t's quarter;
                market value used when a firm has no partners)                           <- secondary
Loss: squared error of y. Diebold-Mariano: each sample date, average the loss difference across
firms; t-stat of the mean with Newey-West (4 lags).
Pre-registered success: M2 beats M1 with DM t < -2 AND beats M3 with DM t < -2.
Only if that passes do we build a GNN and compare it on the same splits.
"""
import numpy as np, pandas as pd
import config as C
from common import data, ids, raw

EPS, K, H = 1e-6, 5, 5
m = ids().drop_duplicates("ticker")
dsf = pd.read_csv(raw("dsf_v2.csv"), dtype={"date": str})
dsf = dsf[dsf.permno.isin(m.permno)]
Rt = dsf.pivot_table(index="date", columns="permno", values="ret").rename(columns=dict(zip(m.permno, m.ticker)))
Rt = Rt[sorted(Rt.columns)].sort_index()
dates, cols, R = np.array(Rt.index), list(Rt.columns), Rt.values
N = len(cols)
R2 = R ** 2


def trail_mean(X, w):
    c = np.nancumsum(np.nan_to_num(X), axis=0)
    n = np.cumsum(~np.isnan(X), axis=0)
    s = c.copy(); s[w:] -= c[:-w]
    k = n.copy(); k[w:] -= n[:-w]
    out = s / np.where(k > 0, k, np.nan)
    out[k < max(1, w // 2)] = np.nan
    return out


L1, L5, L22 = [np.log(trail_mean(R2, w) + EPS) for w in (1, 5, 22)]
fwd = np.full_like(R2, np.nan)
fwd[:-H] = trail_mean(R2, H)[H:]          # mean r^2 over t+1..t+5
Y = np.log(fwd + EPS)

snap = pd.read_csv(data("snapshots.csv"))
S = {}
for q, a, b in snap[snap.edge_type == "supplies"][["quarter", "src", "dst"]].itertuples(index=False):
    S.setdefault(q, set()).update({(a, b), (b, a)})
ci = {c: j for j, c in enumerate(cols)}
rng = np.random.default_rng(C.SEED)

rows = []
for t in range(252, len(dates) - H, 5):
    win = R[t - 251:t + 1]
    corr = pd.DataFrame(win).corr(min_periods=120).values
    np.fill_diagonal(corr, -np.inf)
    corr = np.nan_to_num(corr, nan=-np.inf)
    q = f"{dates[t][:4]}Q{(int(dates[t][5:7]) - 1) // 3 + 1}"
    own = np.column_stack([L1[t], L5[t], L22[t]])
    for j in range(N):
        if np.isnan(Y[t, j]) or np.isnan(own[j]).any():
            continue
        others = [k for k in range(N) if k != j and not np.isnan(own[k]).any()]
        if len(others) < K:
            continue
        mk = own[others].mean(axis=0)
        top = [k for k in np.argsort(-corr[j]) if k in others][:K]
        rnd = list(rng.choice(others, K, replace=False))
        sup = [ci[g] for g in cols if (cols[j], g) in S.get(q, set()) and ci[g] in others]
        rows.append((dates[t], cols[j], Y[t, j], *own[j], *mk, *own[top].mean(axis=0),
                     *own[rnd].mean(axis=0), *(own[sup].mean(axis=0) if sup else mk), len(sup)))
F = ["l1", "l5", "l22"]
df = pd.DataFrame(rows, columns=["date", "firm", "y", *F, *[f"mkt_{f}" for f in F], *[f"cor_{f}" for f in F],
                                 *[f"rnd_{f}" for f in F], *[f"sup_{f}" for f in F], "n_sup"])
df.to_csv(data("vol_panel.csv"), index=False)

MODELS = {
    "M0 HAR": F,
    "M1 +market": F + [f"mkt_{f}" for f in F],
    "M2 +corr graph": F + [f"mkt_{f}" for f in F] + [f"cor_{f}" for f in F],
    "M3 +random graph": F + [f"mkt_{f}" for f in F] + [f"rnd_{f}" for f in F],
    "M4 +supply graph": F + [f"mkt_{f}" for f in F] + [f"sup_{f}" for f in F],
}
dummies = pd.get_dummies(df.firm).astype(float).values
idx = {d: i for i, d in enumerate(dates)}
df["end"] = [dates[min(idx[d] + H, len(dates) - 1)] for d in df.date]
YEARS = list(range(2019, 2026))
pred = {k: np.full(len(df), np.nan) for k in MODELS}
for Y_ in YEARS:
    tr = (df.end < f"{Y_}-01-01").values
    te = (df.date.str[:4] == str(Y_)).values
    for k, fs in MODELS.items():
        X = np.column_stack([df[fs].values, dummies])
        b = np.linalg.lstsq(X[tr], df.y.values[tr], rcond=None)[0]
        pred[k][te] = X[te] @ b
ok = ~np.isnan(pred["M0 HAR"])
T = df[ok].copy()
for k in MODELS:
    T[k] = (T.y - pred[k][ok]) ** 2


def nw_t_raw(d, lags=4):
    m_ = d.mean(); x = d - m_; n = len(x)
    v = (x @ x) / n + 2 * sum((1 - l / (lags + 1)) * (x[l:] @ x[:-l]) / n for l in range(1, lags + 1))
    return m_ / np.sqrt(v / n)


print(f"Volatility forecasting, next-5-day log realized variance, walk-forward {YEARS[0]}-{YEARS[-1]}")
print(f"samples: {len(T)} firm-weeks, {T.date.nunique()} weeks, {T.firm.nunique()} firms; "
      f"firms with supply partners: {np.mean(df.n_sup > 0) * 100:.0f}% of rows\n")
base = ((T.y - T.y.mean()) ** 2).mean()   # out-of-sample R2 vs the test-period variance
print(f"{'model':20s}{'MSE':>8s}{'R2 (out-of-sample)':>19s}")
for k in MODELS:
    print(f"{k:20s}{T[k].mean():8.4f}{(1 - T[k].mean() / base) * 100:18.1f}%")
print("\nDiebold-Mariano (negative = first model better), weekly cross-section average loss, NW(4):")
for a, b in [("M1 +market", "M0 HAR"), ("M2 +corr graph", "M1 +market"), ("M2 +corr graph", "M3 +random graph"),
             ("M3 +random graph", "M1 +market"), ("M4 +supply graph", "M1 +market")]:
    d = T.groupby("date")[a].mean() - T.groupby("date")[b].mean()
    print(f"  {a:18s} vs {b:18s} loss diff {d.mean():8.4f}  t {nw_t_raw(d.values):6.2f}")
print("\nBy year, MSE (M1 market / M2 corr graph):  " + "  ".join(
    f"{y}:{g['M1 +market'].mean():.3f}/{g['M2 +corr graph'].mean():.3f}" for y, g in T.groupby(T.date.str[:4])))
