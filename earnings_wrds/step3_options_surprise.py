"""Options-implied earnings move and standardized surprise -> data/options_surprise.csv

Only option prices from BEFORE the announcement are used (day -1 and day -35), so no look-ahead.
  iv_pre   30-day ATM implied vol on day -1 (its 30-day window contains the announcement)
  iv_base  30-day ATM implied vol on day -35 (its window ends before the announcement)
  implied_move = sqrt(iv_pre^2 * 30/365 - iv_base^2 * 29/365)
           = the one-day earnings jump the options market priced in (term-structure method)
  sue_opt  = EAR / implied_move    (primary: |sue_opt| > 1 means a bigger move than expected)
  sue_iv   = EAR / (iv_pre * sqrt(2/252))   (simpler check: EAR in units of normal 2-day vol)
implied_move is NaN when the variance difference is <= 0 (no earnings premium priced in).
"""
import numpy as np, pandas as pd
from common import abnormal_returns, data, ids, raw

ar = abnormal_returns()
d = ar.dates
iv = pd.read_csv(raw("ivol.csv"), dtype={"date": str})
t2p = dict(zip(ids().ticker, ids().permno))
ivd = {(p, dt): v for p, dt, v in iv[["permno", "date", "iv30"]].itertuples(index=False)}

p = pd.read_csv(data("panel.csv"), dtype={"day0": str})
p = p.dropna(subset=["ear"])
p["i0"] = np.searchsorted(d, np.array(p.day0, dtype=str))
p["iv_pre"] = [ivd.get((t2p[t], d[i - 1])) for t, i in zip(p.ticker, p.i0)]
p["iv_base"] = [ivd.get((t2p[t], d[i - 35])) if i >= 35 else None for t, i in zip(p.ticker, p.i0)]
p[["iv_pre", "iv_base"]] = p[["iv_pre", "iv_base"]].astype(float)
var = p.iv_pre ** 2 * 30 / 365 - p.iv_base ** 2 * 29 / 365
p["implied_move"] = np.sqrt(var.where(var > 0))
p["sue_opt"] = p.ear / p.implied_move
p["sue_iv"] = p.ear / (p.iv_pre * np.sqrt(2 / 252))
out = p[["ticker", "group", "day0", "rdq", "ear", "iv_pre", "iv_base", "implied_move", "sue_opt", "sue_iv"]]
out.to_csv(data("options_surprise.csv"), index=False)

print(f"Announcements: {len(p)} | with iv_pre: {p.iv_pre.notna().sum()} | "
      f"with implied_move: {p.implied_move.notna().sum()} "
      f"(no earnings premium priced: {(var <= 0).sum()}) | options data end: {iv.date.max()}")
print("\nMedian implied earnings move by group (%):",
      (p.groupby("group").implied_move.median() * 100).round(1).to_dict())
print("\nNVIDIA, last 6 with options data:")
print(p[(p.ticker == "NVDA") & p.implied_move.notna()].tail(6)[["day0", "iv_pre", "iv_base", "implied_move", "ear", "sue_opt"]]
      .round(3).to_string(index=False))
ok = p.dropna(subset=["implied_move"])
print("\nDo options predict the SIZE of the move? rank corr(|ear|, implied_move):",
      round(ok.ear.abs().rank().corr(ok.implied_move.rank()), 3))
print("Median |ear| / implied_move:", round((ok.ear.abs() / ok.implied_move).median(), 2),
      "(about 0.67 if fair: the median of |normal|)")
print("Share with |sue_opt| > 1 (bigger move than options priced):", round((ok.sue_opt.abs() > 1).mean() * 100, 1), "%")
