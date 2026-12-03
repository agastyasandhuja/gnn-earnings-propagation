"""H3: volatility spillover (pre-registered 2026-11-16; last hypothesis in this round).

Target for each announcement of f with an options-implied move:
  y = log(|EAR_f| / implied_move_f)   (> 0: f moved more than its options priced)
Inputs, from partners whose day 0 is in [i-63, i-2] (known before f's day -1 close):
  x_link = mean y_g over supply-linked early reporters (snapshot at start of f's day-0 quarter)
  x_unl  = mean y_g over unlinked early reporters in the same groups (same-group control)
Primary test (2018+): OLS y = a + b_link x_link + b_unl x_unl; b_link t-stat and within-group placebo.
Positive b_link would mean options underprice graph spillover of earnings surprises.
Walk-forward check (2019-2025): out-of-sample R2 of the model vs the same model without x_link.
"""
import numpy as np, pandas as pd
import config as C
from common import data

G = C.GROUP
o = pd.read_csv(data("options_surprise.csv"), dtype={"day0": str}).dropna(subset=["implied_move", "ear"])
o = o[o.ear != 0]
o["y"] = np.log(o.ear.abs() / o.implied_move)
p = pd.read_csv(data("panel.csv"), dtype={"day0": str})[["ticker", "day0", "cal_quarter"]]
o = o.merge(p, on=["ticker", "day0"])
dates = np.array(sorted(pd.read_csv(C.RAW / "bench_spy.csv", dtype={"date": str}).date))
o["i0"] = np.searchsorted(dates, np.array(o.day0, dtype=str))
o = o.sort_values("i0").reset_index(drop=True)
snap = pd.read_csv(data("snapshots.csv"))
S = {}
for q, a, b in snap[snap.edge_type == "supplies"][["quarter", "src", "dst"]].itertuples(index=False):
    S.setdefault(q, set()).update({(a, b), (b, a)})
by = {t: g[["i0", "y"]].values for t, g in o.groupby("ticker")}


def feats(Sx):
    rows = []
    for r in o.itertuples():
        L = Sx.get(r.cal_quarter, set())
        lk, unl = [], {}
        for g, arr in by.items():
            if g == r.ticker:
                continue
            m = arr[(arr[:, 0] >= r.i0 - 63) & (arr[:, 0] <= r.i0 - 2)]
            if len(m) == 0:
                continue
            if (r.ticker, g) in L:
                lk.append((g, m[-1, 1]))
            else:
                unl.setdefault(G[g], []).append(m[-1, 1])
        ctrl = [np.mean(unl[G[g]]) for g, _ in lk if G[g] in unl]
        if lk and ctrl:
            rows.append((r.ticker, r.day0, r.y, np.mean([v for _, v in lk]), np.mean(ctrl)))
    return pd.DataFrame(rows, columns=["firm", "day0", "y", "x_link", "x_unl"])


def fit(df):
    X = np.column_stack([np.ones(len(df)), df.x_link, df.x_unl])
    b = np.linalg.lstsq(X, df.y.values, rcond=None)[0]
    res = df.y.values - X @ b
    se = np.sqrt(np.diag(np.linalg.inv(X.T @ X)) * (res @ res) / (len(df) - 3))
    return b, b / se


real = feats(S)
test = real[real.day0 >= C.TEST_START]
b, t = fit(test)
cols = sorted(by)
rng = np.random.default_rng(C.SEED)
fake = []
for _ in range(C.N_PLACEBO):
    m = {}
    for g in set(G.values()):
        mem = [c for c in cols if G[c] == g]
        m.update(zip(mem, rng.permutation(mem)))
    f = feats({q: {(m.get(a, a), m.get(c, c)) for a, c in s} for q, s in S.items()})
    fake.append(fit(f[f.day0 >= C.TEST_START])[0][1])
fake = np.array(fake)
print(f"H3: does f move more than its options priced when linked partners recently did? {C.TEST_START[:4]}+")
print(f"announcements: {len(test)}  (mean y = {test.y.mean():.2f}; y>0 share {np.mean(test.y > 0) * 100:.0f}%)\n")
print(f"  b_link = {b[1]:.3f} (t {t[1]:.2f})   b_unl = {b[2]:.3f} (t {t[2]:.2f})")
print(f"  placebo: real b_link beats {np.mean(fake < b[1]) * 100:.1f}% of {C.N_PLACEBO} random graphs "
      f"(2.5th/97.5th {np.percentile(fake, 2.5):.3f} / {np.percentile(fake, 97.5):.3f})")
P = []
for Y in range(2019, 2026):
    tr, te = real[real.day0 < f"{Y - 1}-12-20"], real[real.day0.str[:4] == str(Y)].copy()
    if len(te) == 0:
        continue
    bl, _ = fit(tr)
    bu = np.linalg.lstsq(np.column_stack([np.ones(len(tr)), tr.x_unl]), tr.y.values, rcond=None)[0]
    te["pf"] = bl[0] + bl[1] * te.x_link + bl[2] * te.x_unl
    te["pu"] = bu[0] + bu[1] * te.x_unl
    te["p0"] = tr.y.mean()
    P.append(te)
P = pd.concat(P)
sse = lambda c: ((P.y - P[c]) ** 2).sum()
print(f"\nWalk-forward 2019-2025 ({len(P)} announcements), R2 vs predicting the past mean:")
print(f"  with linked partners: {(1 - sse('pf') / sse('p0')) * 100:.2f}%   unlinked only: {(1 - sse('pu') / sse('p0')) * 100:.2f}%")
