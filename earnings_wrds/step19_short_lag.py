"""Is there a 1-day lag in propagation that a daily strategy could capture? (specified 2026-11-16 before running)

Tradeable versions only (signal known at a close, position taken at that close):
  A  signal = reporter's abnormal return on day 0  -> partner's abnormal return on day 1
  B  signal = reporter's abnormal return days 0-1  -> partner's abnormal return on day 2
For each: linked partners (supply links active on day 0), and linked minus same-group unlinked.
Event-level OLS (one point per announcement), 2018+, 39 firms. Also: day 0-1 same-time move for reference.
"""
import numpy as np, pandas as pd
import config as C
from common import abnormal_returns, events, intervals, ols, supply_links, window_sum

G = C.GROUP
ar = abnormal_returns(); A, ci, cols = ar.A, ar.ci, ar.cols
ev = events(ar, last_day=2)
sc = supply_links(); iv = intervals(zip(sc.sup, sc.cus, sc.start_, sc.end_))
act = lambda a, b, d: any(s <= d <= t for s, t in iv.get((a, b), []))
TESTS = {"same time: rep d0-1 -> partner d0-1 (not tradeable)": ((0, 1), (0, 1)),
         "A: rep day 0 -> partner day 1": ((0, 0), (1, 1)),
         "B: rep days 0-1 -> partner day 2": ((0, 1), (2, 2))}
print(f"Short-lag propagation, {C.TEST_START[:4]}+, {len(cols)} firms, event-level\n")
print(f"{'test':52s}{'events':>7s}{'linked slope (t)':>19s}{'minus unlinked (t)':>21s}")
for name, (ws, wp) in TESTS.items():
    x, yl, yd = [], [], []
    for r in ev.itertuples():
        a = r.announcer
        s = window_sum(A, r.i0, ws, ci[a])
        lk, unl = [], {}
        for f in cols:
            if f == a:
                continue
            v = window_sum(A, r.i0, wp, ci[f])
            if np.isnan(v):
                continue
            if act(f, a, r.day0) or act(a, f, r.day0):
                lk.append((f, v))
            else:
                unl.setdefault(G[f], []).append(v)
        base = {g: np.mean(v) for g, v in unl.items()}
        dd = [v - base[G[f]] for f, v in lk if G[f] in base]
        if lk and dd and not np.isnan(s):
            x.append(s); yl.append(np.mean([v for _, v in lk])); yd.append(np.mean(dd))
    b1, t1 = ols(x, yl); b2, t2 = ols(x, yd)
    print(f"{name:52s}{len(x):7d}{b1:10.3f} ({t1:5.2f}){b2:12.3f} ({t2:5.2f})")
