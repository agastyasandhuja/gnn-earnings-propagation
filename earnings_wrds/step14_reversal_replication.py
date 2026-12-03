"""Out-of-sample replication of the sector reversal (pre-specified 2026-11-16).

Original finding (15 semis, 2018-2025): after an announcement, OTHER firms' abnormal returns over
days 2-6 move against the announcer's EAR (slope -0.056, t -2.95, event-level).
Replication sample: ONLY the 24 firms added later, as both announcers and responders.
Same test: for each announcement, mean days 2-6 abnormal return of the other new firms,
regressed on the announcer's EAR (one point per announcement). Also days 2-21 for reference.
"""
import numpy as np, pandas as pd
import config as C
from common import abnormal_returns, events, ols, window_sum

ar = abnormal_returns()
new = [t for t in C.TICKERS if t not in list(C.FIRMS)[:15]]
ev = events(ar, last_day=C.DRIFT_LONG[1])
for name, firms in [("original 15 (in-sample)", list(C.FIRMS)[:15]), ("24 new firms (out-of-sample)", new)]:
    e = ev[ev.announcer.isin(firms)]
    xs, y6, y21 = [], [], []
    for r in e.itertuples():
        ear = window_sum(ar.A, r.i0, C.EAR_WINDOW, ar.ci[r.announcer])
        o6 = [window_sum(ar.A, r.i0, C.DRIFT_SHORT, ar.ci[f]) for f in firms if f != r.announcer]
        o21 = [window_sum(ar.A, r.i0, C.DRIFT_LONG, ar.ci[f]) for f in firms if f != r.announcer]
        if np.isnan(ear) or np.all(np.isnan(o6)):
            continue
        xs.append(ear); y6.append(np.nanmean(o6)); y21.append(np.nanmean(o21))
    b6, t6 = ols(xs, y6); b21, t21 = ols(xs, y21)
    print(f"{name:30s} events {len(xs):5d} | days 2-6 slope {b6:7.3f} (t {t6:5.2f}) | days 2-21 slope {b21:7.3f} (t {t21:5.2f})")
