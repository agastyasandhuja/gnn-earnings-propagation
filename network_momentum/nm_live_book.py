"""Turn the latest GNN scores into a target portfolio for next month (implementation of the research rules).

Rules (same as the backtest, plus pre-registered Test A):
  - Each month's cohort: long the top 10% of GNN scores, short the bottom 10%, equal weights.
  - Book = average of the last 3 monthly cohorts (each held 3 months).
  - Volatility management: gross exposure scaled by 10% / (annualized vol of the strategy's last 6 monthly
    net returns), capped at 2x.
Also shows each stock's customer signal (Test B: revenue-weighted average of its customers' last-month return).
Outputs: reports/live/holdings_<hold month>.csv, appends reports/live/paper_trading_log.csv, prints a summary.
Tickers come from one small WRDS query the first time (data_nm_live/tickers.csv).
"""
from pathlib import Path
import numpy as np, pandas as pd

BASE = Path(__file__).resolve().parent
RES, LIVE = BASE / "data_nm", BASE / "data_nm_live"
OUT = BASE / "reports" / "live"; OUT.mkdir(parents=True, exist_ok=True)

scores = pd.read_csv(LIVE / "live_scores.csv", dtype={"month": str})
latest = scores.month.iloc[0]
y, mo = int(latest[:4]), int(latest[5:7]) + 1
hold = f"{y + (mo > 12):04d}-{(mo - 1) % 12 + 1:02d}"
hist = pd.read_csv(RES / "gnn2_preds.csv", dtype={"month": str})[["month", "permno", "GNN v2"]].rename(columns={"GNN v2": "score"})
months = sorted(hist.month.unique())[-2:] + [latest]
cohorts = pd.concat([hist[hist.month.isin(months[:2])], scores])


def cohort(g):
    q = pd.qcut(g.score.rank(method="first"), 10, labels=False)
    L, S = g.permno[q == 9], g.permno[q == 0]
    return pd.concat([pd.Series(1 / len(L), index=L.values), pd.Series(-1 / len(S), index=S.values)])


W = pd.concat([cohort(cohorts[cohorts.month == m]) for m in months], axis=1).fillna(0).sum(axis=1) / 3
S = pd.read_csv(RES / "portfolio_series.csv", index_col=0)
past = S["LS GNN v2"].dropna().iloc[-6:]
scale = min(2.0, 0.10 / (past.std() * np.sqrt(12)))
W = W * scale

# customer signal for the latest month (Test B), from the live graph
P = pd.read_csv(LIVE / "panel.csv", dtype={"month": str}); g = P[P.month == latest].reset_index(drop=True)
z = np.load(LIVE / "v2" / f"m{latest}.npz")
src, dst, w = z["rel_customer_src"], z["rel_customer_dst"], z["rel_customer_w"]
r1 = g.r1.values
num = np.bincount(dst, weights=w * np.nan_to_num(r1[src]), minlength=len(g))
den = np.bincount(dst, weights=w * ~np.isnan(r1[src]), minlength=len(g))
cust = pd.Series(np.where(den > 0, num / np.maximum(den, 1e-9), np.nan), index=g.permno.values)

tk = LIVE / "tickers.csv"
if not tk.exists():
    from common import connect
    db = connect()
    t = db.raw_sql(f"select permno, ticker, issuernm from crsp.msf_v2 where mthcaldt = '{g.month.iloc[0]}-31' or "
                   f"(mthcaldt >= '{latest}-01' and mthcaldt <= '{latest}-31')")
    db.close(); t.drop_duplicates("permno").to_csv(tk, index=False)
T = pd.read_csv(tk).set_index("permno")
sic = g.set_index("permno").sic3
book = pd.DataFrame({"permno": W.index, "weight": W.values})
book = book[book.weight.abs() > 1e-9]
book["side"] = np.where(book.weight > 0, "LONG", "SHORT")
book["ticker"] = book.permno.map(T.ticker); book["name"] = book.permno.map(T.issuernm)
book["sic3"] = book.permno.map(sic)
book["gnn_score_latest"] = book.permno.map(scores.set_index("permno").score)
book["customer_signal"] = book.permno.map(cust)
book = book.sort_values(["side", "weight"], ascending=[True, False])
book.to_csv(OUT / f"holdings_{hold}.csv", index=False)
log = OUT / "paper_trading_log.csv"
entry = book.assign(signal_month=latest, hold_month=hold)[["signal_month", "hold_month", "permno", "ticker", "side", "weight"]]
if log.exists():
    old = pd.read_csv(log, dtype={"signal_month": str, "hold_month": str})
    entry = pd.concat([old[old.hold_month != hold], entry])
entry.to_csv(log, index=False)

print(f"Target book for {hold} (signals through {latest}); volatility scale {scale:.2f} "
      f"(strategy vol over last 6 months {past.std() * np.sqrt(12) * 100:.1f}% a year)")
print(f"  longs {int((book.weight > 0).sum())}, gross long {book.weight[book.weight > 0].sum():.2f}; "
      f"shorts {int((book.weight < 0).sum())}, gross short {-book.weight[book.weight < 0].sum():.2f}")
print("  top 10 longs:", ", ".join(book[book.side == "LONG"].ticker.astype(str).head(10)))
print("  top 10 shorts:", ", ".join(book[book.side == "SHORT"].sort_values("weight").ticker.astype(str).head(10)))
print(f"  wrote {OUT / f'holdings_{hold}.csv'} and updated paper_trading_log.csv")
