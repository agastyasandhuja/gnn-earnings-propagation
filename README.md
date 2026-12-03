# Earnings Propagation with Graph Neural Networks

Predicting earnings and stock reactions through company supply chains.

## Thesis

A company’s earnings release can reveal demand, costs, or capacity changes that matter to its suppliers and customers. The original strategy tests whether the announcing stock’s reaction predicts later returns for linked firms beyond market and industry signals. Follow-up studies test whether customer information improves earnings or revenue forecasts and whether volatility forecasts translate into trading returns. **No profitable trading edge has been verified.**

## Strategy and evaluation

1. **Build the point-in-time graph.** Use directed supplier-to-customer links from public disclosures or FactSet Revere, with historical CRSP and Compustat identifiers. Apply relationship availability and earnings-release cutoffs before forming signals.
2. **Measure the earnings shock.** Day 0 is the first session that can reflect the release. Observe the announcer’s SPY-relative return over days 0–1, then forecast peer excess returns over days 2–6 and 2–21. Later studies use actual EPS relative to pre-release consensus or reported GAAP EPS growth.
3. **Test what the graph adds.** Compare an announcement-only ridge model, a directed-edge ridge model, and a one-hop GNN with separate incoming and outgoing messages. The matched MLP removes graph messages. Use expanding time splits, purge overlapping training outcomes at the test cutoff, and use calendar-block resampling for uncertainty. Later studies add own-history and industry controls. [Original design and data requirements](docs/semiconductor-reproduction.md).
4. **Test net performance separately.** Simulate accounts with stated execution lags, costs, and position rules. Use matched portfolios, the market, or cash as benchmarks according to the protocol. Account for corporate actions and missing quotes before reporting full-period returns. [Stock-account example](docs/earnings-trading-results.md) · [Options-account example](docs/wrds-staples-options-results.md).

## Research strategies

### Earnings spillovers

Test whether an earnings announcement moves economically linked stocks beyond the response of other firms. The chip-sector pilot moved from fundamental surprise to observed returns after hitting consensus-data limits. The sector expansion and Walmart event study did not establish a reliable spillover signal.

1. Build the semiconductor event study.
2. Expand to four ecosystems.
3. Narrow to Walmart and disclosed suppliers.

[Strategy branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/earnings-spillovers) · [Detailed guide](docs/strategies/earnings-spillovers.md).

### Earnings consensus and drift

Use pre-release analyst consensus to measure EPS surprise, then test whether historical error can improve forecasts or generate net returns. Company calibration’s small staples gain failed on a broader sample. A pooled correction remains provisional, and the trading tests did not establish an edge.

1. Measure Walmart’s EPS surprise.
2. Add supplier history, revisions and Walmart operating data.
3. Calibrate company-specific consensus in staples.
4. Test earnings anticipation and drift after costs.
5. Expand the trading universe.
6. Audit estimate timing and accounting basis.
7. Retest company calibration on the broad archive.
8. Test the archive’s recent estimate column.
9. Check a shared correction and the release clocks.

[Strategy branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/earnings-consensus) · [Detailed guide](docs/strategies/earnings-consensus.md).

### Customer signals for supplier returns

Scale up from public links to historical Revere relationships, then trade on customer price momentum, reported earnings growth and filing-anchored price reactions. The larger graph enabled stronger stock-account tests. Their usable comparisons did not establish positive incremental returns.

1. Build the historical relationship graph.
2. Form a customer-momentum portfolio.
3. Move execution to the first session close.
4. Replace momentum with reported customer EPS growth.
5. Measure risk-adjusted performance.
6. Anchor price reactions to filings and reconstruct proceeds.

[Strategy branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/customer-return-signals) · [Detailed guide](docs/strategies/customer-return-signals.md).

### Network earnings forecasts

Use the same dated supplier network to forecast the next fundamental report instead of forming a stock portfolio. The customer signal added little to a linear model, and the nonlinear GNN underperformed the augmented linear comparison.

