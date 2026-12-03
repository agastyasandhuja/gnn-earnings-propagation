"""Does the HAR + market volatility forecast add information beyond options-implied vol?
(Plan item, specified before running: compare M1 from step16 with the options market's forecast.)

IV feature: log(iv30^2 / 252) on day t (30-day ATM implied variance per day; known at t).
Models (pooled OLS, firm intercepts, walk-forward by year 2019-2025, same target as step16):
  IV        log implied variance only
  IV+HAR    + own HAR inputs
  IV+M1     + own HAR inputs + market averages
DM test as in step16. A significant IV+M1 < IV means the options market under-uses this information.
"""
import numpy as np, pandas as pd
from common import data, ids, raw

df = pd.read_csv(data("vol_panel.csv"), dtype={"date": str})
iv = pd.read_csv(raw("ivol.csv"), dtype={"date": str})
iv = iv.merge(ids().drop_duplicates("ticker")[["ticker", "permno"]], on="permno")
df = df.merge(iv[["ticker", "date", "iv30"]].rename(columns={"ticker": "firm"}), on=["firm", "date"])
df["liv"] = np.log(df.iv30 ** 2 / 252)
F = ["l1", "l5", "l22"]
MODELS = {"IV": ["liv"], "IV+HAR": ["liv"] + F, "IV+M1": ["liv"] + F + [f"mkt_{f}" for f in F]}
dates = np.array(sorted(pd.read_csv(raw("bench_spy.csv"), dtype={"date": str}).date))
idx = {d: i for i, d in enumerate(dates)}
df["end"] = [dates[min(idx[d] + 5, len(dates) - 1)] for d in df.date]
dummies = pd.get_dummies(df.firm).astype(float).values
pred = {k: np.full(len(df), np.nan) for k in MODELS}
for Y in range(2019, 2026):
    tr, te = (df.end < f"{Y}-01-01").values, (df.date.str[:4] == str(Y)).values
    if te.sum() == 0:
        continue
    for k, fs in MODELS.items():
        X = np.column_stack([df[fs].values, dummies])
        pred[k][te] = X[te] @ np.linalg.lstsq(X[tr], df.y.values[tr], rcond=None)[0]
ok = ~np.isnan(pred["IV"])
T = df[ok].copy()
for k in MODELS:
    T[k] = (T.y - pred[k][ok]) ** 2


def nw_t(d, lags=4):
    m = d.mean(); x = d - m; n = len(x)
    v = (x @ x) / n + 2 * sum((1 - l / (lags + 1)) * (x[l:] @ x[:-l]) / n for l in range(1, lags + 1))
    return m / np.sqrt(v / n)


base = ((T.y - T.y.mean()) ** 2).mean()
print(f"Options-implied vs HAR+market, walk-forward 2019-{T.date.max()[:7]}: {len(T)} firm-weeks\n")
for k in MODELS:
    print(f"  {k:8s} MSE {T[k].mean():.4f}  out-of-sample R2 {(1 - T[k].mean() / base) * 100:5.1f}%")
for a, b in [("IV+HAR", "IV"), ("IV+M1", "IV"), ("IV+M1", "IV+HAR")]:
    d = (T.groupby("date")[a].mean() - T.groupby("date")[b].mean()).values
    print(f"  DM {a:7s} vs {b:7s}: loss diff {d.mean():8.4f}  t {nw_t(d):6.2f}")
