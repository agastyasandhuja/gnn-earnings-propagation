"""Announcements and every firm's abnormal return around them.

data/events.csv             one row per announcement; day0 = first trading day >= rdq
data/event_returns_mkt.csv  announcement x firm: car01 (EAR_WINDOW), car26 (DRIFT_SHORT), vs SPY
"""
import numpy as np, pandas as pd
import config as C
from common import abnormal_returns, announcements, data, raw, window_sum

ar = abnormal_returns()
dates, A, cols, ci = ar.dates, ar.A, ar.cols, ar.ci
fq = pd.read_csv(raw("fundq.csv"), dtype={"gvkey": str, "rdq": str, "datadate": str})
ev = announcements(fq)
ev = ev[(ev.rdq >= C.START) & ev.announcer.isin(cols)].copy()
ev["i0"] = np.searchsorted(dates, np.array(ev.rdq, dtype=str))
ev = ev[(ev.i0 >= 1) & (ev.i0 + C.DRIFT_SHORT[1] < len(dates))].copy()
ev["day0"] = dates[ev.i0.values]
ev.to_csv(data("events.csv"), index=False)

rows = []
for r in ev.itertuples():
    c01 = window_sum(A, r.i0, C.EAR_WINDOW)
    c26 = window_sum(A, r.i0, C.DRIFT_SHORT)
    for j, f in enumerate(cols):
        rows.append((r.announcer, r.rdq, r.day0, r.fyearq, r.fqtr, f, c01[j], c26[j]))
out = pd.DataFrame(rows, columns=["announcer", "rdq", "day0", "fyearq", "fqtr", "firm", "car01", "car26"])
out["own"] = out.firm == out.announcer
out.to_csv(data("event_returns_mkt.csv"), index=False)

print("Events:", len(ev), "| rows:", len(out), "| day0 range:", ev.day0.min(), "to", ev.day0.max())
print("\nEvents per announcer:\n", ev.announcer.value_counts().sort_index().to_string())

print("\nTiming check, announcer's average absolute abnormal return (%):")
for k in [-1, 0, 1, 2]:
    vals = [abs(A[i + k, ci[a]]) for i, a in zip(ev.i0, ev.announcer)]
    print(f"  day {k:+d}: {np.nanmean(vals) * 100:.2f}")

o = out.dropna(subset=["car01"])
print("\nAverage absolute 2-day move (%):")
print(f"  announcing firm: {o[o.own].car01.abs().mean() * 100:.2f}")
print(f"  other firms:     {o[~o.own].car01.abs().mean() * 100:.2f}")
