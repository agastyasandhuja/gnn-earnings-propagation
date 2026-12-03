"""Score the paper-trading log once CRSP has the hold months (the only truly out-of-sample test we have).

Needs data_nm/raw/msf.csv refreshed by nm_pull.py after CRSP's update. Prints each month's realized return of the
logged book (net of 10 bp per side on turnover) and the running totals; nothing is re-estimated.
"""
from pathlib import Path
import numpy as np, pandas as pd

BASE = Path(__file__).resolve().parent
log = pd.read_csv(BASE / "reports" / "live" / "paper_trading_log.csv", dtype={"signal_month": str, "hold_month": str})
msf = pd.read_csv(BASE / "data_nm" / "raw" / "msf.csv", dtype={"date": str}, usecols=["permno", "date", "ret"])
msf["m"] = msf.date.str[:7]
R = msf.set_index(["m", "permno"]).ret
rows, prev = [], None
for hm, g in log.groupby("hold_month", sort=True):
    w = g.set_index("permno").weight
    if not (R.index.get_level_values(0) == hm).any():
        print(f"{hm}: CRSP returns not available yet")
        continue
    r = R.loc[hm].reindex(w.index).fillna(0.0)
    traded = w.abs().sum() if prev is None else w.sub(prev, fill_value=0).abs().sum()
    gross = float((w * r).sum()); net = gross - 0.001 * traded
    rows.append((hm, gross, net)); prev = w
    print(f"{hm}: gross {gross * 100:+.2f}%, net {net * 100:+.2f}%")
if rows:
    d = pd.DataFrame(rows, columns=["m", "gross", "net"])
    print(f"\n{len(d)} live months: mean net {d.net.mean() * 100:.2f}%/month, cumulative {((1 + d.net).prod() - 1) * 100:.1f}%")
