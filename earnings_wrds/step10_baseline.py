"""Baseline model + backtest (plan step 5), before any GNN.

Pairs: every (announcement, other firm). Links come from snapshots.csv at the start of the
calendar quarter of day 0, so only relationships recorded by then are used.
Target: the other firm's abnormal return over DRIFT_LONG (days 2-21 vs SPY).

Model (OLS), features built from the announcer's EAR:
  ear                       sector-wide response (all firms)
  ear x firm_supplies_ann   firm is a supplier of the announcer
  ear x firm_buys_from_ann  firm is a customer of the announcer
  ear x competitor
  ear x rev_w               revenue_percent/100 on the supply link, where disclosed (0 otherwise)
  + level dummies for the three link types, + intercept
Walk-forward by year: to predict year Y, train only on pairs whose 21-day window ended before
Y-01-01 (no overlap with the test year). Compared with an "ear only" model (no link terms).

Backtest (test years only): after each announcement, at the close of day 1 (when EAR is known),
go long linked firms if EAR > 0, short if EAR < 0, hold days 2-21. Returns are abnormal vs SPY
(market-hedged). Equal weight across open positions each day; cash when none. Cost: 10 bp per
side per position (entry and exit). Same rule on unlinked firms as a control.
"""
import numpy as np, pandas as pd
import config as C
from common import abnormal_returns, backtest as common_backtest, data, window_sum

COST = 0.0010
ar = abnormal_returns()
d, A, ci, cols = ar.dates, ar.A, ar.ci, ar.cols
W = C.DRIFT_LONG

# ---------- pair dataset ----------
p = pd.read_csv(data("panel.csv"), dtype={"day0": str, "rdq": str, "gvkey": str})
p = p.dropna(subset=["ear"])
p["i0"] = np.searchsorted(d, np.array(p.day0, dtype=str))
s = pd.read_csv(data("snapshots.csv"))
sup = {(q, a, b): r for q, a, b, r in s[s.edge_type == "supplies"][["quarter", "src", "dst", "revenue_percent"]].itertuples(index=False)}
comp = set()
for q, a, b in s[s.edge_type == "competitor"][["quarter", "src", "dst"]].itertuples(index=False):
    comp |= {(q, a, b), (q, b, a)}

rows = []
for r in p.itertuples():
    a, q, i = r.ticker, r.cal_quarter, r.i0
    end = i + W[1]
    if end >= len(d):
        continue
    for f in cols:
        if f == a:
            continue
        y = window_sum(A, i, W, ci[f])
        if np.isnan(y):
            continue
        s_fa, s_af = (q, f, a) in sup, (q, a, f) in sup
        rv = [x for x in (sup.get((q, f, a)), sup.get((q, a, f))) if x is not None and not np.isnan(x)]
        rows.append((a, f, r.day0, d[end], i, r.ear, y, int(s_fa), int(s_af), int((q, a, f) in comp),
                     max(rv) / 100 if rv else 0.0, C.GROUP[a], C.GROUP[f]))
pairs = pd.DataFrame(rows, columns=["announcer", "firm", "day0", "end_day", "i0", "ear", "y", "firm_supplies_ann",
                                    "firm_buys_from_ann", "competitor", "rev_w", "g_ann", "g_firm"])
pairs["linked"] = ((pairs.firm_supplies_ann + pairs.firm_buys_from_ann) > 0).astype(int)
pairs["year"] = pairs.day0.str[:4].astype(int)
pairs.to_csv(data("pairs.csv"), index=False)


def X(df, links=True):
    e = df.ear.values
    cols_ = [np.ones(len(df)), e]
    if links:
        for c in ["firm_supplies_ann", "firm_buys_from_ann", "competitor"]:
            cols_ += [df[c].values, e * df[c].values]
        cols_.append(e * df.rev_w.values)
    return np.column_stack(cols_)


NAMES = ["const", "ear", "sup", "ear*sup", "cus", "ear*cus", "comp", "ear*comp", "ear*rev_w"]

