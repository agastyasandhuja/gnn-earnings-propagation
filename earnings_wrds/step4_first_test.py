"""First look, firm-level (each announcer-firm pair is a row, so t-stats are overstated;
use step4_event_level.py for significance)."""
import pandas as pd
import config as C
from common import active, data, edges, intervals, ols, supply_links

er = pd.read_csv(data("event_returns_mkt.csv"), dtype={"rdq": str, "day0": str})
er = er[er.firm.isin(C.TICKERS) & er.announcer.isin(C.TICKERS)]
own = er[er.own][["announcer", "rdq", "car01"]].rename(columns={"car01": "ear"})
df = er[~er.own].merge(own, on=["announcer", "rdq"]).dropna(subset=["ear", "car01", "car26"])
df = df[df.day0 >= C.TEST_START]

e = edges()
sc = supply_links(e)
sup_iv = intervals(zip(sc.sup, sc.cus, sc.start_, sc.end_))
c = e[e.rel_type == "COMPETITOR"]
comp_iv = intervals(list(zip(c.source, c.target, c.start_, c.end_)) + list(zip(c.target, c.source, c.start_, c.end_)))
w = sc[sc.revenue_percent.notna()]
weighted = set(zip(w.sup, w.cus))


def group(r):
    if active(sup_iv, r.firm, r.announcer, r.day0):
        return "supplier of announcer (weighted)" if (r.firm, r.announcer) in weighted else "supplier of announcer"
    if active(sup_iv, r.announcer, r.firm, r.day0):
        return "customer of announcer"
    if active(comp_iv, r.firm, r.announcer, r.day0):
        return "competitor"
    return "unlinked"


df["group"] = [group(r) for r in df.itertuples()]

print(f"Announcer's 2-day return vs. other firms' returns, {C.TEST_START[:4]} onward (firm-level)\n")
print(f"{'group':36s}{'n':>6s}{'same-days corr':>16s}{'drift corr':>12s}{'drift slope':>13s}{'t':>7s}")
for g, d in df.groupby("group"):
    b, t = ols(d.ear, d.car26)
    print(f"{g:36s}{len(d):6d}{d.ear.rank().corr(d.car01.rank()):16.3f}"
          f"{d.ear.rank().corr(d.car26.rank()):12.3f}{b:13.3f}{t:7.2f}")
