"""Network momentum: pre-registered tests 1-3 (docs/network_momentum_preregistration.md).

1. Fama-MacBeth (monthly cross-sections, Newey-West 6 lags). Regressors winsorized 1/99% and z-scored each
   month, so a slope is the next-month return per 1 standard deviation of the signal.
   T1: each network signal + own controls (r1, mom, logcap).  T2: econ + learned + industry + own controls.
2. Decile long-short on each signal, equal-weighted, net of 20 bp round trip per leg (40 bp per month).
3. Placebo: T1 slope for each graph vs 200 random graphs with the same degree.
Secondary (does not decide success): large caps, 2005-2014 vs 2015-2025.
"""
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent / "data_nm"
N_PLACEBO, SEED, COST = 200, 0, 0.004
P = pd.read_csv(ROOT / "panel.csv", dtype={"month": str})
P = P.dropna(subset=["ret_next", "r1", "mom", "logcap"])
SIG = {"learned": "sig_learn", "industry": "sig_ind", "economic": "sig_econ"}
OWN = ["r1", "mom", "logcap"]


def zw(x):
    lo, hi = np.nanpercentile(x, [1, 99])
    x = np.clip(x, lo, hi)
    s = np.nanstd(x)
    return (x - np.nanmean(x)) / (s if s > 0 else 1)


def nw_t(x, lags=6):
    x = np.asarray(x); m = x.mean(); e = x - m; n = len(x)
    v = (e @ e) / n + 2 * sum((1 - l / (lags + 1)) * (e[l:] @ e[:-l]) / n for l in range(1, lags + 1))
    return m, m / np.sqrt(v / n)


def fm(df, xcols, key):
    """Mean monthly slope on `key` and NW t."""
    sl = []
    for _, g in df.groupby("month"):
        g = g.dropna(subset=xcols)
        if len(g) < 50:
            continue
        X = np.column_stack([np.ones(len(g))] + [zw(g[c].values) for c in xcols])
        b = np.linalg.lstsq(X, g.ret_next.values, rcond=None)[0]
        sl.append(b[1 + xcols.index(key)])
    return (*nw_t(sl), len(sl))


def deciles(df, col):
    out = []
    for m, g in df.dropna(subset=[col]).groupby("month"):
        if len(g) < 100:
            continue
        q = pd.qcut(g[col].rank(method="first"), 10, labels=False)
        out.append(g.ret_next[q == 9].mean() - g.ret_next[q == 0].mean() - COST)
    x = np.array(out)
    return x.mean(), x.mean() / x.std() * np.sqrt(12), *nw_t(x)[1:2], len(x)


def run_tables(df, label):
    print(f"\n=== {label}: {df.month.nunique()} months, median {df.groupby('month').size().median():.0f} stocks/month")
    print(f"{'T1 (signal + own controls)':34s}{'slope %/sd':>11s}{'NW t':>8s}{'months':>8s}")
    res = {}
    for name, c in SIG.items():
        b, t, n = fm(df, [c] + OWN, c)
        res[name] = (b, t)
        print(f"  {name:32s}{b * 100:11.3f}{t:8.2f}{n:8d}")
    cols = ["sig_econ", "sig_learn", "sig_ind"] + OWN
    print("T2 (economic beyond learned + industry + own):")
    for k in ["sig_econ", "sig_learn", "sig_ind"]:
        b, t, n = fm(df, cols, k)
        print(f"  {k:32s}{b * 100:11.3f}{t:8.2f}{n:8d}")
        if k == "sig_econ":
            res["T2"] = (b, t)
    print(f"{'Decile long-short (net 40 bp/mo)':34s}{'mean %/mo':>11s}{'Sharpe':>8s}{'NW t':>8s}")
    for name, c in SIG.items():
        mu, sh, t, n = deciles(df, c)
        print(f"  {name:32s}{mu * 100:11.2f}{sh:8.2f}{t:8.2f}")
    return res


main = run_tables(P, "MAIN universe (price >= $5, cap > NYSE 10th pct)")