print(f"Pairs: {len(pairs)} | announcements: {pairs.groupby(['announcer', 'day0']).ngroups} | "
      f"linked pairs: {pairs.linked.sum()} | competitor pairs: {pairs.competitor.sum()} | "
      f"with revenue weight: {(pairs.rev_w > 0).sum()}")

# ---------- walk-forward ----------
YEARS = list(range(2019, 2026))
preds = []
print(f"\nWalk-forward, target = days {W[0]}-{W[1]} abnormal return")
print(f"{'year':6s}{'train':>8s}{'test':>7s}{'OOS R2 full':>13s}{'OOS R2 ear':>12s}{'IC linked':>11s}{'IC all':>8s}")
for Y in YEARS:
    tr = pairs[pairs.end_day < f"{Y}-01-01"]
    te = pairs[pairs.year == Y].copy()
    bf = np.linalg.lstsq(X(tr), tr.y.values, rcond=None)[0]
    be = np.linalg.lstsq(X(tr, False), tr.y.values, rcond=None)[0]
    te["pred"] = X(te) @ bf
    te["pred_ear"] = X(te, False) @ be
    ss = (te.y ** 2).sum()   # benchmark: predict zero abnormal return
    r2f = 1 - ((te.y - te.pred) ** 2).sum() / ss
    r2e = 1 - ((te.y - te.pred_ear) ** 2).sum() / ss
    li = te[te.linked == 1]
    ic_l = li.pred.rank().corr(li.y.rank())
    ic_a = te.pred.rank().corr(te.y.rank())
    print(f"{Y:<6d}{len(tr):8d}{len(te):7d}{r2f * 100:12.2f}%{r2e * 100:11.2f}%{ic_l:11.3f}{ic_a:8.3f}")
    preds.append(te)
P = pd.concat(preds)
ss = (P.y ** 2).sum()
print(f"{'all':6s}{'':8s}{len(P):7d}{(1 - ((P.y - P.pred) ** 2).sum() / ss) * 100:12.2f}%"
      f"{(1 - ((P.y - P.pred_ear) ** 2).sum() / ss) * 100:11.2f}%"
      f"{P[P.linked == 1].pred.rank().corr(P[P.linked == 1].y.rank()):11.3f}{P.pred.rank().corr(P.y.rank()):8.3f}")

full = pairs[pairs.end_day < "2026-01-01"]
b = np.linalg.lstsq(X(full), full.y.values, rcond=None)[0]
print("\nFull-sample coefficients (for reading only; not used in the tests above):")
print("  " + "  ".join(f"{n}={v:.4f}" for n, v in zip(NAMES, b)))

# ---------- backtest ----------
def backtest(trades, label):
    common_backtest(ar, trades, label, YEARS, W, COST)


test = P.copy()
test["sign"] = np.sign(test.ear)
print("\n==== Backtest, test years", YEARS[0], "-", YEARS[-1], "(abnormal vs SPY, net of 10bp/side) ====")
backtest(test[test.linked == 1], "Rule: linked firms, follow EAR sign")
backtest(test[test.linked == 0], "Control: unlinked firms, follow EAR sign")
backtest(test[test.competitor == 1], "Competitors, follow EAR sign")
m = test[test.linked == 1].copy(); m["sign"] = np.sign(m.pred)
backtest(m, "Model: linked firms, sign of walk-forward prediction")
cc = test[(test.linked == 1) & (test.g_ann == "semi") & (test.g_firm == "semi")]
backtest(cc, "Exploratory: chip-chip links only (chosen after seeing step7; not an independent test)")

print(f"\nShare of linked trades where the model goes long: {(np.sign(test[test.linked == 1].pred) > 0).mean() * 100:.0f}%")
al = test[test.linked == 1].copy(); al["sign"] = 1
backtest(al, "Benchmark: always LONG linked firms (no signal, just their average return vs SPY)")
