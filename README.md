# Earnings Propagation with Graph Neural Networks

Predicting earnings and stock reactions through company supply chains.

## Thesis

A company’s earnings release can reveal demand, costs, or capacity changes that matter to its suppliers and customers. The original strategy tests whether the announcing stock’s reaction predicts later returns for linked firms beyond market and industry signals. Follow-up studies test whether customer information improves earnings or revenue forecasts and whether volatility forecasts translate into trading returns. **No profitable trading edge has been verified.**

## Strategy and evaluation

1. **Build the point-in-time graph.** Use directed supplier-to-customer links from public disclosures or FactSet Revere, with historical CRSP and Compustat identifiers. Apply relationship availability and earnings-release cutoffs before forming signals.
2. **Measure the earnings shock.** Day 0 is the first session that can reflect the release. Observe the announcer’s SPY-relative return over days 0–1, then forecast peer excess returns over days 2–6 and 2–21. Later studies use actual EPS relative to pre-release consensus or reported GAAP EPS growth.
3. **Test what the graph adds.** Compare an announcement-only ridge model, a directed-edge ridge model, and a one-hop GNN with separate incoming and outgoing messages. The matched MLP removes graph messages. Use expanding time splits, purge overlapping training outcomes at the test cutoff, and use calendar-block resampling for uncertainty. Later studies add own-history and industry controls. [Original design and data requirements](docs/semiconductor-reproduction.md).
4. **Test net performance separately.** Simulate accounts with stated execution lags, costs, and position rules. Use matched portfolios, the market, or cash as benchmarks according to the protocol. Account for corporate actions and missing quotes before reporting full-period returns. [Stock-account example](docs/earnings-trading-results.md) · [Options-account example](docs/wrds-staples-options-results.md).

## Main pivots

| Pivot | Result |
| --- | --- |
| Semiconductors → four ecosystems → Walmart suppliers | The original semiconductor result did not hold up in the team’s expansion. Adding links worsened forecast error in all four exploratory ecosystems. Walmart signals showed little incremental value for supplier EPS or revenue. [Sector results](docs/ecosystem-results.md) · [Supplier EPS](docs/supplier-forecast-results.md) · [Supplier revenue](docs/supplier-revenue-forecast-results.md) |
| Price reaction → EPS surprise and consensus calibration | Company-level calibration improved error in a small staples sample and failed in a broader panel. A post-hoc shared correction lowered normalized error by 3.93% across 591 reports, with unresolved timing and EPS-basis checks. At 10 bps per side, the pre-earnings strategy earned 0.014% of starting capital versus 2.319% for the same-event long-stock/short-SPY benchmark. [Calibration](docs/common-calibration-diagnostic-results.md) · [Trading](docs/earnings-trading-results.md) |
| Public links → full Revere graph, reported earnings, and nonlinear models | The graph reached 1.59 million historical supplier–customer pairs. Customer momentum and reported-earnings accounts established no edge. Both the linear and nonlinear next-report earnings models failed their preset incremental-value screens. [Graph](docs/wrds-full-company-graph-results.md) · [Accounts](docs/sec-reported-earnings-graph-results.md) · [Forecast models](docs/network-forecasting-status.md) |
| Return direction → volatility and alternative signals | The staples volatility model lowered forecast loss by 1.30% versus implied volatility alone. Completed primary option trades lost $28,634 after fees, with unresolved quotes preventing a complete account return. Volatility allocation, ETF momentum, analyst revisions, inventory change, and index put-writing produced no verified edge. [Volatility](docs/wrds-staples-volatility-results.md) · [Options](docs/wrds-staples-options-results.md) · [Alternative screens](docs/research-log.md#volatility-and-alternative-trading-signals) |
| Network inputs → company operating data and forward paper forecasts | Costco’s adjusted EPS nowcast trailed analyst consensus in the retrospective comparison. The paper program began freezing forecasts and their benchmarks before earnings. [Costco nowcast](docs/costco-adjusted-operating-nowcast-results.md) · [Paper forecasts](docs/research-log.md#operating-nowcasts-and-prospective-forecasts) |

## Current paper forecasting strategy

For the fixed staples cohort, take the median of up to eight prior comparable EPS surprises, each measured as `(actual − consensus) / |consensus|`. Require at least four reports available before the new estimate snapshot. Multiply the median by the absolute value of the fresh consensus EPS, then add it to that consensus. Freeze the forecast and benchmark before release and score against issuer-verified EPS on the same accounting basis. In the first scored case, Smucker’s forecast missed by $0.577 versus $0.700 for archived consensus. Broader validation requires fresh point-in-time estimates and comparable EPS definitions. [Paper forecast procedure](docs/working-forecast-strategy.md) · [First prospective result](docs/first-prospective-eps-result.md) · [Estimates access](docs/wrds-estimates-access-followup.md).

## Reproduce the research

From the repository root, rebuild the public semiconductor graph and run the tests.

```sh
python3 src/build_public_graph.py
python3 -m unittest discover -s tests -v
```

The full historical runs require the source exports and input schemas in the reproduction guide. Keep licensed exports and generated results in local ignored directories. [Reproduction guide](docs/semiconductor-reproduction.md) · [Original report](docs/research-report.md) · [Pivot branches and code](docs/pivots.md) · [Research timeline](docs/research-log.md) · [Protocols, results, corrections and audits](docs/research-archive.md).
