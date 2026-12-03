"""Firm-quarter panel -> data/panel.csv (one row per company per reported quarter).

Identifiers: ticker, group, permno, gvkey
Quarter:     fyearq, fqtr, datadate (fiscal quarter end), rdq (report date), day0, cal_quarter
Financials:  sales, gross_margin, net_margin, sales_yoy, eps_adj (split-adjusted), eps_yoy, mktcap
Returns (abnormal vs SPY, NaN if outside the data):
  pre_21     days -21..-1  (run-up before the report)
  ear        EAR_WINDOW    (the announcement reaction, our "surprise")
  drift_2_6  DRIFT_SHORT
  drift_2_21 DRIFT_LONG    (what the baseline model will try to predict for partners)
Graph (from snapshots.csv at the start of day0's calendar quarter, so no look-ahead):
  n_suppliers, n_customers, n_competitors
"""
import numpy as np, pandas as pd
import config as C
from common import abnormal_returns, announcements, data, ids, raw, window_sum

ar = abnormal_returns()
fq = pd.read_csv(raw("fundq.csv"), dtype={"gvkey": str, "rdq": str, "datadate": str})
fq = fq.sort_values("datadate")

# Fundamentals on every quarter (lags need quarters without rdq too)
f = fq.merge(ids()[["ticker", "gvkey", "permno"]], on="gvkey").drop_duplicates(["ticker", "fyearq", "fqtr"], keep="last")
f["eps_adj"] = f.epspxq / f.ajexq
f["sales"] = f.saleq
f["gross_margin"] = (f.saleq - f.cogsq) / f.saleq
f["net_margin"] = f.niq / f.saleq
f["mktcap"] = f.prccq * f.cshoq
lag = f[["ticker", "fyearq", "fqtr", "sales", "eps_adj", "prccq", "ajexq"]].assign(fyearq=f.fyearq + 1) \
    .rename(columns={"sales": "sales_lag", "eps_adj": "eps_lag", "prccq": "prc_lag", "ajexq": "ajex_lag"})
f = f.merge(lag, on=["ticker", "fyearq", "fqtr"], how="left")
f["sales_yoy"] = f.sales / f.sales_lag - 1
f["eps_yoy"] = (f.eps_adj - f.eps_lag) / (f.prccq / f.ajexq)   # YoY EPS change scaled by price
for c in ["gross_margin", "net_margin", "sales_yoy"]:
    f.loc[~np.isfinite(f[c]), c] = np.nan

# Keep reported quarters inside the GVKEY's link window
ann = announcements(fq)[["announcer", "gvkey", "rdq", "fyearq", "fqtr"]].rename(columns={"announcer": "ticker"})
p = ann.merge(f, on=["ticker", "gvkey", "fyearq", "fqtr", "rdq"], how="left")
p = p[p.rdq >= C.START].copy()
p["group"] = p.ticker.map(C.GROUP)

# Event returns
d, A, ci = ar.dates, ar.A, ar.ci
p["i0"] = np.searchsorted(d, np.array(p.rdq, dtype=str))
p = p[(p.i0 >= 21) & (p.i0 < len(d))].copy()
p["day0"] = d[p.i0.values]


def win(i, t, w):
    return window_sum(A, i, w, ci[t]) if i + w[1] < len(d) else np.nan


p["pre_21"] = [win(i, t, (-21, -1)) for i, t in zip(p.i0, p.ticker)]
p["ear"] = [win(i, t, C.EAR_WINDOW) for i, t in zip(p.i0, p.ticker)]
p["drift_2_6"] = [win(i, t, C.DRIFT_SHORT) for i, t in zip(p.i0, p.ticker)]
p["drift_2_21"] = [win(i, t, C.DRIFT_LONG) for i, t in zip(p.i0, p.ticker)]

# Graph degree at the start of the calendar quarter of day0
p["cal_quarter"] = [f"{x[:4]}Q{(int(x[5:7]) - 1) // 3 + 1}" for x in p.day0]
s = pd.read_csv(data("snapshots.csv"))
deg = pd.concat([
    s[s.edge_type == "supplies"].groupby(["quarter", "dst"]).size().rename("n_suppliers").rename_axis(["cal_quarter", "ticker"]),
    s[s.edge_type == "supplies"].groupby(["quarter", "src"]).size().rename("n_customers").rename_axis(["cal_quarter", "ticker"]),
    pd.concat([s[s.edge_type == "competitor"].rename(columns={"src": "ticker"}),
               s[s.edge_type == "competitor"].rename(columns={"dst": "ticker"})])
      .groupby(["quarter", "ticker"]).size().rename("n_competitors").rename_axis(["cal_quarter", "ticker"]),
], axis=1).fillna(0).astype(int).reset_index()
p = p.merge(deg, on=["cal_quarter", "ticker"], how="left")
for c in ["n_suppliers", "n_customers", "n_competitors"]:
    p[c] = p[c].fillna(0).astype(int)

cols = ["ticker", "group", "permno", "gvkey", "fyearq", "fqtr", "datadate", "rdq", "day0", "cal_quarter",
        "sales", "gross_margin", "net_margin", "sales_yoy", "eps_adj", "eps_yoy", "mktcap",
        "pre_21", "ear", "drift_2_6", "drift_2_21", "n_suppliers", "n_customers", "n_competitors"]
p = p[cols].sort_values(["day0", "ticker"]).reset_index(drop=True)
p.to_csv(data("panel.csv"), index=False)

print(f"Panel: {len(p)} firm-quarters, {p.ticker.nunique()} firms, day0 {p.day0.min()} to {p.day0.max()}")
print(f"Duplicate (ticker, rdq): {p.duplicated(['ticker', 'rdq']).sum()}")
print("\nShare missing (%):")
print((p[cols[10:21]].isna().mean() * 100).round(1).to_string())
print("\nRows per group:", p.group.value_counts().to_dict())
print("\nNVIDIA, last 4 quarters:")
print(p[p.ticker == "NVDA"].tail(4)[["rdq", "day0", "sales", "sales_yoy", "gross_margin", "eps_adj", "ear",
                                     "drift_2_21", "n_suppliers", "n_customers"]].round(3).to_string(index=False))
print("\nCheck: ear rank-corr with eps_yoy:", round(p.ear.rank().corr(p.eps_yoy.rank()), 3),
      "| with sales_yoy:", round(p.ear.rank().corr(p.sales_yoy.rank()), 3))
