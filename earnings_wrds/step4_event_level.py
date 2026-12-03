"""Event-level propagation test: slope of other firms' drift on the announcer's EAR,
averaging firms within each announcement so each announcement counts once."""
import pandas as pd
import config as C
from common import abnormal_returns, active, events, intervals, ols, supply_links, window_sum

ar = abnormal_returns()
A, cols, ci = ar.A, ar.cols, ar.ci
WINDOWS = {"d2_6": C.DRIFT_SHORT, "d2_21": C.DRIFT_LONG}
ev = events(ar, last_day=max(w[1] for w in WINDOWS.values()))

sc = supply_links()
iv = intervals(zip(sc.sup, sc.cus, sc.start_, sc.end_))
w = sc[sc.revenue_percent.notna()]
weighted = set(zip(w.sup, w.cus))

rows = []
for r in ev.itertuples():
    i, a = r.i0, r.announcer
    ear = window_sum(A, i, C.EAR_WINDOW, ci[a])
    for f in cols:
        if f == a:
            continue
        if active(iv, f, a, r.day0):
            g = "weighted supplier" if (f, a) in weighted else "other supply link"
        elif active(iv, a, f, r.day0):
            g = "other supply link"
        else:
            g = "unlinked"
        rows.append((a, r.rdq, ear, f, g, *(window_sum(A, i, win, ci[f]) for win in WINDOWS.values())))
df = pd.DataFrame(rows, columns=["announcer", "rdq", "ear", "firm", "group", *WINDOWS]).dropna()

print(f"Universe: {len(cols)} firms | announcements from {C.TEST_START}: {df.groupby(['announcer', 'rdq']).ngroups}")
for h in WINDOWS:
    m = df.groupby(["announcer", "rdq", "ear", "group"])[h].mean().unstack("group").reset_index()
    m["any link"] = df[df.group != "unlinked"].groupby(["announcer", "rdq"])[h].mean().reindex(
        pd.MultiIndex.from_frame(m[["announcer", "rdq"]])).values
    print(f"\nWindow {h} (event-level, each announcement counted once)")
    print(f"{'':32s}{'events':>8s}{'slope':>9s}{'t':>7s}")
    tests = {
        "unlinked": m["unlinked"],
        "weighted supplier": m.get("weighted supplier"),
        "any link": m["any link"],
        "weighted supplier minus unlinked": m.get("weighted supplier") - m["unlinked"],
        "any link minus unlinked": m["any link"] - m["unlinked"],
    }
    for name, y in tests.items():
        ok = y.notna() & m.ear.notna()
        b, t = ols(m.ear[ok], y[ok])
        print(f"{name:32s}{ok.sum():8d}{b:9.3f}{t:7.2f}")