1. Fit a linear next-report growth model.
2. Fit a fixed nonlinear graph model.

[Strategy branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/network-earnings) · [Detailed guide](docs/strategies/network-earnings.md).

### Volatility, options and sizing

Forecast how much a stock will move, then test the value of the forecast through spread-aware option execution and position sizing. The staples forecast improved on implied volatility. Option costs, missing marks and simpler allocation baselines kept that gain from establishing a trading edge.

1. Forecast staples volatility.
2. Translate the forecast into options trades.
3. Check a public pilot and extended SPY history.
4. Use the forecast to size market exposure.

[Strategy branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/volatility-options) · [Detailed guide](docs/strategies/volatility-options.md).

### Systematic portfolio alternatives

Test independent, fixed alternatives to the event and network signals. ETF rules, published analyst revision and inventory factors, and index put-writing each face a preselected benchmark. None cleared its comparison and uncertainty requirements.

1. Test ETF momentum and trend.
2. Check the published analyst-revision factor.
3. Check the published inventory-change factor.
4. Screen cash-secured index put-writing.

[Strategy branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/systematic-trading) · [Detailed guide](docs/strategies/systematic-trading.md).

### Fundamental nowcasts and paper forecasts

Model supplier revenue and issuer EPS from operating disclosures, then freeze forecasts and benchmarks ahead of releases. Walmart operating inputs worsened the revenue forecast, Costco’s adjusted nowcast trailed consensus, and the archived paper record contains one favorable scored case.

1. Forecast supplier revenue after Walmart reports.
2. Nowcast Costco EPS from operating data.
3. Freeze and score prospective paper forecasts.

[Strategy branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/fundamental-forecasts) · [Detailed guide](docs/strategies/fundamental-forecasts.md).

### Network momentum and relational GNN

Move from single earnings events to a monthly cross-section of about 2,200 US stocks. Industry and supply-chain partners' past returns predict next-month returns, and supply-chain links add beyond industry and price-similarity graphs (t 2.48, all 200 placebos beaten). A relational GNN beats a linear model on the same features but not the same network without the graph. Only a volatility-managed market-neutral book cleared its pre-registered alpha bar (t 2.00).

1. Rerun the earnings spillover test on WRDS data.
2. Build the monthly panel and three graphs.
3. Test network momentum.
4. Rank stocks with a relational GNN.
5. Test portfolios after costs.
6. Run the pre-registered round 2.
7. Run the live paper portfolio.

[Strategy branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/network-momentum) · [Detailed guide](docs/strategies/network-momentum.md).

## Current paper forecasting strategy

For the fixed staples cohort, take the median of up to eight prior comparable EPS surprises, each measured as `(actual − consensus) / |consensus|`. Require at least four reports available before the new estimate snapshot. Multiply the median by the absolute value of the fresh consensus EPS, then add it to that consensus. Freeze the forecast and benchmark before release and score against issuer-verified EPS on the same accounting basis. In the first scored case, Smucker’s forecast missed by $0.577 versus $0.700 for archived consensus. Broader validation requires fresh point-in-time estimates and comparable EPS definitions. [Paper forecast procedure](docs/working-forecast-strategy.md) · [First prospective result](docs/first-prospective-eps-result.md) · [Estimates access](docs/wrds-estimates-access-followup.md).

## Reproduce the research

From the repository root, rebuild the public semiconductor graph and run the tests.

```sh
python3 src/build_public_graph.py
python3 -m unittest discover -s tests -v
```

The full historical runs require the source exports and input schemas in the reproduction guide. Keep licensed exports and generated results in local ignored directories. [Reproduction guide](docs/semiconductor-reproduction.md) · [Original report](docs/research-report.md) · [Pivot branches and code](docs/pivots.md) · [Research timeline](docs/research-log.md) · [Protocols, results, corrections and audits](docs/research-archive.md).
