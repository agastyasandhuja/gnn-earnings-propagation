"""Same-group control: is there a link effect beyond group co-movement?

For each announcement and each linked firm f: f's drift (DRIFT_LONG) minus the mean drift of
UNLINKED firms in f's own group (semi / customer / small). Average over linked firms -> one number
per announcement, regressed on the announcer's EAR. So linked customers are compared with
unlinked customers, linked semis with unlinked semis, etc.

Placebo: relabel the supply graph by permuting firms WITHIN each group, so random graphs keep
the same group structure. Reports the real slope's percentile among N_PLACEBO random graphs.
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
    car = {f: v for f, v in car.items() if not np.isnan(v)}
    ear = window_sum(A, i, C.EAR_WINDOW, ci[a])
    if not np.isnan(ear):
        EV.append((a, r.day0, ear, car))

sc = supply_links()
links = list(zip(sc.sup, sc.cus, sc.start_, sc.end_))

TESTS = {
    "all links": lambda a, f, up: True,
    "semi-semi": lambda a, f, up: G[a] == G[f] == "semi",
    "semi announces -> customer": lambda a, f, up: G[a] == "semi" and G[f] == "customer",
    "customer announces -> semi": lambda a, f, up: G[a] == "customer" and G[f] == "semi",
    "semi announces -> small": lambda a, f, up: G[a] == "semi" and G[f] == "small",
    "small announces -> semi": lambda a, f, up: G[a] == "small" and G[f] == "semi",
    "firm is SUPPLIER of announcer": lambda a, f, up: up,
    "firm is CUSTOMER of announcer": lambda a, f, up: not up,
}


def run(iv):
    xs = {k: [] for k in TESTS}
    ys = {k: [] for k in TESTS}
    for a, d, ear, car in EV:
        linked, unl = [], {}
        for f, v in car.items():
            sup = any(s <= d <= t for s, t in iv.get((f, a), []))
            cus = any(s <= d <= t for s, t in iv.get((a, f), []))
            if sup or cus:
                linked.append((f, v, sup))
            else:
                unl.setdefault(G[f], []).append(v)
        base = {g: np.mean(v) for g, v in unl.items()}
        for k, fn in TESTS.items():
            diffs = [v - base[G[f]] for f, v, up in linked if G[f] in base and fn(a, f, up)]
            if diffs:
                xs[k].append(ear); ys[k].append(np.mean(diffs))
    return {k: (len(xs[k]), *ols(xs[k], ys[k])) if len(xs[k]) > 2 else (len(xs[k]), np.nan, np.nan)
            for k in TESTS}


def within_group_perm(rng):
    m = {}
    for g in set(G[c] for c in cols):
        members = [c for c in cols if G[c] == g]
        m.update(zip(members, rng.permutation(members)))
    return intervals((m[s], m[c], st, en) for s, c, st, en in links)


real = run(intervals(links))
rng = np.random.default_rng(C.SEED)
fake = [run(within_group_perm(rng)) for _ in range(C.N_PLACEBO)]

print(f"Linked minus SAME-GROUP unlinked, days {C.DRIFT_LONG[0]}-{C.DRIFT_LONG[1]}, event-level, "
      f"{C.TEST_START[:4]} onward, {len(cols)} firms. Placebo permutes firms within groups.\n")
print(f"{'test':32s}{'events':>8s}{'slope':>9s}{'t':>7s}{'placebo pct':>13s}{'rand mean':>11s}{'rand 95th':>11s}")
for k, (n, b, t) in real.items():
    fb = np.array([f[k][1] for f in fake]); fb = fb[~np.isnan(fb)]
    if n < 3 or len(fb) == 0:
        continue   # group not in this universe
    print(f"{k:32s}{n:8d}{b:9.3f}{t:7.2f}{np.mean(fb < b) * 100:12.1f}%{fb.mean():11.3f}{np.percentile(fb, 95):11.3f}")
