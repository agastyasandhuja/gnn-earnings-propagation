# Implementing the strategy

What the research supports, how to run it each month, how to judge it live, and what to try next.

## What we would actually trade
A market-neutral long-short book on about 2,200 US stocks (price at least $5, above the NYSE 10th percentile of
market cap), rebuilt every month:
1. Score every stock with the GNN (stock features plus its customer, supplier, competitor, price-similar and
   industry neighbors).
2. Long the top 10% of scores, short the bottom 10%, equal weights. Each month's picks are held for 3 months, so the
   book is the average of the last three monthly cohorts.
3. Scale the whole book so its expected volatility is about 10% a year: multiply by
   10% / (volatility of the strategy's last 6 monthly returns), at most 2x (pre-registered Test A).

Backtest, 2010-2025, after 10 bp per trade: net 0.40%/month; with volatility management Sharpe 0.39, max
drawdown -27%, Fama-French 6-factor alpha 0.35%/month (t 2.00). This is a small, borderline edge, so the
plan is paper trading first.

## Monthly run (after CRSP's monthly update)
```bash
python nm_pull.py && python nm_pull2.py                        # WRDS refresh (Duo push)
NM_LIVE=1 python nm_build.py && NM_LIVE=1 python nm_build2.py   # graphs and features incl. the latest month
python nm_gnn2.py --live --cpu                                 # PyTorch env: retrain and score the latest month
python nm_live_book.py                                         # target book + paper-trading log
python nm_paper_eval.py                                        # realized results of earlier paper books
```
Outputs: `reports/live/holdings_<month>.csv` (ticker, side, weight, score) and `reports/live/paper_trading_log.csv`.

## Judging it live
- Paper trade for at least 12 months before any real money. Every month logged before its returns exist is a
  genuinely out-of-sample test, which no further backtesting can provide.
- Compare the paper results with the backtest's distribution: about 0.4%/month on average with roughly 3-5%
  monthly swings, so a few bad months are expected and say little; a year well below zero would argue against
  the strategy.
- Rule out a refit on the paper months: the model and rules stay fixed while being judged.

## Practical risks
- Costs: 10 bp per trade is optimistic for the smallest names. Before trading, restrict to stocks with enough
  dollar volume, or charge more for small caps.
- Shorting: some small stocks are hard or expensive to borrow; the short side earns part of the edge.
- Crowding: the effect has weakened since 2015, consistent with others trading similar signals.
- Data timing: CRSP and Revere update with a lag; the run must use only data available on the trade date.

## Other ways to look for more alpha (not yet tested)
Each would be a new pre-registered test, judged with a multiple-testing correction.
- Customer momentum as its own signal: customers' returns predict their suppliers' next-month returns
  (Test B, t 2.77), while the reverse direction shows nothing. A portfolio built directly on this directional
  signal, or added to the GNN as a separate input, is the most promising next test.
- Shared analyst coverage as a link type (Ali & Hirshleifer 2020): needs IBES, which we do not have.
- News co-mentions as a fast-updating graph: needs a news dataset.
- Weekly instead of monthly: information may move faster than a month; daily CRSP is available, costs rise.
- Liquidity-aware construction: smaller trades in illiquid names to keep more of the gross edge.
