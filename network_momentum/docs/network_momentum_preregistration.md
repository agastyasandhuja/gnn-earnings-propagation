# Network momentum: pre-registration (written 2026-11-18, before any new data was pulled)

## Question
Does a stock's next-month return follow last month's returns of the stocks connected to it, and do real
economic links (FactSet Revere supplier/customer/competitor) add anything beyond a graph learned from prices
and a plain industry graph? If a simple version works, does a GNN that combines the graphs do better?

## Data and universe
- CRSP monthly stock file, US common stocks (share codes 10/11) on NYSE/AMEX/Nasdaq, with delisting returns
  (no survivorship bias). Formation months 2005-01 through the last available month; 36 months of history
  before that for the learned graph.
- Main universe each month: price >= $5 and market cap above the NYSE 10th percentile (drops untradeable
  micro-caps but keeps small caps). Secondary: large caps only (above NYSE median market cap).
- Returns are raw monthly returns; long-short portfolios are market-neutral by construction.

## Graphs (rebuilt every month, using only information available at the end of that month)
- Learned: each stock's 10 most correlated stocks over the past 36 monthly returns (at least 24 observed).
  A simple stand-in for the graph learning in Pu, Roberts, Dong & Zohren (2023).
- Industry: stocks in the same 3-digit historical SIC code (CRSP), excluding the stock itself.
- Economic: FactSet Revere CUSTOMER / SUPPLIER / COMPETITOR links active at the end of the month, both firms
  in the universe, matched through WRDS identifier links (not names).
- Placebo: for each real graph, random graphs with the same number of neighbors per stock.

## Signals (formed at end of month t, predict month t+1)
- Own controls: 1-month return (reversal), 12-2 month momentum, log market cap.
- Network signal for each graph: equal-weighted mean month-t return of the stock's neighbors.

## Tests
1. Fama-MacBeth: each month, cross-sectional regression of month t+1 return on the signals (winsorized 1/99%
   each month); time-series mean slope and Newey-West t (6 lags).
   - T1 (replication): each network signal alone with own controls.
   - T2 (novel question): economic signal with own controls AND the learned and industry signals.
2. Portfolios: each month sort on each network signal into deciles; long top, short bottom, equal-weighted,
   hold 1 month; monthly mean, Sharpe, t; costs 20 bp round trip per position per month (conservative).
3. Placebo: real-graph Fama-MacBeth slope vs 200 random graphs with the same degree.
4. Model comparison (walk-forward by year, train on past years only): linear model with own controls vs
   linear with all network signals vs a multi-relational GNN (built after tests 1-3). Compared by monthly
   out-of-sample rank IC and long-short Sharpe on the same splits.

## Success criteria (decided now)
- Base effect replicates: learned-graph or industry signal has Fama-MacBeth t > 2 (T1) in the main universe
  and beats 95% of random graphs.
- Novel result: economic-graph signal has t > 2 in T2 (beyond learned + industry) and beats 95% of random graphs.
- GNN worth it: GNN beats the linear network model on out-of-sample rank IC with Diebold-Mariano t > 2.
Large-cap results, subperiods and any other cuts are reported as secondary and do not decide success.
No other windows, neighbor counts or universes will be tried for the primary tests.

## Implementation note (2026-11-18, after checking table layouts, before pulling data)
- CRSP's monthly v2 file (crsp.msf_v2) is used because the old file stops at 2024-12. "Share codes 10/11" is
  implemented with its v2 fields: sharetype NS, securitytype EQTY, securitysubtype COM, usincflg Y,
  issuertype ACOR/CORP, primaryexch N/A/Q. v2 monthly returns already include delisting returns.
- Revere links are matched to CRSP by 8-digit CUSIP (Revere's source_cusip/target_cusip vs CRSP's cusip and
  hdrcusip), since name matching does not scale to thousands of firms.

## Results of tests 1-3 (run 2026-11-18)
Main universe, 251 formation months (2005-01..2025-11), median 2,211 stocks/month. Full output: data_nm/tests.txt
- **Base effect: MET (via industry).** T1 industry slope 0.217%/sd, NW t 3.76, beats 100% of 200 random graphs.
  Economic T1: 0.158%/sd, t 3.19, beats 100%. Learned graph: 0.058%/sd, t 1.00 (beats 100% of random, but t < 2).
- **Novel result: MET.** T2 economic beyond learned + industry + own controls: 0.095%/sd, NW t 2.48;
  economic T1 slope beats 100% of random graphs. (The placebo was run on T1 slopes as specified; a T2 placebo
  was not run.)
