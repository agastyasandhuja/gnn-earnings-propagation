"""Robustness of linked-minus-unlinked drift (DRIFT_LONG): subperiods, link direction,
and a placebo that relabels the supply graph at random."""
import numpy as np
import config as C
from common import abnormal_returns, events, intervals, ols, supply_links, window_sum

ar = abnormal_returns()
A, cols, ci = ar.A, ar.cols, ar.ci
ev = events(ar, last_day=C.DRIFT_LONG[1])

# Per event: announcer's EAR, every other firm's drift
EV = []
for r in ev.itertuples():
    i, a = r.i0, r.announcer
    car = {f: window_sum(A, i, C.DRIFT_LONG, ci[f]) for f in cols if f != a}
    EV.append((a, r.day0, window_sum(A, i, C.EAR_WINDOW, ci[a]), car))

sc = supply_links()
links = list(zip(sc.sup, sc.cus, sc.start_, sc.end_))


def build(relabel=None):
    if relabel:
        return intervals((relabel[s], relabel[c], st, en) for s, c, st, en in links)
    return intervals(links)


def diffs(iv, mode="any", keep=lambda d: True):
    xs, ys = [], []
    for a, d, ear, car in EV:
        if not keep(d) or np.isnan(ear):
            continue
        linked, unl = [], []
        for f, v in car.items():
            if np.isnan(v):
                continue
            sup = any(s <= d <= t for s, t in iv.get((f, a), []))
            cus = any(s <= d <= t for s, t in iv.get((a, f), []))
            if not (sup or cus):
                unl.append(v)
            elif {"any": True, "sup": sup, "cus": cus}[mode]:
                linked.append(v)
        if linked and unl:
            xs.append(ear); ys.append(np.mean(linked) - np.mean(unl))
    return np.array(xs), np.array(ys)


S = C.SUBPERIOD_SPLIT
real = build()
print(f"Linked minus unlinked, days {C.DRIFT_LONG[0]} to {C.DRIFT_LONG[1]} (event-level), {len(cols)} firms\n")
print(f"{'test':42s}{'events':>8s}{'slope':>9s}{'t':>7s}")
tests = [
    (f"all links, {C.TEST_START[:4]} onward", "any", lambda d: True),
    (f"all links, before {S[:4]}", "any", lambda d: d < S),
    (f"all links, {S[:4]} onward", "any", lambda d: d >= S),
    ("firm is SUPPLIER of announcer", "sup", lambda d: True),
    ("firm is CUSTOMER of announcer", "cus", lambda d: True),
]
for name, mode, keep in tests:
    x, y = diffs(real, mode, keep)
    b, t = ols(x, y)
    print(f"{name:42s}{len(x):8d}{b:9.3f}{t:7.2f}")

b_real = ols(*diffs(real))[0]
rng = np.random.default_rng(C.SEED)
fake = np.array([ols(*diffs(build(dict(zip(cols, rng.permutation(cols))))))[0] for _ in range(C.N_PLACEBO)])
print(f"\nPlacebo: real slope {b_real:.3f} vs {C.N_PLACEBO} random graphs")
print(f"  random mean {fake.mean():.3f}, 95th percentile {np.percentile(fake, 95):.3f}")
print(f"  real beats {np.mean(fake < b_real) * 100:.1f}% of random graphs")
