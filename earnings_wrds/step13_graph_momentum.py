"""H2: monthly network momentum (pre-registered 2026-11-16). The original Cohen & Frazzini form.

Question: does a firm's NEXT-month abnormal return follow THIS month's abnormal return of its
supply-chain partners, beyond what same-group unlinked firms did?
  r_f(m)   = sum of daily abnormal returns (vs SPY) of firm f in calendar month m
  x_link   = mean r_g(m) over firms g supply-linked to f (snapshot at the start of m's quarter)
  x_unl    = mean r_g(m) over unlinked firms in the same groups as f's linked firms
  signal   = x_link - x_unl
Primary test (Fama-MacBeth, months 2018-01..2025-11 predicting the next month):
  each month, cross-sectional OLS of r_f(m+1) on signal_f(m) (plus own r_f(m) as a control);
  report the mean slope, its t-stat across months, and a within-group placebo percentile.
Trading test: each month, long the top third of firms by signal, short the bottom third, hold
next month (market-neutral by construction); 10 bp per side per position, every month.
"""
import numpy as np, pandas as pd
import config as C
from common import abnormal_returns, data

G = C.GROUP
ar = abnormal_returns()
months = pd.Series(ar.dates).str[:7].values
M = sorted(set(months))
cols = ar.cols
R = np.array([np.nansum(ar.A[months == m], axis=0) for m in M])          # month x firm
obs = np.array([(~np.isnan(ar.A[months == m])).sum(axis=0) >= 15 for m in M])  # enough days traded
R[~obs] = np.nan

snap = pd.read_csv(data("snapshots.csv"))
S = {}
for q, a, b in snap[snap.edge_type == "supplies"][["quarter", "src", "dst"]].itertuples(index=False):
    S.setdefault(q, set()).update({(a, b), (b, a)})
qof = lambda m: f"{m[:4]}Q{(int(m[5:7]) - 1) // 3 + 1}"
ci = {c: j for j, c in enumerate(cols)}


def signals(Sx):
    sig = np.full(R.shape, np.nan)
    for t, m in enumerate(M):
        L = Sx.get(qof(m), set())
        r = R[t]
        for f in cols:
            j = ci[f]
            if np.isnan(r[j]):
                continue
            lk = [g for g in cols if g != f and (f, g) in L and not np.isnan(r[ci[g]])]
            if not lk:
                continue
            ctrl = []
            for g in lk:
                u = [r[ci[h]] for h in cols if h not in (f, g) and G[h] == G[g] and (f, h) not in L
                     and not np.isnan(r[ci[h]])]
                if u:
                    ctrl.append(np.mean(u))
            if ctrl:
                sig[t, j] = np.mean([r[ci[g]] for g in lk]) - np.mean(ctrl)
    return sig


T = [t for t, m in enumerate(M[:-1]) if m >= C.TEST_START[:7]]


def fama_macbeth(sig):
    sl = []
    for t in T:
        y, x, own = R[t + 1], sig[t], R[t]
        ok = ~np.isnan(y) & ~np.isnan(x) & ~np.isnan(own)
        if ok.sum() < 10:
            continue
        X = np.column_stack([np.ones(ok.sum()), x[ok], own[ok]])
        sl.append(np.linalg.lstsq(X, y[ok], rcond=None)[0][1])
    sl = np.array(sl)
    return sl.mean(), sl.mean() / sl.std(ddof=1) * np.sqrt(len(sl)), len(sl)


real = signals(S)
b, t, n = fama_macbeth(real)
rng = np.random.default_rng(C.SEED)
fake = []
for _ in range(C.N_PLACEBO):
    m = {}
    for g in set(G.values()):
        mem = [c for c in cols if G[c] == g]
        m.update(zip(mem, rng.permutation(mem)))
    fake.append(fama_macbeth(signals({q: {(m[a], m[c]) for a, c in s if a in m and c in m} for q, s in S.items()}))[0])
fake = np.array(fake)

print(f"H2: next-month abnormal return on partners' this-month return (minus same-group unlinked)")
print(f"Fama-MacBeth over {n} months ({M[T[0]]} -> {M[T[-1] + 1]}), firms with >= 1 link per month: "
      f"{np.mean([np.sum(~np.isnan(real[t])) for t in T]):.1f} on average\n")
print(f"  mean slope {b:.3f}  (t {t:.2f})")
print(f"  placebo: real slope beats {np.mean(fake < b) * 100:.1f}% of {C.N_PLACEBO} random graphs "
      f"(random 2.5th/97.5th pct {np.percentile(fake, 2.5):.3f} / {np.percentile(fake, 97.5):.3f})")

# long-short terciles
ls = []
for t_ in T:
    x, y = real[t_], R[t_ + 1]
    ok = ~np.isnan(x) & ~np.isnan(y)
    if ok.sum() < 9:
        continue
    xs, ys = x[ok], y[ok]
    lo, hi = np.quantile(xs, [1 / 3, 2 / 3])
    ls.append((M[t_ + 1], ys[xs >= hi].mean() - ys[xs <= lo].mean() - 4 * 0.001))
ls = pd.DataFrame(ls, columns=["month", "ret"]).set_index("month").ret
print(f"\nLong top third / short bottom third, next month, net of costs: {len(ls)} months")
print(f"  mean {ls.mean() * 100:.2f}%/month, Sharpe {ls.mean() / ls.std() * np.sqrt(12):.2f}, "
      f"t {ls.mean() / ls.std() * np.sqrt(len(ls)):.2f}, hit rate {(ls > 0).mean() * 100:.0f}%")
print("  by year: " + "  ".join(f"{y}:{v * 100:.1f}%" for y, v in ls.groupby(ls.index.str[:4]).sum().items()) + " (sum of monthly)")
