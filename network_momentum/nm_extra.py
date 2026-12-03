"""Network momentum follow-ups (requested after tests 1-3; reported as checks, not new primary tests).

A. T2 placebo: the economic slope in T2 (economic + learned + industry + own controls) vs 200 random economic
   graphs with the same degree (learned, industry and controls stay real).
B. Cost check: decile long-short on the economic and industry signals with measured turnover, gross and net
   at 5 / 10 / 20 bp per side (10 / 20 / 40 bp round trip).
"""
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent / "data_nm"
N_PLACEBO, SEED = 200, 1
OWN = ["r1", "mom", "logcap"]
P = pd.read_csv(ROOT / "panel.csv", dtype={"month": str})
RAW = P[["month", "permno", "r1"]].copy()
P = P.dropna(subset=["ret_next", "r1", "mom", "logcap"])
G = np.load(ROOT / "graphs.npz")
perms, months = G["perms"], list(G["months"])
pi = {p: j for j, p in enumerate(perms)}
P["j"], RAW["j"] = P.permno.map(pi), RAW.permno.map(pi)


def zw(x):
    lo, hi = np.nanpercentile(x, [1, 99]); x = np.clip(x, lo, hi); s = np.nanstd(x)
    return (x - np.nanmean(x)) / (s if s > 0 else 1)


def nw_t(x, lags=6):
    x = np.asarray(x); m = x.mean(); e = x - m; n = len(x)
    v = (e @ e) / n + 2 * sum((1 - l / (lags + 1)) * (e[l:] @ e[:-l]) / n for l in range(1, lags + 1))
    return m / np.sqrt(v / n)


T2 = ["sig_econ", "sig_learn", "sig_ind"] + OWN
months_used = sorted(P.month.unique())
by_m = {m: g.dropna(subset=["sig_learn", "sig_ind"]) for m, g in P.groupby("month")}
raw_by_m = {m: g for m, g in RAW.groupby("month")}


def t2_slope(econ_fn):
    sl = []
    for m in months_used:
        g = by_m[m]
        s = econ_fn(m, g)
        ok = ~np.isnan(s)
        if ok.sum() < 50:
            continue
        h = g[ok]
        X = np.column_stack([np.ones(ok.sum()), zw(s[ok])] + [zw(h[c].values) for c in T2[1:]])
        sl.append(np.linalg.lstsq(X, h.ret_next.values, rcond=None)[0][1])
    return np.mean(sl)


real = t2_slope(lambda m, g: g.sig_econ.values)
rng = np.random.default_rng(SEED)


def random_econ(m, g):
    raw = raw_by_m[m]; uj = raw.j.values
    rmap = np.full(len(perms), np.nan); rmap[uj] = raw.r1.values
    e = G[f"econ_{months.index(m)}"]
    if not len(e):
        return np.full(len(g), np.nan)
    lab = np.arange(len(perms)); lab[uj] = rng.permutation(uj)
    a, b = lab[e[:, 0]], lab[e[:, 1]]
    src, dst = np.concatenate([a, b]), np.concatenate([b, a])
    num = np.bincount(src, weights=rmap[dst], minlength=len(perms))
    den = np.bincount(src, minlength=len(perms))
    j = g.j.values
    return np.where(den[j] > 0, num[j] / np.maximum(den[j], 1), np.nan)


fake = np.array([t2_slope(random_econ) for _ in range(N_PLACEBO)])
print("A. T2 placebo (economic beyond learned + industry + own controls)")
print(f"   real slope {real * 100:.3f}%/sd | random mean {fake.mean() * 100:.3f} | 95th pct "
      f"{np.percentile(fake, 95) * 100:.3f} | real beats {np.mean(fake < real) * 100:.1f}% of {N_PLACEBO}")

print("\nB. Decile long-short with measured turnover (main universe, equal-weighted, 2005-2025)")
print(f"{'signal':10s}{'gross %/mo':>11s}{'gross t':>9s}{'turnover/leg':>14s}"
      f"{'net 5bp':>9s}{'net 10bp':>10s}{'net 20bp':>10s}{'  (per side; net Sharpe at 10bp)':s}")
for name, col in [("economic", "sig_econ"), ("industry", "sig_ind")]:
    gross, tl, ts = [], [], []
    prevL = prevS = None
    for m, g in P.dropna(subset=[col]).groupby("month"):
        q = pd.qcut(g[col].rank(method="first"), 10, labels=False)
        L, S = set(g.permno[q == 9]), set(g.permno[q == 0])
        gross.append(g.ret_next[q == 9].mean() - g.ret_next[q == 0].mean())
        tl.append(1.0 if prevL is None else 1 - len(L & prevL) / len(L))
        ts.append(1.0 if prevS is None else 1 - len(S & prevS) / len(S))
        prevL, prevS = L, S
    gross, tau = np.array(gross), (np.array(tl) + np.array(ts)) / 2
    nets = {c: gross - 2 * c * (np.array(tl) + np.array(ts)) for c in (0.0005, 0.001, 0.002)}
    sh10 = nets[0.001].mean() / nets[0.001].std() * np.sqrt(12)
    print(f"{name:10s}{gross.mean() * 100:11.2f}{nw_t(gross):9.2f}{tau.mean() * 100:13.0f}%"
          f"{nets[0.0005].mean() * 100:9.2f}{nets[0.001].mean() * 100:10.2f}{nets[0.002].mean() * 100:10.2f}"
          f"   Sharpe {sh10:.2f}, net t {nw_t(nets[0.001]):.2f}")
    for lo, hi in [("2005", "2014"), ("2015", "2025")]:
        idx = [i for i, m in enumerate(sorted(P.dropna(subset=[col]).month.unique())) if lo <= m[:4] <= hi]
        print(f"   {lo}-{hi}: gross {gross[idx].mean() * 100:.2f}%/mo (t {nw_t(gross[idx]):.2f}), "
              f"net at 10bp {nets[0.001][idx].mean() * 100:.2f}%/mo")
