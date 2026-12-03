"""Round-2 alpha tests (pre-registered in docs/alpha_round2_preregistration.md) -> data_nm/round2.txt
A: volatility-managed GNN long-short.  B: directional customer-to-supplier signal (Fama-MacBeth)."""
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent / "data_nm"
F6 = ["mktrf", "smb", "hml", "rmw", "cma", "umd"]
ff = pd.read_csv(ROOT / "raw" / "ff.csv", dtype={"date": str}); ff["m"] = ff.date.str[:7]; ff = ff.set_index("m")


def nw(y, X, lags=6):
    X = np.column_stack([np.ones(len(y)), X]); b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ b
    XtX = np.linalg.inv(X.T @ X); S = (X * e[:, None]).T @ (X * e[:, None])
    for l in range(1, lags + 1):
        G = (X[l:] * e[l:, None]).T @ (X[:-l] * e[:-l, None]); S += (1 - l / (lags + 1)) * (G + G.T)
    return b, b / np.sqrt(np.diag(XtX @ S @ XtX))


def nw_mean_t(x, lags=6):
    x = np.asarray(x); m = x.mean(); e = x - m; n = len(x)
    v = (e @ e) / n + 2 * sum((1 - l / (lags + 1)) * (e[l:] @ e[:-l]) / n for l in range(1, lags + 1))
    return m, m / np.sqrt(v / n)


out = []
# ---------------- Test A ----------------
S = pd.read_csv(ROOT / "portfolio_series.csv", index_col=0); S.index = S.index.astype(str)
base = S["LS GNN v2"].dropna()
rows, prev_scale = [], None
for i, m in enumerate(base.index):
    past = base.iloc[max(0, i - 6):i]
    scale = 1.0 if len(past) < 6 else min(2.0, 0.10 / (past.std() * np.sqrt(12)))
    # extra trading from changing exposure: |scale change| x 2 legs (gross 2), at 10 bp
    extra = 0.0 if prev_scale is None else abs(scale - prev_scale) * 2 * 0.001
    rows.append((m, scale * base.iloc[i] - extra, scale)); prev_scale = scale
A = pd.DataFrame(rows, columns=["m", "net", "scale"]).set_index("m")
fac = ff.reindex(A.index)[F6].fillna(0).values
bA, tA = nw(A.net.values, fac); b0, t0 = nw(base.values, ff.reindex(base.index)[F6].fillna(0).values)
dd = lambda r: ((1 + r).cumprod() / (1 + r).cumprod().cummax() - 1).min()
out.append("TEST A: volatility-managed GNN long-short (target 10% vol, 6-month lookback, cap 2x)")
out.append(f"   original : net {base.mean() * 100:.2f}%/mo, Sharpe {base.mean() / base.std() * np.sqrt(12):.2f}, max DD {dd(base) * 100:.0f}%, "
           f"alpha {b0[0] * 100:.2f}%/mo t {t0[0]:.2f}")
out.append(f"   managed  : net {A.net.mean() * 100:.2f}%/mo, Sharpe {A.net.mean() / A.net.std() * np.sqrt(12):.2f}, max DD {dd(A.net) * 100:.0f}%, "
           f"alpha {bA[0] * 100:.2f}%/mo t {tA[0]:.2f}; average scale {A.scale.mean():.2f}")

# ---------------- Test B ----------------
P = pd.read_csv(ROOT / "panel.csv", dtype={"month": str})
idx = pd.read_csv(ROOT / "v2" / "index.csv", dtype={"month": str})


def zw(x):
    lo, hi = np.nanpercentile(x, [1, 99]); x = np.clip(x, lo, hi); s = np.nanstd(x)
    return (x - np.nanmean(x)) / (s if s > 0 else 1)


res = {"customer": [], "supplier": []}
for m, g in P.groupby("month", sort=True):
    z = np.load(ROOT / "v2" / f"m{m}.npz")
    assert (z["permno"] == g.permno.values).all()
    r1 = g.r1.values
    for rel in ["customer", "supplier"]:
        src, dst, w = z[f"rel_{rel}_src"], z[f"rel_{rel}_dst"], z[f"rel_{rel}_w"]
        n = len(g)
        num = np.bincount(dst, weights=w * np.nan_to_num(r1[src]), minlength=n)
        den = np.bincount(dst, weights=w * ~np.isnan(r1[src]), minlength=n)
        sig = np.where(den > 0, num / np.maximum(den, 1e-9), np.nan)
        d = pd.DataFrame({"y": g.ret_next.values, "sig": sig, "r1": r1, "mom": g.mom.values, "logcap": g.logcap.values,
                          "ind": g.sig_ind.values}).dropna()
        if len(d) < 50:
            continue
        X = np.column_stack([np.ones(len(d))] + [zw(d[c].values) for c in ["sig", "r1", "mom", "logcap", "ind"]])
        res[rel].append(np.linalg.lstsq(X, d.y.values, rcond=None)[0][1])
out.append("\nTEST B: directional signal, Fama-MacBeth (controls: own reversal, momentum, size, industry signal)")
tB = {}
for rel in ["customer", "supplier"]:
    mB, t_ = nw_mean_t(res[rel]); tB[rel] = t_
    lab = "customers' returns -> stock (PRIMARY)" if rel == "customer" else "suppliers' returns -> stock (secondary)"
    out.append(f"   {lab:40s} slope {mB * 100:.3f}%/sd  NW t {t_:.2f}  months {len(res[rel])}")

# ---------------- Holm ----------------
ts = {"A": tA[0], "B": tB["customer"]}
order = sorted(ts, key=lambda k: -ts[k]); bars = [2.24, 1.96]
passed = {}
ok = True
for k, bar in zip(order, bars):
    ok = ok and ts[k] > bar; passed[k] = ok
out.append("\nHolm-adjusted decision (best test needs t > 2.24, second t > 1.96 if the first passed):")
for k in ["A", "B"]:
    out.append(f"   Test {k}: t {ts[k]:.2f} -> {'MET' if passed[k] else 'NOT MET'}")
txt = "\n".join(out); print(txt); open(ROOT / "round2.txt", "w").write(txt + "\n")
A.to_csv(ROOT / "round2_volmanaged.csv")
