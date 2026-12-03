# Network momentum and a relational GNN (CRSP, Compustat, FactSet Revere)

UMass Quant, Fall 2026. This folder is the monthly cross-sectional branch of the project. It starts where the
earnings-spillover studies end: those event-level tests found no tradeable drift (see `../earnings_wrds/` and the
[research strategies](../docs/pivots.md)). Here the question is slower and broader:

> Do last month's returns of a stock's industry peers and supply-chain partners predict its return next month,
> and does a graph neural network over those links rank stocks better than models that ignore the graph?

Every test below was written into a pre-registration file in `docs/` before its result was computed. Tests that
failed are reported next to the ones that passed.

## Results

Sample: US common stocks with price at least $5 and market cap above the NYSE 10th percentile, about 2,200 a month,
formation months 2005-01 to 2025-11. Inference: Fama-MacBeth with Newey-West t (6 lags). The GNN and portfolios are
walk-forward: each test year 2010-2025 is predicted by a model trained only on earlier years.

| Question | Result | Key number | Pre-registered bar |
|---|---|---|---|
| Do industry peers' returns predict next month? | Yes | t 3.76 | met |
| Do supply-chain partners' returns predict next month? | Yes | t 3.19 | met |
| Do supply-chain links add beyond industry and price-similarity graphs? | Yes | t 2.48; beats 200 of 200 placebo graphs | met |
| Does a 3-month hold make it pay after costs? | Not significant | net t 1.71 | not met (needed > 2) |
| First GNN (numpy, SIGN-style) vs linear network model | Not by our margin | t 1.54 | not met |
| Final GNN: out-of-sample rank IC | 0.035 | t 4.85; validation IC positive in 15 of 16 years | |
| Final GNN vs linear model on the same features | Better | t 2.68 | met |
| Final GNN vs the same network without the graph | No difference | t 0.56 | not met |
| Long-only top decile, net of 10 bp per side | Beats equal-weight, trails SPY | Sharpe 0.70 vs 0.60 (SPY 0.92); alpha t -0.61 | |
| Long-short decile, factor alpha (FF5 + momentum) | Positive, not significant | 0.32%/month, t 1.55 | not met |
| Alpha-target GNN (factor- and industry-adjusted target) | No | t 0.87 | not met |
| Round 2, test A: volatility-managed long-short (10% target) | Alpha survives | Sharpe 0.39, max drawdown -27%, alpha t 2.00 | met (Holm) |
| Round 2, test B: customers' returns -> supplier next month | Yes | t 2.77 | met (Holm) |
| Round 2, reverse direction: suppliers' returns -> customer | No | t 0.27 | |
| Revere look-ahead check (NVIDIA) | No sign of it | 10 of 12 link start dates on or after the first 10-K mention | |

**What this supports.** Supply-chain information does reach prices with a lag at the monthly horizon. It runs from
customers to suppliers, as Cohen & Frazzini (2008) report, and not the other way. The GNN is a better ranker than a
linear model, but most of its edge comes from the stock features rather than the graph. A volatility-managed
market-neutral book is the only version that clears its alpha bar, and it clears it narrowly.

**What it does not support.** A long-only portfolio that beats the market, or a large unexplained alpha. The
effect is concentrated in smaller stocks and has weakened since 2015.

### How this fits with the customer-signals strategy

The `customer-return-signals` branch tests a long-only top-quintile customer-momentum portfolio against the market with a one-month execution
delay and 25 bp costs, and finds it trails the market (2013-2018). Round-2 test B here is a different claim: a
cross-sectional slope, which is a relative statement about which stocks do better, not a portfolio that beats the
market. The two results agree. Our long-only GNN portfolio also trails SPY, and the signal only shows up in the
market-neutral spread.

## Layout

All scripts run from this folder (`cd network_momentum`). WRDS-derived data is written to `data_nm/` and
`data_nm_live/`, which are gitignored. Never commit them, since the data is licensed to UMass.

| Stage | Scripts | Pre-registration |
|---|---|---|
| 1. Data pull (WRDS, one Duo push each) | `nm_pull.py` (CRSP monthly incl. delisting returns, Revere), `nm_pull2.py` (Compustat book equity, Fama-French factors, SPY and IEF) | |
| 2. Build panel and graphs | `nm_build.py` (universe, controls, learned/industry/Revere graph signals), `nm_build2.py` (GNN tensors per month) | |
| 3. Network momentum tests | `nm_tests.py` (T1-T3, deciles, 200 placebos), `nm_extra.py` (follow-up checks), `nm_turnover.py` (3-month hold) | `docs/network_momentum_preregistration.md` |
| 4. GNN | `nm_gnn.py` (first GNN, numpy), `nm_gnn2.py` (final relational attention GNN, PyTorch) | `docs/gnn_v2_preregistration.md` |
| 5. Portfolios | `nm_portfolio.py` (long-only and long-short, costs, factor alpha), `nm_alpha_target.py` + `nm_alpha_portfolio.py` (alpha version) | `docs/gnn_v2_preregistration.md` |
| 6. Round 2 | `nm_round2.py` (volatility-managed book, customer/supplier direction, Holm) | `docs/alpha_round2_preregistration.md` |
| 7. Live paper trading | `NM_LIVE=1 python nm_build.py`, `nm_gnn2.py --live`, `nm_live_book.py`, `nm_paper_eval.py` | `docs/IMPLEMENTATION.md` |
| 8. Reporting | `nm_facts.py` (all deck numbers to `data_nm/facts.json`), `nm_final_report.py`, `reports/make_charts*.py`, `reports/build_deck.js` | |

`common.py` holds the WRDS connection only. `docs/nvda_revere_spotcheck.md` documents the look-ahead check.
`reports/figures/` has the charts used in the deck.

## Reproduce

```sh
export WRDS_USER=<your WRDS username>
python nm_pull.py && python nm_pull2.py          # needs the wrds package and a WRDS login
python nm_build.py && python nm_build2.py
python nm_tests.py && python nm_extra.py && python nm_turnover.py
python nm_gnn2.py                                # PyTorch, Python 3.12; ~5 seeds x 16 walk-forward years
python nm_portfolio.py && python nm_round2.py
python nm_facts.py && python nm_final_report.py
python reports/make_charts.py && python reports/make_charts2.py   # matplotlib
node reports/build_deck.js                       # pptxgenjs; writes reports/MAIF_ARQ_GNN.pptx (gitignored)
```

A full rerun on 2026-12-02 reproduced every number in the table exactly.
