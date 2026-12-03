"""Linked-minus-unlinked drift (DRIFT_LONG) split by link segment, event-level, with placebo.

Segments by the groups in config.GROUP:
  semi-semi, semi-customer, small-semi (each also split by who announces), other.
For each announcement: mean drift of linked firms in the segment minus mean drift of all
unlinked firms, regressed on the announcer's EAR. Placebo: relabel the supply graph at random
(groups stay with the relabeled firm) and recompute every row; report the real slope's percentile.
Note: 9 rows on top of earlier tests, so expect about one |t| near 2 by chance.
"""
import numpy as np
import config as C
from common import abnormal_returns, events, intervals, ols, supply_links, window_sum

G = C.GROUP
ar = abnormal_returns()
A, cols, ci = ar.A, ar.cols, ar.ci
ev = events(ar, last_day=C.DRIFT_LONG[1])

EV = []
for r in ev.itertuples():
    i, a = r.i0, r.announcer
    car = {f: window_sum(A, i, C.DRIFT_LONG, ci[f]) for f in cols if f != a}
    EV.append((a, r.day0, window_sum(A, i, C.EAR_WINDOW, ci[a]), car))

sc = supply_links()
links = list(zip(sc.sup, sc.cus, sc.start_, sc.end_))


def seg(a, f):
    pair = {G[a], G[f]}
    if pair == {"semi"}:
        return "semi-semi"
    if pair == {"semi", "customer"}:
        return "semi-customer"
    if pair == {"semi", "small"}:
        return "small-semi"
    return "other"


TESTS = {
    "semi-semi": lambda a, f: seg(a, f) == "semi-semi",
    "semi-customer, all": lambda a, f: seg(a, f) == "semi-customer",
    "  semi announces -> customer": lambda a, f: G[a] == "semi" and G[f] == "customer",
    "  customer announces -> semi": lambda a, f: G[a] == "customer" and G[f] == "semi",
    "small-semi, all": lambda a, f: seg(a, f) == "small-semi",
    "  semi announces -> small": lambda a, f: G[a] == "semi" and G[f] == "small",
    "  small announces -> semi": lambda a, f: G[a] == "small" and G[f] == "semi",
    "other links": lambda a, f: seg(a, f) == "other",
}
# which tests each (announcer, firm) pair feeds, precomputed
MEMBER = {(a, f): [k for k, fn in TESTS.items() if fn(a, f)] for a in cols for f in cols if a != f}


def run(iv):
    xs = {k: [] for k in TESTS}
    ys = {k: [] for k in TESTS}
    for a, d, ear, car in EV:
        if np.isnan(ear):
            continue
        unl, linked = [], {k: [] for k in TESTS}
        for f, v in car.items():
            if np.isnan(v):
                continue
            if any(s <= d <= t for s, t in iv.get((f, a), [])) or any(s <= d <= t for s, t in iv.get((a, f), [])):
                for k in MEMBER[(a, f)]:
                    linked[k].append(v)
            else:
                unl.append(v)
        if not unl:
            continue
        u = np.mean(unl)
        for k, vals in linked.items():
            if vals:
                xs[k].append(ear); ys[k].append(np.mean(vals) - u)
    return {k: (len(xs[k]), *ols(xs[k], ys[k])) if len(xs[k]) > 2 else (len(xs[k]), np.nan, np.nan)
            for k in TESTS}


def relabeled(perm):
    m = dict(zip(cols, perm))
    return intervals((m[s], m[c], st, en) for s, c, st, en in links)


real = run(intervals(links))
rng = np.random.default_rng(C.SEED)
fake = [run(relabeled(rng.permutation(cols))) for _ in range(C.N_PLACEBO)]

n_grp = {g: sum(1 for t in cols if G[t] == g) for g in ("semi", "customer", "small")}
print(f"Linked minus unlinked by segment, days {C.DRIFT_LONG[0]}-{C.DRIFT_LONG[1]}, event-level, "
      f"{C.TEST_START[:4]} onward. Firms: {n_grp}\n")
print(f"{'segment':32s}{'events':>8s}{'slope':>9s}{'t':>7s}{'placebo pct':>13s}{'rand 95th':>11s}")
for k, (n, b, t) in real.items():
    fb = np.array([f[k][1] for f in fake])
    fb = fb[~np.isnan(fb)]
    pct = np.mean(fb < b) * 100 if len(fb) and not np.isnan(b) else np.nan
    p95 = np.percentile(fb, 95) if len(fb) else np.nan
    print(f"{k:32s}{n:8d}{b:9.3f}{t:7.2f}{pct:12.1f}%{p95:11.3f}")
