"""H1: information transfer from early reporters to late reporters (pre-registered 2026-11-16).

Question: when firm f reports, is its own earnings-day reaction (EAR, days 0-1) predicted by the
reactions of its supply-chain partners that already reported earlier in the same season?
Literature: Thomas & Zhang (2008) find late reporters' reactions are NEGATIVELY related to early
reporters' (investors overreact to the early news). Test is two-sided.

For each announcement of f (day 0 at index i):
  partners' news = each other firm's most recent EAR with its day 0 in [i-63, i-2]
                   (fully known by the close of f's day -1, within ~one quarter)
  x_link = mean EAR of those that are supply-linked to f (snapshot at start of f's day-0 quarter)
  x_unl  = mean EAR of unlinked ones in the same groups as the linked ones (same-group control)
Primary test (2018+, announcements with >= 1 linked early reporter):
  OLS  EAR_f = a + b_link * x_link + b_unl * x_unl ; report b_link, t, within-group placebo percentile.
Trading test (walk-forward, 2019-2025): fit on past years; at the close of f's day -1 take
  sign(b_link * x_link + b_unl * x_unl) (no intercept, to avoid a pure long bias); hold days 0-1;
  abnormal vs SPY; 10 bp per side. Compared with the same model without x_link.
"""
import numpy as np, pandas as pd
import config as C
from common import abnormal_returns, backtest, data, ols

G = C.GROUP
ar = abnormal_returns()
d = ar.dates
p = pd.read_csv(data("panel.csv"), dtype={"day0": str}).dropna(subset=["ear"])
p["i0"] = np.searchsorted(d, np.array(p.day0, dtype=str))
p = p.sort_values("i0").reset_index(drop=True)
snap = pd.read_csv(data("snapshots.csv"))
S = {}
for q, a, b in snap[snap.edge_type == "supplies"][["quarter", "src", "dst"]].itertuples(index=False):
    S.setdefault(q, set()).update({(a, b), (b, a)})

by_firm = {t: g[["i0", "ear"]].values for t, g in p.groupby("ticker")}


def features(linkset_for):
    rows = []
    for r in p.itertuples():
        L = linkset_for(r.cal_quarter)
        lk, unl = [], {}
        for g, arr in by_firm.items():
            if g == r.ticker:
                continue
            m = arr[(arr[:, 0] >= r.i0 - 63) & (arr[:, 0] <= r.i0 - 2)]
            if len(m) == 0:
                continue
            e = m[-1, 1]
            if (r.ticker, g) in L:
                lk.append((g, e))
            else:
                unl.setdefault(G[g], []).append(e)
        if not lk:
            continue
        ctrl = [np.mean(unl[G[g]]) for g, _ in lk if G[g] in unl]
        if not ctrl:
            continue
        rows.append((r.ticker, r.day0, r.i0, r.ear, np.mean([e for _, e in lk]), np.mean(ctrl), len(lk)))
    return pd.DataFrame(rows, columns=["firm", "day0", "i0", "y", "x_link", "x_unl", "n_link"])


def fit(df):
    X = np.column_stack([np.ones(len(df)), df.x_link, df.x_unl])
    b, *_ = np.linalg.lstsq(X, df.y.values, rcond=None)
    res = df.y.values - X @ b
    se = np.sqrt(np.diag(np.linalg.inv(X.T @ X)) * (res @ res) / (len(df) - 3))
    return b, b / se


real = features(lambda q: S.get(q, set()))
test = real[real.day0 >= C.TEST_START]
b, t = fit(test)
cols = sorted(set(p.ticker))
rng = np.random.default_rng(C.SEED)
fake = []
for _ in range(C.N_PLACEBO):
    m = {}
    for g in set(G.values()):
        mem = [c for c in cols if G[c] == g]
        m.update(zip(mem, rng.permutation(mem)))
    Sp = {q: {(m.get(a, a), m.get(c, c)) for a, c in s} for q, s in S.items()}
    f = features(lambda q: Sp.get(q, set()))
    fake.append(fit(f[f.day0 >= C.TEST_START])[0][1])
fake = np.array(fake)

print(f"H1: late reporter's EAR on early linked partners' EAR, {C.TEST_START[:4]} onward")
print(f"announcements with >= 1 linked early reporter: {len(test)} (median linked early reporters: {test.n_link.median():.0f})\n")
print(f"  b_link = {b[1]:.3f}  (t {t[1]:.2f})   b_unl = {b[2]:.3f}  (t {t[2]:.2f})")
print(f"  placebo: real b_link beats {np.mean(fake < b[1]) * 100:.1f}% of {C.N_PLACEBO} random graphs "
      f"(random 2.5th/97.5th pct {np.percentile(fake, 2.5):.3f} / {np.percentile(fake, 97.5):.3f})")
for name, sub in [("chip firm reporting", test[test.firm.map(G) == "semi"]),
                  ("customer reporting", test[test.firm.map(G) == "customer"]),
                  ("small supplier reporting", test[test.firm.map(G) == "small"])]:
    bb, tt = fit(sub)
    print(f"  {name:26s} n={len(sub):4d}  b_link {bb[1]:7.3f} (t {tt[1]:5.2f})")

# walk-forward trading test
YEARS = list(range(2019, 2026))
tr_all = []
for Y in YEARS:
    tr = real[real.day0 < f"{Y - 1}-12-20"]          # train events whose EAR ended before Y
    te = real[real.day0.str[:4] == str(Y)].copy()
    bl, _ = fit(tr)
    X0 = np.column_stack([np.ones(len(tr)), tr.x_unl])
    bu = np.linalg.lstsq(X0, tr.y.values, rcond=None)[0]
    te["s_full"] = np.sign(bl[1] * te.x_link + bl[2] * te.x_unl)
    te["s_unl"] = np.sign(bu[1] * te.x_unl)
    te["b_link_train"] = bl[1]
    tr_all.append(te)
T = pd.concat(tr_all).rename(columns={"firm": "firm"})
print("\n  b_link estimated on past data, by test year: " +
      "  ".join(f"{y}:{v:.2f}" for y, v in T.groupby(T.day0.str[:4]).b_link_train.first().items()))
W = (0, 1)
print("\nTrading test, hold the reporter over its own days 0-1 (abnormal vs SPY, 10bp/side)")
backtest(ar, T.assign(sign=T.s_full), "Model with linked partners' news", YEARS, W, 0.001)
backtest(ar, T.assign(sign=T.s_unl), "Model with unlinked news only (control)", YEARS, W, 0.001)
