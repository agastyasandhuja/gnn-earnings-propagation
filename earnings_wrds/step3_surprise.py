"""YoY EPS surprise -> data/surprises.csv. Kept for the record: it barely relates to the
announcer's own return (finding 2), so the tests use the announcement return instead."""
import pandas as pd
from common import data, ids, raw

fq = pd.read_csv(raw("fundq.csv"), dtype={"gvkey": str, "rdq": str, "datadate": str})
if "ajexq" not in fq.columns:
    raise SystemExit("data/raw/fundq.csv has no ajexq column; rerun step1_pull.py (needs WRDS).")
fq = fq[fq.gvkey.isin(ids().gvkey)]
fq = fq.dropna(subset=["rdq", "epspxq", "fyearq", "fqtr", "ajexq"]).copy()
fq = fq.sort_values(["gvkey", "datadate"]).drop_duplicates(["gvkey", "fyearq", "fqtr"], keep="last")

# Split-adjust EPS and price
fq["eps_adj"] = fq.epspxq / fq.ajexq
fq["prc_adj"] = fq.prccq / fq.ajexq

# Same quarter last year
lag = fq[["gvkey", "fyearq", "fqtr", "eps_adj"]].rename(columns={"eps_adj": "eps_lag"})
lag["fyearq"] = lag.fyearq + 1
s = fq.merge(lag, on=["gvkey", "fyearq", "fqtr"], how="left").sort_values(["gvkey", "datadate"])
s["d"] = s.eps_adj - s.eps_lag

s["sue_p"] = s.d / s.prc_adj
s["d_std"] = s.groupby("gvkey")["d"].transform(lambda x: x.shift(1).rolling(8, min_periods=4).std())
s["sue_s"] = s.d / s.d_std
for c in ["sue_p", "sue_s"]:
    lo, hi = s[c].quantile([0.01, 0.99])
    s[c + "_w"] = s[c].clip(lo, hi)

ev = pd.read_csv(data("events.csv"), dtype={"gvkey": str, "rdq": str})[["gvkey", "rdq", "announcer", "day0"]]
sur = ev.merge(s[["gvkey", "rdq", "fyearq", "fqtr", "eps_adj", "eps_lag", "d",
                  "sue_p", "sue_s", "sue_p_w", "sue_s_w"]], on=["gvkey", "rdq"], how="left")
sur.to_csv(data("surprises.csv"), index=False)

print("Events:", len(sur))
print("  with sue_p:", sur.sue_p.notna().sum(), "| with sue_s:", sur.sue_s.notna().sum())
print("\nNVIDIA, last 6 quarters (split-adjusted):")
print(sur[sur.announcer == "NVDA"].tail(6)[["rdq", "fyearq", "fqtr", "eps_adj", "eps_lag", "sue_p", "sue_s"]]
      .round(4).to_string(index=False))

er = pd.read_csv(data("event_returns_mkt.csv"), dtype={"rdq": str})
own = er[er.own][["announcer", "rdq", "car01"]]
chk = sur.merge(own, on=["announcer", "rdq"]).dropna(subset=["car01"])
print("\nRank correlation with own 2-day abnormal return (vs SPY):")
for c in ["sue_p_w", "sue_s_w"]:
    print(f"  {c}: {chk[c].rank().corr(chk.car01.rank()):.3f}")
chk["bucket"] = pd.qcut(chk.sue_s_w, 3, labels=["low", "mid", "high"])
print("\nAverage own 2-day return (%) by surprise tercile (sue_s):")
print((chk.groupby("bucket", observed=True).car01.mean() * 100).round(2).to_string())
