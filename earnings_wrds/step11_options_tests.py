"""Do the main tests change when surprise = EAR / options-implied move (sue_opt)?

Pre-specified, each run with the old surprise (EAR) and sue_opt on the SAME announcements
(those with an implied move), so any difference is not from losing events:
  1. same-group control test (as step7) for all links and chip-chip, within-group placebo
  2. walk-forward model (as step10): do link terms add out-of-sample R2?
  3. backtest: linked firms, only announcements with |sue_opt| > 1 (moved more than options priced),
     follow the sign; unlinked firms as control
sue_opt is winsorized at the 1st/99th percentile.
"""
import numpy as np, pandas as pd
import config as C
from common import abnormal_returns, backtest, data, intervals, ols, supply_links, window_sum

G = C.GROUP
ar = abnormal_returns()
A, cols, ci, d = ar.A, ar.cols, ar.ci, ar.dates
W = C.DRIFT_LONG

o = pd.read_csv(data("options_surprise.csv"), dtype={"day0": str}).dropna(subset=["sue_opt"])
lo, hi = o.sue_opt.quantile([0.01, 0.99])
o["sue"] = o.sue_opt.clip(lo, hi)
o = o[o.day0 >= C.TEST_START]
o["i0"] = np.searchsorted(d, np.array(o.day0, dtype=str))
o = o[o.i0 + W[1] < len(d)]

# ---------- 1. same-group control ----------
EV = []
for r in o.itertuples():
    car = {f: window_sum(A, r.i0, W, ci[f]) for f in cols if f != r.ticker}
    EV.append((r.ticker, r.day0, r.ear, r.sue, {f: v for f, v in car.items() if not np.isnan(v)}))
sc = supply_links()
links = list(zip(sc.sup, sc.cus, sc.start_, sc.end_))
TESTS = {"all links": lambda a, f: True, "chip-chip": lambda a, f: G[a] == G[f] == "semi"}


def run(iv):
    res = {k: ([], [], []) for k in TESTS}
    for a, day, ear, sue, car in EV:
        linked, unl = [], {}
        for f, v in car.items():
            if any(s <= day <= t for s, t in iv.get((f, a), [])) or any(s <= day <= t for s, t in iv.get((a, f), [])):
                linked.append((f, v))
            else:
                unl.setdefault(G[f], []).append(v)
        base = {g: np.mean(v) for g, v in unl.items()}
        for k, fn in TESTS.items():
            df = [v - base[G[f]] for f, v in linked if G[f] in base and fn(a, f)]
            if df:
                res[k][0].append(ear); res[k][1].append(sue); res[k][2].append(np.mean(df))
    return {k: {"ear": ols(x0, y), "sue_opt": ols(x1, y), "n": len(y)} for k, (x0, x1, y) in res.items()}


def perm(rng):
    m = {}
    for g in set(G.values()):
        mem = [c for c in cols if G[c] == g]
        m.update(zip(mem, rng.permutation(mem)))
    return intervals((m[s], m[c], st, en) for s, c, st, en in links)


real = run(intervals(links))
rng = np.random.default_rng(C.SEED)
fake = [run(perm(rng)) for _ in range(C.N_PLACEBO)]
print(f"1. Same-group control, days {W[0]}-{W[1]}, {o.day0.min()} to {o.day0.max()}, "
      f"announcements with an implied move: {len(EV)}\n")
print(f"{'test':12s}{'surprise':>10s}{'events':>8s}{'slope':>9s}{'t':>7s}{'placebo pct':>13s}")
for k in TESTS:
    for x in ["ear", "sue_opt"]:
        b, t = real[k][x]
        fb = np.array([f[k][x][0] for f in fake])
        print(f"{k:12s}{x:>10s}{real[k]['n']:8d}{b:9.4f}{t:7.2f}{np.mean(fb < b) * 100:12.1f}%")

# ---------- 2. walk-forward ----------
pairs = pd.read_csv(data("pairs.csv"), dtype={"day0": str, "end_day": str})
pairs = pairs.merge(o[["ticker", "day0", "sue"]].rename(columns={"ticker": "announcer"}), on=["announcer", "day0"])


def X(df, s, links=True):
    e = df[s].values
    c = [np.ones(len(df)), e]
    if links:
        for k in ["firm_supplies_ann", "firm_buys_from_ann", "competitor"]:
            c += [df[k].values, e * df[k].values]
        c.append(e * df.rev_w.values)
    return np.column_stack(c)


YEARS = list(range(2019, 2026))
print(f"\n2. Walk-forward OOS R2 (benchmark: predict 0), pairs with an implied move: {len(pairs)}")
print(f"{'surprise':10s}{'with links':>12s}{'no links':>10s}{'IC linked':>11s}")
for s in ["ear", "sue"]:
    P = []
    for Y in YEARS:
        tr, te = pairs[pairs.end_day < f"{Y}-01-01"], pairs[pairs.year == Y].copy()
        if len(te) == 0:
            continue
        te["pf"] = X(te, s) @ np.linalg.lstsq(X(tr, s), tr.y.values, rcond=None)[0]
        te["pe"] = X(te, s, False) @ np.linalg.lstsq(X(tr, s, False), tr.y.values, rcond=None)[0]
        P.append(te)
    P = pd.concat(P); ss = (P.y ** 2).sum(); li = P[P.linked == 1]
    print(f"{'sue_opt' if s == 'sue' else s:10s}{(1 - ((P.y - P.pf) ** 2).sum() / ss) * 100:11.2f}%"
          f"{(1 - ((P.y - P.pe) ** 2).sum() / ss) * 100:9.2f}%{li.pf.rank().corr(li.y.rank()):11.3f}")

# ---------- 3. backtest ----------
print("\n3. Backtest 2019-2025, only announcements with |sue_opt| > 1, follow the sign (net of 10bp/side)")
big = pairs[(pairs.sue.abs() > 1) & (pairs.year >= YEARS[0])].copy()
big["sign"] = np.sign(big.sue)
backtest(ar, big[big.linked == 1], "Linked firms", YEARS, W, 0.001)
backtest(ar, big[big.linked == 0], "Control: unlinked firms", YEARS, W, 0.001)