- Decile long-short net of 40 bp/month: industry 0.20%/mo (Sharpe 0.17, t 0.86), economic 0.16%/mo
  (Sharpe 0.15, t 0.72), learned -0.21%/mo. Not significant after these conservative costs.
Secondary: large caps show no economic effect (T2 t 0.34); the effect is concentrated in 2005-2014
(T2 t 3.21) and weaker in 2015-2025 (T2 t 0.86).

## GNN design (fixed 2026-11-18, before building or running it)
Model: a multi-relational GNN in the SIGN style (Rossi et al. 2020, "Scalable Inception Graph Neural
Networks"): graph diffusion is precomputed and fed to a small neural network, which scales to ~2,200
stocks x 251 months without a deep-learning library.
- Node features x (per month, winsorized 1/99% and z-scored): r1, mom, logcap.
- Graph features: for each relation r in {learned, industry, economic}: A_r x (1 hop) and A_r A_r x (2 hops),
  where A_r averages over neighbors; plus has-economic-link indicator and log(1 + economic degree).
  Total 3 + 9 + 9 + 2 = 23 inputs.
- Network: 23 -> 32 -> 16 -> 1 with ReLU, plus a linear skip from the inputs; Adam, MSE, L2 1e-4;
  epochs chosen on the last training year (max 200); average of 5 seeds.
- Target: next-month return, winsorized 1/99% and demeaned within each month.
Benchmarks on the same splits: L0 own features only; L1 the pre-registered linear network model
(own + sig_learn + sig_ind + sig_econ); L2 linear on the same 23 inputs as the GNN (separates nonlinearity
from extra features).
Walk-forward: test years 2010-2025, each trained on all earlier months (expanding window).
Primary comparison (unchanged from above): GNN vs L1, monthly out-of-sample rank IC, Diebold-Mariano
(NW 6 lags) t > 2. Also reported: vs L2, decile long-short of predictions gross and net (measured turnover,
10 bp per side), and 2015-2025 separately.

## Follow-up checks (run 2026-11-18; requested after tests 1-3)
- T2 placebo: economic slope beyond learned + industry (0.095%/sd) beats 100% of 200 random economic graphs
  (random 95th percentile 0.033). Full output: data_nm/extra.txt
- Measured turnover ~84% per leg per month. Economic decile long-short: gross 0.56%/mo (t 2.55); net 0.39 /
  0.22 / -0.12 %/mo at 5 / 10 / 20 bp per side (net Sharpe 0.22 at 10 bp). 2015-2025 net at 10 bp: 0.00%/mo.
  Industry is similar (gross 0.60%/mo, t 2.58; 2015-2025 net at 10 bp 0.02%/mo).

## GNN results (run 2026-11-18). Full output: data_nm/gnn.txt
Test years 2010-2025 (191 months), expanding window.
| model | mean rank IC (t) | long-short gross %/mo (t) | net at 10 bp, Sharpe | turnover/leg |
| L0 own only | 0.0116 (1.37) | -0.22 (-0.81) | -0.35 | 48% |
| L1 linear network | 0.0093 (1.56) | 0.49 (2.29) | 0.17 | 83% |
| L2 linear, GNN inputs | 0.0133 (2.51) | 0.51 (2.40) | 0.28 | 69% |
| GNN | 0.0151 (3.31) | 0.49 (2.48) | 0.25 | 69% |
**Primary criterion NOT MET:** GNN vs L1 rank IC, DM t 1.54 (needed > 2). GNN vs L2 (same inputs, linear):
t 0.72, so the nonlinear network adds little; most of its edge comes from the richer graph inputs (all three
neighbor features and 2-hop averages). 2015-2025: GNN IC 0.0150 (t 2.75) vs L1 0.0082 (t 1.06), DM t 1.36.

## Lower-turnover test (pre-registered 2026-12-02, before running)
Question: can the economic-link signal be traded after costs if positions are held longer?
- Primary: economic signal, decile long-short, equal-weighted, each month's portfolio held for 3 months
  (overlapping portfolios, one third rebalanced each month; Jegadeesh-Titman). Measured turnover; net at
  10 bp per side. Success = net mean > 0 with NW t > 2 over 2005-2025, reported with 2015-2025 separately.
- Secondary (reported, not used to claim success): (a) the same with the signal smoothed as the average of the
  last 3 months' economic signal, rebalanced monthly; (b) the GNN's walk-forward predictions held 3 months.