# ---------- placebo: random graphs with the same degree ----------
G = np.load(ROOT / "graphs.npz")
perms, months = G["perms"], list(G["months"])
pi = {p: j for j, p in enumerate(perms)}
P["j"] = P.permno.map(pi)
rng = np.random.default_rng(SEED)
months_used = sorted(P.month.unique())
by_m = {m: g for m, g in P.groupby("month")}
# full month-t returns of every universe stock (neighbors may lack ret_next/mom, so use the raw panel)
RAW = pd.read_csv(ROOT / "panel.csv", dtype={"month": str}, usecols=["month", "permno", "r1", "sic3"])
RAW["j"] = RAW.permno.map(pi)
raw_by_m = {m: g for m, g in RAW.groupby("month")}


def placebo_slopes():
    out = {k: [] for k in SIG}
    for m in months_used:
        g = by_m[m]
        raw = raw_by_m[m]
        rmap = np.full(len(perms), np.nan); rmap[raw.j.values] = raw.r1.values
        uj = raw.j.values
        t = months.index(m)
        # learned: same number of random universe neighbors (10)
        nb = rng.choice(uj, size=(len(g), 10))
        s_learn = np.nanmean(rmap[nb], 1)
        # industry: shuffle SIC-3 labels among universe stocks (keeps group sizes)
        lab = rng.permutation(raw.sic3.values)
        gm = pd.Series(raw.r1.values).groupby(lab).agg(["sum", "count"])
        lab_of = dict(zip(uj, lab))
        L = np.array([lab_of[j] for j in g.j.values])
        s_ = gm.reindex(L)["sum"].values; c_ = gm.reindex(L)["count"].values
        s_ind = np.where(c_ > 1, (s_ - g.r1.values) / np.maximum(c_ - 1, 1), np.nan)
        # economic: relabel universe stocks (keeps every stock's number of links)
        e = G[f"econ_{t}"]
        relab = dict(zip(uj, rng.permutation(uj)))
        if len(e):
            a = np.array([relab[x] for x in e[:, 0]]); b = np.array([relab[x] for x in e[:, 1]])
            src = np.concatenate([a, b]); dst = np.concatenate([b, a])
            num = np.bincount(src, weights=rmap[dst], minlength=len(perms))
            den = np.bincount(src, minlength=len(perms))
            s_econ = np.where(den[g.j.values] > 0, num[g.j.values] / np.maximum(den[g.j.values], 1), np.nan)
        else:
            s_econ = np.full(len(g), np.nan)
        for k, s in [("learned", s_learn), ("industry", s_ind), ("economic", s_econ)]:
            real_ok = g[SIG[k]].notna().values
            h = g[real_ok]
            x = s[real_ok]
            ok = ~np.isnan(x)
            if ok.sum() < 50:
                continue
            X = np.column_stack([np.ones(ok.sum()), zw(x[ok])] + [zw(h[c].values[ok]) for c in OWN])
            out[k].append(np.linalg.lstsq(X, h.ret_next.values[ok], rcond=None)[0][1])
    return {k: np.mean(v) for k, v in out.items()}


print(f"\nPlacebo: T1 slope of each real graph vs {N_PLACEBO} random graphs with the same degree (main universe)")
fake = [placebo_slopes() for _ in range(N_PLACEBO)]
for k in SIG:
    f = np.array([x[k] for x in fake])
    print(f"  {k:10s} real {main[k][0] * 100:7.3f}  random mean {f.mean() * 100:7.3f}  "
          f"95th pct {np.percentile(f, 95) * 100:7.3f}  real beats {np.mean(f < main[k][0]) * 100:5.1f}%  "
          f"(and below 5th pct: {np.mean(f > main[k][0]) * 100:5.1f}%)")

# ---------- secondary ----------
run_tables(P[P.large], "SECONDARY: large caps (cap > NYSE median)")
run_tables(P[P.month < "2015-01"], "SECONDARY: 2005-2014")
run_tables(P[P.month >= "2015-01"], "SECONDARY: 2015-2025")
